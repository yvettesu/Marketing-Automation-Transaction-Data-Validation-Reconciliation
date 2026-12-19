# Marketing-Automation-Transaction-Data-Validation-Reconciliation
Automates deposit and trading data checks to confirm campaign eligibility and calculate rewards
# Marketing Automation — Transaction Data Validation & Reconciliation

Automates deposit and trading data checks to confirm campaign eligibility and calculate rewards.

## 1. Business Background & Objectives

At BTCC, a 12-person marketing operations team repeatedly exported user registration, deposit, and trading records from multiple backend systems throughout each campaign.

The team needed to standardize transaction data, reconcile discrepancies, verify campaign eligibility, and calculate rewards as new records became available.

A customer who had not qualified yesterday might complete their first trade today. A deposit completed yesterday might only appear in today's transaction report.

Each processing cycle must answer three questions.

1. Which users have qualified, and which users still have time to qualify?
2. Whose eligibility or reward has changed since the previous batch, and which transaction caused the change?
3. Do the final approval counts and reward amounts reconcile with individual customer records?

### Business Impact

The original CDP integration at BTCC reduced campaign tracking hours by approximately 80% across the campaign lifecycle.

This public portfolio project reconstructs the operational workflow using synthetic transaction data. It evaluates eligibility accuracy, batch-to-batch changes, and reward reconciliation.

The historical 80% improvement is provided as business context. This demonstration does not independently measure time savings.

---

## 2. Campaign Rules & Eligibility Criteria

### Campaign: New User First Deposit & First Trade Rewards

All timestamps use UTC. All monetary values are denominated in USDT.

| Criteria | Campaign Rule |
|---|---|
| Registration | Users must register and enrol during the campaign period. |
| Eligibility Window | Seven days from enrolment, including the start and excluding the end. |
| First Deposit | The first successful deposit must be at least 200 USDT in a single transaction. |
| First Trade | The first executed contract trade must occur after the first deposit and within the eligibility window. |
| Standard Reward | 10 USDT upon completing both requirements. |
| Premium Reward | 20 USDT when qualifying trading volume reaches 10,000 USDT. |
| Reward Allocation | Each user receives only the highest qualifying reward tier. |
| Data Cutoff | Event time determines eligibility. Data arrival time determines batch visibility. |
| Approval Key | One reward record per campaign_id and user_id. |

### Important Business Rules

- Multiple deposits cannot be combined to satisfy the first-deposit requirement.
- Cancelled and unfilled orders are excluded.
- Historical first transactions must be identified before applying campaign filters.
- Duplicate transactions must be counted only once.
- Conflicting transaction records require manual review.
- Rerunning a batch must not generate duplicate rewards.

---

## 3. Automation Architecture

The project separates four recurring operational activities into independently verifiable processing stages.

| Manual Activity | Automation Module | Output | Validation Control |
|---|---|---|---|
| Export backend reports | UiPath – Report Extraction | Three CSV files and batch manifest | File availability and download status |
| Clean and reconcile data | Alteryx – Data Validation | Standardized events and exceptions | Duplicate and conflicting transaction detection |
| Verify user eligibility | Alteryx – Eligibility Evaluation | Customer-level eligibility details | Historical first events and reason codes |
| Calculate and reconcile rewards | Alteryx – Reward Reconciliation | Approval list, batch changes and campaign summary | Reward totals and unique customer records |

### Workflow Architecture

```mermaid
flowchart TD
    A["UiPath: Export Reports"]
    B{"All Reports Available?"}
    C["Log Error and Pause Batch"]
    D["Alteryx: Validate and Standardize Data"]
    E{"Data Conflict?"}
    F["Manual Review"]
    G["Identify First Deposit and Trade"]
    H["Apply Campaign Eligibility Rules"]
    I["Calculate Reward Tiers"]
    J["Reconcile with Previous Batch"]
    K["Generate Final Reports"]
    L["Reward Approval List"]
    M["Batch Change Report"]
    N["Campaign Overview"]

    A --> B
    B -->|No| C
    B -->|Yes| D
    D --> E
    E -->|Yes| F
    E -->|No| G
    G --> H
    H --> I
    I --> J
    F --> J
    J --> K
    K --> L
    K --> M
    K --> N

    style A fill:#DBEAFE,stroke:#2563EB,color:#1E3A8A
    style D fill:#DBEAFE,stroke:#2563EB,color:#1E3A8A
    style C fill:#FEE2E2,stroke:#DC2626,color:#991B1B
    style F fill:#FEF3C7,stroke:#D97706,color:#92400E
    style L fill:#DCFCE7,stroke:#16A34A,color:#166534
    style M fill:#DCFCE7,stroke:#16A34A,color:#166534
    style N fill:#DCFCE7,stroke:#16A34A,color:#166534
```

### Implementation Status

- Python processing engine tested on Linux.
- Mock backend report extraction tested.
- Alteryx workflow files created using Run Command integration.
- UiPath workflow files created using Python integration.
- Native Alteryx Designer and UiPath Robot execution remains pending.

