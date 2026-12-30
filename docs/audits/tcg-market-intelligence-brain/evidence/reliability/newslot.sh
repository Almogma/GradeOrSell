# As if the next six-hour slot came: forget the run of this slot, then let the real worker rank.
bash /home/user/audit/lab/reliability/ctl.sh q "delete from job_runs where job='intelligence.rank'" >/dev/null
bash /home/user/audit/lab/reliability/call.sh intelligence.rank >/dev/null; sleep ${1:-4}
bash /home/user/audit/lab/reliability/ctl.sh q "select job,status,attempts,summary from job_runs where job='intelligence.rank'"
