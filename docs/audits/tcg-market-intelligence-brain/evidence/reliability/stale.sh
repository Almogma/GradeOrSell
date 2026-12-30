# The last prices become DAYS days old, exactly as after an outage of that length.
D=$1
bash /home/user/audit/lab/reliability/ctl.sh q "update price_products set seen_at=seen_at - interval '$D days 1 minute' ; update price_snapshots set observed_at=observed_at - interval '$D days 1 minute'; delete from job_runs where job='pricing.sync'"
