#!/bin/bash
# Work queue that can be extended while it runs. usage: day.sh WORKDIR
# $W/queue.txt: one job per line ("gen GAMES" | "stage RECIPE"); finished or failed lines are recorded in $W/queue.done.
W=$1; . $W/env.sh; H=$(cd "$(dirname "$0")" && pwd); PY=${PY:-python3}
export OMP_NUM_THREADS=1 OMP_WAIT_POLICY=PASSIVE
log(){ echo "$(date -u +%T) $*"; }
touch $W/queue.done
while [ $(date +%s) -lt $DEADLINE ]; do
  job=$(grep -vxF -f $W/queue.done $W/queue.txt | grep -v '^\s*$' | head -1)
  [ -z "$job" ] && break
  log "start $job"; set -- $job
  case $1 in
    gen) PY=$PY $H/gen.sh $W $GENENGINE $SELFPLAY $2 >> $W/gen.log 2>&1 || log "FAIL $job" ;;
    stage) $PY $H/run.py $H/recipes/$2.json $W/w --lr $(cat $W/lr.txt) >> $W/$2.log 2>&1 || log "FAIL $job"; bash $H/publish.sh $W "stage $2" ;;
  esac
  echo "$job" >> $W/queue.done; log "done $job"
done
log QUEUE-EMPTY
