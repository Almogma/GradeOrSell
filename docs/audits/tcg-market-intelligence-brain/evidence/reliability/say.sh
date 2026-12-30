. /home/user/audit/lab/reliability/env.sh; cd /home/user/GradeOrSell/apps/api
timeout 100 .venv/bin/python /home/user/audit/lab/reliability/api.py 2>/dev/null | grep -v '"event"' | cut -c1-700
