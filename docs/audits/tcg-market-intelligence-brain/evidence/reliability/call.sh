. /home/user/audit/lab/reliability/env.sh; cd /home/user/GradeOrSell/apps/api
.venv/bin/celery -A labapp call "$@" 2>/dev/null
