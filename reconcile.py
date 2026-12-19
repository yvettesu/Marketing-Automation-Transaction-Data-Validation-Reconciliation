"""One campaign per batch. Each input is a full history snapshot."""
import csv
import json
import sys
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from decimal import Decimal, getcontext
from pathlib import Path

getcontext().prec = 50
ROOT = Path(__file__).resolve().parent
SCHEMA = {
    'enrolments.csv': 'campaign_id user_id registered_at enrolled_at',
    'deposits.csv': 'deposit_id user_id amount_usdt status completed_at received_at',
    'trades.csv': 'fill_id user_id notional_usdt executed_at received_at',
}


def check(ok, message):
    if not ok:
        raise ValueError(message)


def read(path, fields=''):
    with path.open(encoding='utf-8-sig', newline='') as file:
        reader = csv.DictReader(file, strict=True)
        if fields:
            check(reader.fieldnames == fields.split(), f'Bad header in {path}')
        rows = list(reader)
        for row in rows:
            check(None not in row and all(row.values()), f'Malformed row in {path}')
        return rows


def write(path, fields, rows):
    with path.open('w', encoding='utf8', newline='') as file:
        writer = csv.DictWriter(file, fields.split(), lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)


def utc(value):
    t = datetime.fromisoformat(value.replace('Z', '+00:00'))
    check(t.tzinfo is not None, 'Time zone missing')
    return t.astimezone(timezone.utc)


def money(value):
    amount = Decimal(value)
    check(amount.is_finite() and 0 < amount < 10**18 and amount.as_tuple().exponent >= -12,
          'Invalid amount')
    return amount


def validate(src, out, config):
    rules, = read(config)
    batch = src.name
    manifest = read(src/'batch_manifest.csv', 'batch_id cutoff_at source_name export_status row_count')
    check(Counter(r['source_name'] for r in manifest) == Counter(SCHEMA.keys()), 'Missing report')
    cutoff, = {utc(r['cutoff_at']) for r in manifest}
    tables = {}
    for r in manifest:
        name = r['source_name']
        check(r['batch_id'] == batch and r['export_status'] == 'success', f'Export failed: {name}')
        tables[name] = read(src/name, SCHEMA[name])
        check(len(tables[name]) == int(r['row_count']), f'Incomplete export: {name}')
    users = {}
    for row in tables['enrolments.csv']:
        u = row['user_id']
        check(row['campaign_id'] == rules['campaign_id'] and u not in users, 'Invalid enrolment key')
        check(utc(row['enrolled_at']) <= cutoff, 'Future enrolment')
        users[u] = row
    events, conflicts, duplicates = [], [], []
    for name, kind, key, amount, time in [
        ('deposits.csv', 'deposit', 'deposit_id', 'amount_usdt', 'completed_at'),
        ('trades.csv', 'fill', 'fill_id', 'notional_usdt', 'executed_at')
    ]:
        groups = defaultdict(list)
        for line, row in enumerate(tables[name], 2):
            received = utc(row['received_at'])
            if received > cutoff:
                continue
            when = utc(row[time])
            check(when <= received, f'Event after receipt: {row[key]}')
            signature = (row['user_id'], money(row[amount]), when, row.get('status', 'filled').lower())
            groups[row[key]].append((signature, received, line, row))
        for eid, entries in groups.items():
            if len({e[0] for e in entries}) > 1:
                for sig, received, line, raw in entries:
                    conflicts.append(dict(user_id=sig[0], source=name, record=line,
                                          event_id=eid, raw=json.dumps(raw)))
                continue
            (user, value, when, status), received, line, raw = min(entries, key=lambda e: e[1])
            if len(entries) > 1:
                duplicates.append(dict(source=name, event_id=eid, removed=len(entries)-1))
            if status == ('success' if kind == 'deposit' else 'filled') and user in users:
                check(when >= utc(users[user]['registered_at']), 'Event before registration')
                events.append(dict(user_id=user, kind=kind, event_id=eid, amount=str(value),
                                   event_at=when.isoformat(), received_at=received.isoformat()))
    write(out/'events.csv', 'user_id kind event_id amount event_at received_at', events)
    write(out/'review.csv', 'user_id source record event_id raw', conflicts)
    write(out/'duplicates.csv', 'source event_id removed', duplicates)
    (out/'snapshot.json').write_text(json.dumps(dict(batch=batch, cutoff=cutoff.isoformat(),
                                                    rules=rules, users=users), indent=2))


