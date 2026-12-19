# Marketing Automation — Transaction Data Validation & Reconciliation

A 12-person campaign operations team needs to know who qualifies, what changed since the last export, and whether the proposed rewards add up.

## 1. Business context and goals

At BTCC, the team repeatedly exported enrolment, deposit and trading records from separate systems throughout each campaign. A customer could complete a first trade overnight. A deposit could appear in today's export even though it settled yesterday.

Each run must answer three questions.

1. Who qualifies now, and who still has time to qualify?
2. Which decisions or rewards changed, and which records explain the change?
3. Do the approval count and total match the customer-level decisions?

BTCC's CDP integration reportedly reduced tracking hours per campaign by about 80% across the full campaign lifecycle. This public reconstruction uses synthetic data. It measures decision accuracy, changes between batches and reconciliation results. It does not measure time savings.

## 2. Campaign rules

The demo covers a first-deposit and first-trade promotion for new users. All times are UTC and amounts are in USDT.

| Rule | Decision |
|---|---|
| Registration | Register and enrol during the campaign, in that order. |
| Personal window | Include the enrolment instant and exclude the instant exactly seven days later. |
| First deposit | Find the account's first successful deposit across its full history. It must fall inside the window and reach 200 in one transaction. |
| First trade | The first executed contract fill must occur strictly after the first deposit and before the window closes. Exclude cancelled and unfilled orders. |
| Reward | Award 10 when both conditions hold. Award 20 instead when post-deposit volume inside the window reaches 10,000. |
| Cutoff | Receipt time determines visibility. Completion or execution time determines eligibility. |
| Approval | Keep one candidate per campaign and user. Replace the previous estimate on rerun. |

## 3. Four repeatable tasks

| Task | Output | Control |
|---|---|---|
| Export reports | Three CSVs and a manifest | Accept a successful zero-row report with headers. Pause on a failed or missing export. |
| Validate records | Normalized events, duplicates and review rows | Count identical events once. Preserve conflicting rows and hold affected users. |
| Check eligibility | One decision per enrolment | Retain window boundaries, first event IDs, volume and reason. |
| Calculate and reconcile rewards | Approval candidates, changes and overview | Check unique keys, tier counts, totals and individual differences against the previous snapshot. |

~~~mermaid
flowchart TD
    A[Export three reports] --> B{Complete manifest and files?}
    B -->|No| C[Pause and retain previous snapshot]
    B -->|Yes| D[Validate fields and event IDs]
    D -->|Conflict| E[Hold affected users for review]
    D -->|Valid| F[Find historical first deposit and fill]
    F --> G[Evaluate eligibility and reward]
    R[Rules and personal window] --> G
    E --> H[Customer decisions]
    G --> H
    H --> I[Reconcile totals and changes]
    P[Previous snapshot] --> I
    I --> J[Approval candidates, changes and overview]
~~~

## 4. Repository and implementation

| Path | Purpose |
|---|---|
| README.md | English overview, results and run instructions |
| config/campaign_rules.csv | Campaign dates, window length, thresholds and rewards |
| data/sample/batch_01/ and batch_02/ | Two full snapshots with late and repeated events |
| export_reports.py | Local mock reporting service and download client |
| uipath/Main.xaml and uipath/ExportReports.xaml | Pass campaign, batch and cutoff parameters to the exporter |
| alteryx/01_validate_inputs.yxmd | Invoke input validation |
| alteryx/02_evaluate_eligibility.yxmd | Invoke historical event selection and eligibility checks |
| alteryx/03_reconcile_batch.yxmd | Invoke reward and batch reconciliation |
| reconcile.py | Shared Python implementation of all three stages |
| tests/expected/cases.csv | Hand-calculated expectations for both batches |
| docs/data_dictionary.md and docs/case_walkthrough.md | Field definitions and U017 timeline |
| docs/results/ and docs/review.html | Published snapshots and offline customer review |
| .gitignore | Exclude private exports, local configuration, logs and temporary outputs |

The Python stages and mock downloads were tested on Linux. The Alteryx Run Command workflows and UiPath project call Python. Native execution in Alteryx Designer and UiPath Robot, desktop screenshots and a recording remain pending.

## 5. Data model and join order

| File | One row represents | Key fields |
|---|---|---|
| enrolments.csv | One campaign enrolment | campaign_id, user_id, registered_at, enrolled_at |
| deposits.csv | One deposit event | deposit_id, user_id, amount_usdt, status, completed_at, received_at |
| trades.csv | One executed fill | fill_id, user_id, notional_usdt, executed_at, received_at |
| batch_manifest.csv | One source report per batch | batch_id, cutoff_at, source_name, export_status, row_count |
| eligibility_detail.csv | One decision per batch, campaign and user | first_deposit_id, first_fill_id, eligible_volume, status, reason, reward_usdt |

Joining two deposits to three fills by user creates six rows and doubles the volume. First select one historical first deposit per user. Identify the historical first fill independently, then sum qualifying fills once and attach the result to the enrolment. Source history must extend back to registration.

## 6. Operational reports

- **overview.csv** shows progress counts, review holds and estimated cost by tier.
- **eligibility_detail.csv** explains each decision and identifies the supporting events.
- **review.csv** preserves conflicting values and source record numbers.
- **approvals.csv** lists unique candidates and proposed rewards.
- **changes.csv** shows previous and current decisions, changed event IDs and reward differences.

Keep missing deposits or fills pending while the window remains open. Record a failure when the window expires or a known first event violates a rule. Withhold conflicting records from approval until reviewed.

## 7. Acceptance cases

| User | Evidence | Expected outcome |
|---|---|---|
| U001 | First deposit 250, volume 12,000 | Eligible for 20 |
| U002 | First deposit 150, then 100 | First deposit too small, 0 |
| U003 | First fill before deposit, later fill after deposit | Invalid order, 0 |
| U004 | Repeated fill F004 worth 8,000 | Count once, award 10 |
| U005 | Deposit D005 reported as both 180 and 220 | Hold for review, exclude from approval |
| U006 | Volume rises from 8,000 to exactly 10,000 | Upgrade from 10 to 20 |
| U007 | Valid deposit, no fill, window open | Pending first fill, 0 |
| U017 | Deposit arrives a day late | Pending to eligible, 0 to 20 |

Rerunning unchanged inputs must reproduce the same reports. A missing source must leave the previous completed batch intact. The change in total cost must equal the sum of individual reward changes.

## 8. Case study — How a late deposit changed the estimate

| UTC | U017 evidence | Operational decision |
|---|---|---|
| June 1, 09:00 | Enrolment completed | Window closes June 8 at 09:00 |
| June 3, 10:00 | Deposit D017 settles for 250 | Missing from the first export |
| June 3, 11:00 | Fill F017 executes for 12,000 | At the 18:00 cutoff, the deposit is still unconfirmed. Reward remains 0. |
| June 4, 10:01 | D017 arrives | Its completion time precedes F017 by one hour. The next run awards 20. |

**Estimated rewards rose from 40 to 70 USDT.** U017 added 20 and U006 added 10. The second approval list contains four users, with one at 10 and three at 20. One additional user remains under review. These are proposed rewards, and no funds were transferred.
