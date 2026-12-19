# Data dictionary

One synthetic campaign per run. Every export covers history since registration. Timestamps include a UTC offset. Amounts are positive decimal strings in USDT. IDs are case-sensitive. A dash means no observed event.

|File|Grain and fields|
|---|---|
|campaign_rules.csv|One campaign. start_at is inclusive and end_at exclusive for registration and enrolment. window_days runs from enrolment. min_deposit and volume_threshold are inclusive. base_reward and top_reward are mutually exclusive.|
|batch_manifest.csv|One source_name per batch_id. cutoff_at includes events received at that instant. export_status must be success. row_count excludes headers and includes duplicates.|
|enrolments.csv|Unique campaign_id and user_id. registered_at must precede or equal enrolled_at.|
|deposits.csv|deposit_id identifies one account event. Only success counts. amount_usdt is tested on the first success. completed_at determines order. received_at determines visibility.|
|trades.csv|fill_id identifies a contract execution. Supply executed fills only. executed_at determines order. notional_usdt contributes once after the first deposit and before window_end.|
|events.csv|One accepted event per kind and event_id. Equal timestamps within a kind sort by ID. Repeated copies keep the earliest receipt.|
|review.csv and duplicates.csv|Conflicts preserve source, CSV record number and raw values. Exact repeats report the number removed.|
|eligibility_detail.csv|One decision per enrolled user. window_start is inclusive, window_end exclusive. first_deposit_id and first_fill_id identify historical first events. eligible_volume shows post-deposit activity even when another condition fails. reward_usdt is zero outside eligible status.|
|approvals.csv|One candidate per qualifying campaign and user in the current snapshot.|
|changes.csv|Changed decisions, first IDs or volume. delta_usdt is current minus prior reward. changed_ids lists added or removed evidence IDs. Same-ID edits require comparing raw snapshots. The initial baseline is empty.|
|overview.csv|Counts by progress and tier, tier costs, total_usdt and delta_usdt. Review counts distinct people.|
|snapshot.json and STATE|Rules, enrolments and cutoff plus stage progress. Ignore stale files whenever COMPLETE is absent.|

Pending reasons are await_deposit and await_fill. Failed reasons are registration, deposit_window, low_deposit, fill_order, fill_window, no_deposit or no_fill. The last two apply after expiry. Conflicts override other decisions. Eligible reasons are base and top.