def evaluate(out):
    snapshot = json.loads((out/'snapshot.json').read_text())
    r = snapshot['rules']
    cutoff = utc(snapshot['cutoff'])
    start, end = utc(r['start_at']), utc(r['end_at'])
    days = int(r['window_days'])
    minimum, threshold, base, top = [money(r[k]) for k in
                                     ('min_deposit', 'volume_threshold', 'base_reward', 'top_reward')]
    check(days > 0 and start < end and base < top, 'Invalid rules')
    review = {a['user_id'] for a in read(out/'review.csv')}
    groups = defaultdict(list)
    for e in read(out/'events.csv'):
        groups[e['user_id'], e['kind']].append((utc(e['event_at']), e['event_id'], money(e['amount'])))
    details = []
    for u, row in sorted(snapshot['users'].items()):
        reg, enrolled = utc(row['registered_at']), utc(row['enrolled_at'])
        limit = enrolled + timedelta(days=days)
        deposits = sorted(groups[u, 'deposit'])
        fills = sorted(groups[u, 'fill'])
        d = deposits[0] if deposits else None
        f = fills[0] if fills else None
        valid = [x for x in fills if d and d[0] < x[0] < limit and x[0] >= enrolled]
        volume = sum(x[2] for x in valid)
        reward = 0
        if u in review:
            status, reason = 'review', 'conflict'
        elif not start <= reg <= enrolled < end:
            status, reason = 'failed', 'registration'
        elif not d:
            status, reason = ('pending','await_deposit') if cutoff < limit else ('failed','no_deposit')
        elif not enrolled <= d[0] < limit:
            status, reason = 'failed', 'deposit_window'
        elif d[2] < minimum:
            status, reason = 'failed', 'low_deposit'
        elif not f:
            status, reason = ('pending','await_fill') if cutoff < limit else ('failed','no_fill')
        elif f[0] <= d[0]:
            status, reason = 'failed', 'fill_order'
        elif f[0] >= limit:
            status, reason = 'failed', 'fill_window'
        else:
            status = 'eligible'
            reason, reward = ('top', top) if volume >= threshold else ('base', base)
        details.append(dict(batch_id=snapshot['batch'], campaign_id=r['campaign_id'], user_id=u,
                            window_start=enrolled.isoformat(), window_end=limit.isoformat(),
                            first_deposit_id=d[1] if d else '-', first_fill_id=f[1] if f else '-',
                            eligible_volume=volume, status=status, reason=reason, reward_usdt=reward))
    write(out/'eligibility_detail.csv', 'batch_id campaign_id user_id window_start window_end '
          'first_deposit_id first_fill_id eligible_volume status reason reward_usdt', details)


