# U017 | A late deposit changes the estimate

|UTC|Evidence|What an operator can conclude|
|---|---|---|
|June 1, 09:00|[Enrolment](../data/sample/batch_01/enrolments.csv) after registration at 08:00|The seven-day window closes June 8 at 09:00, exclusive.|
|June 3, 10:00|[D017](../data/sample/batch_02/deposits.csv) completes for 250 USDT|The event is still missing from the [first export](../data/sample/batch_01/deposits.csv).|
|June 3, 11:00|[F017](../data/sample/batch_01/trades.csv) executes for 12,000 USDT|By 18:00 the fill is visible. Without a confirmed deposit the [first decision](results/batch_01/eligibility_detail.csv) is pending, worth zero.|
|June 4, 10:01|D017 arrives|The completion time places the deposit one hour before F017. The [second decision](results/batch_02/eligibility_detail.csv) awards the highest tier once.|

[Compare the changes](results/batch_02/changes.csv). U017 adds 20 and U006 adds 10. The difference equals 70 − 40. Find U017 once in the [approval candidates](results/batch_02/approvals.csv). The personal window is still open, so this is an estimate.