---

## 4. Repository Structure

```text
Marketing-Automation-Transaction-Data-Validation-Reconciliation/
│
├── README.md
├── PROJECT_PLAN.md
├── .gitignore
│
├── config/
│   └── campaign_rules.csv
│
├── data/
│   └── sample/
│       ├── batch_01/
│       │   ├── enrolments.csv
│       │   ├── deposits.csv
│       │   ├── trades.csv
│       │   └── batch_manifest.csv
│       │
│       └── batch_02/
│           ├── enrolments.csv
│           ├── deposits.csv
│           ├── trades.csv
│           └── batch_manifest.csv
│
├── uipath/
│   ├── Main.xaml
│   ├── ExportReports.xaml
│   └── project.json
│
├── alteryx/
│   ├── 01_validate_inputs.yxmd
│   ├── 02_evaluate_eligibility.yxmd
│   └── 03_reconcile_batch.yxmd
│
├── tests/
│   └── expected/
│       └── cases.csv
│
├── docs/
│   ├── data_dictionary.md
│   ├── case_walkthrough.md
│   ├── review.html
│   └── results/
│       ├── batch_01/
│       └── batch_02/
│
├── export_reports.py
├── reconcile.py
├── dashboard.py
└── test_reconcile.py
```

### Module Responsibilities

| File | Responsibility |
|---|---|
| campaign_rules.csv | Centralizes campaign periods, thresholds and reward tiers. |
| Main.xaml | Receives campaign and batch parameters. |
| ExportReports.xaml | Initiates report extraction and checks execution status. |
| 01_validate_inputs.yxmd | Invokes data validation and duplicate detection. |
| 02_evaluate_eligibility.yxmd | Invokes eligibility and trading volume calculations. |
| 03_reconcile_batch.yxmd | Invokes reward reconciliation and batch comparison. |
| export_reports.py | Simulates backend report downloads and export failures. |
| reconcile.py | Executes transaction validation and campaign business rules. |
| dashboard.py | Generates an offline interactive review dashboard. |
| test_reconcile.py | Runs automated validation tests. |

---

## 5. Data Model & Reconciliation Logic

### Input Data

| Dataset | Record Definition | Required Fields |
|---|---|---|
| enrolments.csv | One campaign enrolment per user | campaign_id, user_id, registered_at, enrolled_at |
| deposits.csv | One deposit transaction | deposit_id, user_id, amount_usdt, status, completed_at, received_at |
| trades.csv | One executed contract fill | fill_id, user_id, notional_usdt, executed_at, received_at |
| batch_manifest.csv | One source report per batch | batch_id, cutoff_at, source_name, export_status, row_count |

### Output Data

| Dataset | Purpose |
|---|---|
| eligibility_detail.csv | Individual eligibility decisions and supporting evidence |
| approvals.csv | Proposed reward recipients |
| review.csv | Conflicting transaction records |
| duplicates.csv | Duplicate transaction audit |
| changes.csv | Eligibility and reward changes between batches |
| overview.csv | Campaign-level performance and reward totals |

### Preventing Transaction Double Counting

A user may have multiple deposits and multiple trades.

For example, joining two deposit records directly with three trade records using user_id produces six rows.

This can inflate trading volume and result in incorrect rewards.

The processing sequence is therefore:

1. Identify each user's historical first successful deposit.
2. Identify each user's historical first executed trade.
3. Filter trading activity using the deposit timestamp and eligibility window.
4. Aggregate qualifying trading volume by user.
5. Join the aggregated results back to campaign enrolments.
6. Calculate the highest applicable reward tier.

Source data must cover the user's transaction history from registration onward.

---

## 6. Campaign Monitoring & Settlement Outputs

### Campaign Overview

Provides operational visibility into:

- Total enrolled users
- Users awaiting their first deposit
- Users awaiting their first trade
- Eligible users
- Ineligible users
- Users requiring manual review
- Estimated reward expenditure
- Reward distribution by tier

### Customer Eligibility Details

Each customer record retains:

- Campaign ID
- User ID
- Eligibility window
- First deposit transaction ID
- First trade transaction ID
- Qualifying trading volume
- Eligibility status
- Decision reason
- Calculated reward

### Eligibility Status Definitions

| Status | Description |
|---|---|
| Pending | The eligibility window remains open and requirements are incomplete. |
| Eligible | All required conditions have been satisfied. |
| Failed | A campaign condition has been violated or the eligibility window has expired. |
| Review | Conflicting transaction information requires investigation. |

### Reward Reconciliation

The following controls must pass before a batch is marked complete.

- Each campaign and user combination is unique.
- Reward totals match customer-level eligibility records.
- Reward tier counts reconcile with estimated expenditure.
- Individual reward changes reconcile with the overall batch difference.
- Customers under manual review are excluded from approval.
- Missing reports prevent batch completion.

---

## 7. Test Scenarios & Acceptance Criteria

