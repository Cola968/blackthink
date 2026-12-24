#!/bin/bash
# GEN17 INDEPENDENT chain: own teacher only (Gen13 net, MAX-A2 search). usage: night4.sh SCRATCHPAD   resumable, RESEARCH_ONLY
S=$1; D=$(cd "$(dirname "$0")" && pwd); T=$(dirname $D); PY=$S/venv/bin/python; G=$S/gen17; W=$G/e; E=$G/elite; N=$S/night2
log(){ echo "$(date -u +%T) $*"; }
. $S/scale/env.sh; export G17=$G OMP_NUM_THREADS=1
TE=$S/build-wide/blackthink
lab(){ $PY $D/own_label.py $TE $G/nets/gen13-c0.bnn $G/rows/$1.btd $E/$2 --nodes $3 --parts $4 --workers 4 "${@:5}"; }
pilot(){ OMP_NUM_THREADS=4 $PY $T/research_scaling/run.py $D/$1.json $W --jobs 1 --threads 4 > $G/$1.log 2>&1 || { log "PILOT-FAILED $1 $(tail -1 $G/$1.log)"; exit 1; }; log "$1 $(tail -6 $G/$1.log | grep ' vs ' | tr '\n' ';')"; }
backup(){ best=$($PY -c "import json;print(max([x for x in json.load(open('$W/summary-$1.json'))['matches'] if x['base']!='b500'],key=lambda x:x['elo'])['cand'])"); C=$(git -C $T rev-parse HEAD)
  for s in 1 2; do $PY $D/secure.py $W $best-s$s $S/wt-nets/gen17 $C || log "SECURE-FAILED $best-s$s"; done; cp $W/summary-$1.json $S/wt-nets/gen17/
  (cd $S/wt-nets && git add gen17 && git commit -qm "GEN17 $1: $best, both seeds, with optimizer state (RESEARCH_ONLY, own teacher)

Co-Authored-By: Claude Sonnet 5.6 <noreply@anthropic.com>
Claude-Session: https://claude.ai/code/session_0114tTx4L6P8apQKdDHAtvrY" && git push -q origin HEAD:claude/research-nets-20261224) && log "secured $best" || log PUSH-FAILED; }
until grep -q '^final:' $N/match/n7a-vs-gen13-tc.log; do sleep 15; done
log "BASE $(grep '^final:' $N/match/n7a-vs-gen13-tc.log)"
log "label val"; lab val t/val-lab 20000 0:1 --rows $E/val-idx.npy && $PY $D/own_targets.py $G/rows/val.btd $E/t/val-lab $E/t/val20k.btd --index $E/val-idx.npy || { log VAL-FAILED; exit 1; }
log "label ELITE-100K"; lab train d20 20000 0:5 && $PY $D/own_targets.py $G/rows/train.btd $E/d20 $E/t/a.btd || { log LABEL-FAILED; exit 1; }
log "TRAINING-START pilot elite-a"; pilot elite-a
log speed; bash $T/research_scaling/pgo.sh $S $G/nets/gen13-c0.bnn $S/wt-maxb $S/speed-maxb > $G/speed-maxb.log 2>&1; bash $T/research_scaling/pgo.sh $S $G/nets/gen13-c0.bnn $S/wt-wide $S/speed > $G/speed-max.log 2>&1
log "max $(tail -7 $G/speed-max.log | tr '\n' ';')"; log "maxb $(tail -7 $G/speed-maxb.log | tr '\n' ';')"
grep -q 'repeats: True' $G/speed-max.log && [ -x $S/speed/pgolto/blackthink ] && TE=$S/speed/pgolto/blackthink   # identical node counts: same labels, faster
log "label ELITE-500K with $TE"; lab train d20 20000 0:25 && lab train d5 5000 0:25 && $PY $D/own_targets.py $G/rows/train.btd $E/d20 $E/t/b20.btd && $PY $D/own_targets.py $G/rows/train.btd $E/d5 $E/t/b5.btd || { log LABEL-FAILED; exit 1; }
pilot elite-b; backup elite-b
log "label ELITE-1M"; lab train d20 20000 0:50 && $PY $D/own_targets.py $G/rows/train.btd $E/d20 $E/t/c20.btd; log NIGHT4-DONE
