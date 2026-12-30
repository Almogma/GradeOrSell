# A full installation: all lists and all past days fetched by the real worker, then ranked. Kept as a dump.
H=/home/user/audit/lab/reliability; O=postgresql://gos_owner:owner@localhost:5432/gos_reliability
if [ ! -f /tmp/gosrel-base.dump ]; then
 echo ok > /tmp/gosrel-mode
 psql -q $O -c "truncate price_products, job_runs, market_records, market_signals, alerts cascade"
 bash $H/call.sh prices.update >/dev/null; sleep 6
 for i in $(seq 9); do bash $H/call.sh pricing.history >/dev/null; sleep 4; done
 bash $H/newslot.sh; pg_dump -Fc $O -a -t price_products -t price_snapshots -t market_records -t market_signals -t job_runs > /tmp/gosrel-base.dump
else
 psql -q $O -c "truncate price_products, job_runs, market_records, market_signals, alerts cascade"
 pg_restore -a -d $O /tmp/gosrel-base.dump
fi
