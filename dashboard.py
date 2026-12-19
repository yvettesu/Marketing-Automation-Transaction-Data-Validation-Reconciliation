"""Render the two completed demo batches as an offline HTML audit report."""
from html import escape
from reconcile import ROOT, read, check, SCHEMA

folders = [ROOT/'runs'/b for b in ('batch_01','batch_02')]
for folder in folders:
    check((folder/'COMPLETE').exists(), 'Incomplete run')
a, b = [read(f/'overview.csv')[0] for f in folders]
old, new = [{x['user_id']:x for x in read(f/'eligibility_detail.csv')} for f in folders]
changes = {x['user_id']:x for x in read(folders[1]/'changes.csv')}
html = '''<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>NEW26 · Campaign review</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#eff3f2;color:#102e38;font:16px/1.55 system-ui}
main{max-width:980px;margin:auto;padding:4vw 18px}header{background:#103844;color:white;padding:30px;border-radius:16px}
h1{font-size:clamp(28px,5vw,52px);letter-spacing:-.04em;line-height:1.12;margin:18px 0}
small{letter-spacing:.14em;font-weight:700}strong{color:#82e3c0}details{background:white;border-radius:10px;margin:9px 0;padding:16px}
summary{cursor:pointer;font-weight:650}summary span{float:right;color:#006859}section{overflow:auto}
table{border-collapse:collapse;width:100%;font-size:14px;white-space:nowrap}td,th{padding:9px;text-align:left;border-bottom:1px solid #dbe5e5}
th{color:#30646b}h2{margin:30px 0 4px}code{color:#17635f}p{margin:8px 0}header p{color:#d3e5e6}
</style><main><header><small>NEW26 &nbsp; / &nbsp; JUNE 2026 &nbsp; / &nbsp; SYNTHETIC DATA</small>'''
html += f"""<h1>{a['total_usdt']} → {b['total_usdt']} USDT <strong>+{b['delta_usdt']}</strong></h1>
<p>Estimated campaign rewards · June 3 vs June 4 at 18:00 UTC</p>
<p>{b['eligible']} approvals pending · {b['review']} on hold · {b['await_fill']} awaiting a fill · {b['failed']} failed</p></header>"""


def table(rows, fields):
    columns = fields.split()
    headings = ''.join('<th>'+key.replace('_',' ')+'</th>' for key in columns)
    lines = ''.join('<tr>'+''.join('<td>'+escape(row[key])+'</td>' for key in columns)+'</tr>' for row in rows)
    return f'<section><table><tr>{headings}</tr>{lines}</table></section>'


html += '<h2>Reward check</h2>'+table([a,b],'batch_id enrolled base base_usdt top top_usdt total_usdt')
html += '<h2>Customer history</h2><p>Expand a customer to compare decisions and inspect the June 4 source rows. All times are UTC.</p>'
for u in sorted(new,key=lambda u: (u!='U017',u not in changes,u)):
    x,y = old[u],new[u]
    opened = 'open' if u=='U017' else ''
    html += f"""<details {opened}><summary><span>{x['reward_usdt']} → {y['reward_usdt']} USDT</span>{escape(u)} · {escape(y['reason'].replace('_',' '))}</summary>"""
    if u in changes:
        html += '<p>New evidence · <code>'+escape(changes[u]['changed_ids'])+'</code></p>'
    html += table([x,y],'batch_id status reason first_deposit_id first_fill_id eligible_volume reward_usdt')
    for name, fields in SCHEMA.items():
        rows = [r for r in read(ROOT/'data/sample/batch_02'/name) if r['user_id']==u]
        if rows:
            html += '<p>'+name+'</p>'+table(rows,fields)
    html += '</details>'
(ROOT/'docs'/'review.html').write_text(html+'</main></html>', encoding='utf8')