| User ID | Test Scenario | Expected Result |
|---|---|---|
| U001 | First deposit of 250 and trading volume of 12,000 | Eligible for 20 USDT |
| U002 | First deposit of 150 followed by another deposit of 100 | Ineligible, 0 USDT |
| U003 | First trade occurred before the first deposit | Ineligible, 0 USDT |
| U004 | Duplicate trade record with actual volume of 8,000 | Eligible for 10 USDT |
| U005 | Same deposit ID reported with amounts of 180 and 220 | Manual review |
| U006 | Trading volume increases from 8,000 to 10,000 | Reward increases from 10 to 20 USDT |
| U007 | Successful deposit with no completed trade | Pending first trade |
| U017 | A qualifying deposit arrives one day late | Reward increases from 0 to 20 USDT |

### Batch Acceptance Criteria

- Reprocessing identical inputs produces identical results.
- Duplicate transaction records do not increase trading volume.
- Late-arriving records trigger eligibility reassessment.
- Conflicting transaction amounts remain available for investigation.
- Missing source reports preserve the previous completed batch.
- The change in total reward expenditure equals the sum of individual reward changes.

### Automated Testing Results

| Test | Result |
|---|---|
| Eligibility scenarios and repeatability | Passed |
| Missing report handling | Passed |
| Empty report handling | Passed |
| Data cutoff validation | Passed |
| Eligibility window boundaries | Passed |
| First deposit and trade ordering | Passed |

**6 out of 6 automated tests passed on Linux.**

---

## 8. Case Study — How a Late Deposit Changed Campaign Rewards

### Customer U017

A late-arriving deposit demonstrates why campaign eligibility must be recalculated throughout the campaign lifecycle.

| Timestamp (UTC) | Customer Activity | Operational Result |
|---|---|---|
| June 1, 09:00 | Campaign enrolment completed | Eligibility window closes June 8 at 09:00 |
| June 3, 10:00 | First deposit of 250 USDT completed | Deposit is missing from the first export |
| June 3, 11:00 | First contract trade of 12,000 USDT completed | Trade is visible but deposit remains unconfirmed |
| June 3, 18:00 | Batch 01 processed | Pending deposit, estimated reward of 0 USDT |
| June 4, 10:01 | Deposit record becomes available | Historical deposit completion time is confirmed |
| June 4, 18:00 | Batch 02 processed | Eligible for 20 USDT |

The workflow reassesses eligibility using the original transaction completion timestamp.

The deposit occurred before the first trade, and both events occurred within the customer's eligibility window.

### Batch Comparison

| Metric | Batch 01 | Batch 02 | Change |
|---|---:|---:|---:|
| Total Enrolments | 8 | 8 | 0 |
| Awaiting First Deposit | 1 | 0 | -1 |
| Awaiting First Trade | 1 | 1 | 0 |
| Eligible Users | 3 | 4 | +1 |
| Ineligible Users | 2 | 2 | 0 |
| Manual Review | 1 | 1 | 0 |
| Standard Reward Recipients | 2 | 1 | -1 |
| Premium Reward Recipients | 1 | 3 | +2 |
| Estimated Rewards (USDT) | 40 | 70 | +30 |

### Reward Change Breakdown

| User ID | Previous Reward | Updated Reward | Difference | Reason |
|---|---:|---:|---:|---|
| U006 | 10 | 20 | +10 | Trading volume reached 10,000 USDT |
| U017 | 0 | 20 | +20 | Late deposit confirmed eligibility |
| **Total** | | | **+30** | |

### Final Reconciliation

Batch 01:

    (2 × 10) + (1 × 20) = 40 USDT

Batch 02:

    (1 × 10) + (3 × 20) = 70 USDT

Batch Difference:

    70 - 40 = 30 USDT

Individual Reward Changes:

    10 + 20 = 30 USDT

**Reconciliation Status: PASSED**

One customer remains under manual review and is excluded from the approval list.

---

## 9. How to Run

### Requirements

- Python 3.10 or later
- Python standard library
- Synthetic campaign datasets

### Execute Campaign Reconciliation

```bash
python3 reconcile.py
```

### Run Automated Tests

```bash
python3 -m unittest -v
```

### Generate the Dashboard

```bash
python3 dashboard.py
```

Open `docs/review.html` in a web browser to explore customer-level decisions and transaction records.

### Run Individual Processing Stages

```bash
python3 reconcile.py 01
python3 reconcile.py 02
python3 reconcile.py 03
```

---

## 10. Technical Skills Demonstrated

- Marketing Operations Automation
- Business Process Analysis
- Transaction Data Validation
- Data Cleaning and Standardization
- Campaign Eligibility Logic
- Financial Reconciliation
- Exception Management
- Batch Processing
- Data Quality Assurance
- Automated Testing
- Workflow Design
- Alteryx and UiPath Integration
- Python Automation

---

## 11. Data Privacy & Project Scope

All datasets in this repository are synthetic.

No customer personal information, proprietary transaction records, internal credentials or confidential production systems are included.

This project demonstrates a reproducible marketing operations workflow. It does not execute financial transfers or distribute real customer rewards.