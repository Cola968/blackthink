#!/bin/bash
# Overnight queue, restartable at any point (every stage skips what is finished).  usage: night.sh WORKDIR   (needs WORKDIR/env.sh)
W=$1; . $W/env.sh; H=$(cd "$(dirname "$0")" && pwd); PY=${PY:-python3}; DEADLINE=${DEADLINE:?epoch seconds}
export OMP_NUM_THREADS=1 OMP_WAIT_POLICY=PASSIVE
log(){ echo "$(date -u +%T) $*"; }
late(){ [ $(date +%s) -ge $DEADLINE ]; }
gen(){ log "gen to $1 games"; PY=$PY $H/gen.sh $W $GENENGINE $SELFPLAY $1 >> $W/gen.log 2>&1 || log "FAIL gen"; }
stage(){ # recipe
  late && return
  local lr=$(cat $W/lr.txt 2>/dev/null || echo 1e-3)
  log "stage $1 (lr $lr)"; $PY $H/run.py $H/recipes/$1.json $W/w --lr $lr >> $W/$1.log 2>&1 || log "FAIL $1 (see $1.log)"
  bash $H/publish.sh $W "stage $1"; log "done $1"
}
relabel(){ late && return; log "relabel $1"; $PY $H/relabel.py $GENENGINE $W/ex0 $W/re$1 --rows 500000 --nodes ${1%k}000 >> $W/relabel$1.log 2>&1 || log "FAIL relabel $1"; }
pilot(){ [ -f $W/lr.txt ] && return
  $PY $H/run.py $H/recipes/1-lr.json $W/w >> $W/1-lr.log 2>&1 || { log "FAIL pilot"; return; }
  $PY - $W <<'P'
import re, sys
w = sys.argv[1]
best = min((float(re.findall(r'val_loss ([0-9.]+)', open(f'{w}/w/runs/lr{t}-s1.log').read())[-1]), v) for t, v in (('05', '5e-4'), ('10', '1e-3'), ('20', '2e-3')))
open(f'{w}/lr.txt', 'w').write(best[1])
P
  log "pilot lr $(cat $W/lr.txt)"; bash $H/publish.sh $W "learning-rate pilot"; }
# one heavy load at a time: data generation alone, then trainings (2 x 2 threads), then matches
late || gen 200000
pilot
stage 2-curve
stage 3-epochs-diversity
# 2026-12-24 04:20: reordered after the training-length result; the other stages do not fit before the deadline
stage 9-visits
stage 10-equal-epochs
stage 7-v4
stage 5-warm
log NIGHT-DONE
