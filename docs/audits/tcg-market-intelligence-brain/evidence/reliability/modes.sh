# Nonsense and partial answers, through the real worker. Each starts from the same good installation.
H=/home/user/audit/lab/reliability; Q="bash $H/ctl.sh q"
$Q "drop table if exists lab_good; create table lab_good as select id,amount from price_products" >/dev/null
n=10
for m in "$@"; do
 n=$((n+1)); echo "=== $m"
 bash $H/fresh.sh 2>/dev/null
 $Q "drop table if exists lab_good; create table lab_good as select id,amount from price_products; update price_products set seen_at=seen_at-interval '10 days'; delete from job_runs where job='prices.update'" >/dev/null
 echo "$m version=v$n" | tr '_' ' ' > /tmp/gosrel-mode
 bash $H/call.sh prices.update >/dev/null; sleep ${W:-7}
 $Q "select split_part(idempotency_key,':',3) as part,status,summary from job_runs where job='pricing.sync' and idempotency_key like '%v$n' or idempotency_key like '%:version' order by 1"
 $Q "select 'changed amounts',count(*) filter (where p.amount is distinct from g.amount),'null',count(*) filter (where p.amount is null),'not seen for 10 days',count(*) filter (where p.seen_at<now()-interval '9 days'),'of',count(*) from price_products p join lab_good g using(id)"
 bash $H/newslot.sh 3
 $Q "select 'ranked with old seen_at',count(*) filter (where p.seen_at<now()-interval '9 days'),'jumped',count(*) filter (where jumped),'of',count(*) from market_signals s join price_products p on p.id=s.product_id"
 bash $H/call.sh notifications.check >/dev/null; sleep 2; $Q "select 'alerts',count(*) from alerts"
done
