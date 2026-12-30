# worker/beat control: ctl.sh start-worker NAME | start-beat NAME | stop NAME | kill9 NAME | q SQL
. /home/user/audit/lab/reliability/env.sh
cd /home/user/GradeOrSell/apps/api
B=/home/user/GradeOrSell/apps/api/.venv/bin/celery; L=/tmp/gosrel-$2.log; P=/tmp/gosrel-$2.pid
case $1 in
 start-worker) setsid $B -A labapp worker --concurrency ${CONC:-2} -n $2@lab >>$L 2>&1 </dev/null & echo $! >$P;;
 start-beat) setsid $B -A labapp beat --schedule /tmp/gosrel-$2-schedule >>$L 2>&1 </dev/null & echo $! >$P;;
 stop) kill -TERM $(cat $P);;
 kill9) kill -9 -- -$(cat $P);;
 q) psql -At -F' | ' ${QDB:-postgresql://gos_owner:owner@localhost:5432/gos_reliability} -c "$2";;
esac