def reconcile(out, previous):
    snap = json.loads((out/'snapshot.json').read_text())
    rules = snap['rules']
    if previous:
        prev = json.loads((previous/'snapshot.json').read_text())
        check(prev['rules'] == rules and utc(prev['cutoff']) < utc(snap['cutoff']), 'Invalid baseline')
        check((previous/'COMPLETE').exists(), 'Incomplete baseline')

    def index(folder):
        rows = read(folder/'eligibility_detail.csv') if folder else []
        data = {x['user_id']: x for x in rows}
        check(len(rows) == len(data) and all(x['campaign_id'] == rules['campaign_id'] for x in rows),
              'Duplicate or invalid campaign key')
        return data

    old, new = index(previous), index(out)
    check(set(new) == set(snap['users']), 'Missing decisions')
    evidence = defaultdict(set)
    for folder in filter(None, [previous, out]):
        for name in ('events.csv', 'review.csv'):
            for e in read(folder/name):
                evidence[folder, e['user_id']].add(e['event_id'])
    changes = []
    for u in sorted(old.keys() | new.keys()):
        a, b = old.get(u, {}), new.get(u, {})
        if a and b and all(a[k] == b[k] for k in ('status','reason','reward_usdt',
                                                   'first_deposit_id','first_fill_id','eligible_volume')):
            continue
        ids = evidence[out,u] ^ evidence[previous,u]
        changes.append(dict(user_id=u, old_status=a.get('status','absent'), new_status=b.get('status','absent'),
                            old_reason=a.get('reason','-'), new_reason=b.get('reason','-'),
                            delta_usdt=Decimal(b.get('reward_usdt',0))-Decimal(a.get('reward_usdt',0)),
                            changed_ids='|'.join(sorted(ids)) or 'check snapshot'))
    approved = [{k:b[k] for k in ('batch_id','campaign_id','user_id','reward_usdt')}
                for b in new.values() if b['status']=='eligible']
    counts = Counter(b['reason'] for b in new.values())
    total = sum(Decimal(b['reward_usdt']) for b in new.values())
    prior = sum(Decimal(a['reward_usdt']) for a in old.values())
    if previous:
        check(prior == Decimal(read(previous/'overview.csv')[0]['total_usdt']), 'Baseline mismatch')
    check(total-prior == sum(c['delta_usdt'] for c in changes), 'Delta mismatch')
    low = counts['base'] * money(rules['base_reward'])
    high = counts['top'] * money(rules['top_reward'])
    check(total == low+high == sum(Decimal(b['reward_usdt']) for b in approved)
          and len(approved) == counts['base']+counts['top'], 'Tier mismatch')
    write(out/'changes.csv','user_id old_status new_status old_reason new_reason delta_usdt changed_ids',changes)
    write(out/'approvals.csv','batch_id campaign_id user_id reward_usdt',approved)
    summary = dict(batch_id=snap['batch'], enrolled=len(new), await_deposit=counts['await_deposit'],
                   await_fill=counts['await_fill'], review=counts['conflict'], eligible=len(approved),
                   failed=sum(x['status']=='failed' for x in new.values()), base=counts['base'],
                   top=counts['top'], base_usdt=low, top_usdt=high, total_usdt=total, delta_usdt=total-prior)
    write(out/'overview.csv',' '.join(summary),[summary])
    (out/'COMPLETE').write_text(snap['cutoff'])


def run(src, root, previous=None, stage='all', config=ROOT/'config/campaign_rules.csv'):
    out = root/src.name
    out.mkdir(parents=True, exist_ok=True)
    try:
        if stage in ('all','01'):
            (out/'COMPLETE').unlink(missing_ok=True)
            (out/'STATE').write_text('checking')
            validate(src,out,config)
            (out/'STATE').write_text('validated')
        if stage in ('all','02'):
            check((out/'STATE').read_text()=='validated','Run stage 01 first')
            evaluate(out)
            (out/'STATE').write_text('evaluated')
        if stage in ('all','03'):
            check((out/'STATE').read_text()=='evaluated','Run stage 02 first')
            reconcile(out,previous)
            (out/'STATE').write_text('complete')
    except Exception as error:
        (out/'COMPLETE').unlink(missing_ok=True)
        (out/'STATE').write_text(f'incomplete: {error}')
        raise
    return out


if __name__ == '__main__':
    stage = sys.argv[1] if len(sys.argv)>1 else 'all'
    check(stage in ('01','02','03','all'), 'Choose 01, 02, 03 or all')
    source = Path(sys.argv[2]) if len(sys.argv)>2 else ROOT/'data/sample'
    previous = None
    for batch in ('batch_01','batch_02'):
        previous = run(source/batch,ROOT/'runs',previous,stage)
        print(batch, (previous/'STATE').read_text())
