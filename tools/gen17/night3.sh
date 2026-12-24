#!/bin/bash
# GEN17 chain (replaces night2.sh after the N7-A/Gen13 match). usage: night3.sh SCRATCHPAD   resumable, RESEARCH_ONLY
S=$1; D=$(cd "$(dirname "$0")" && pwd); T=$(dirname $D); PY=$S/venv/bin/python; G=$S/gen17; W=$G/w; N=$S/night2
log(){ echo "$(date -u +%T) $*"; }
until grep -q '^final:' $N/match/n7a-vs-gen13-tc.log; do sleep 20; done
log "$(grep '^final:' $N/match/n7a-vs-gen13-tc.log)"
pkill -f "$D/sf_label.py" ; sleep 1; export OMP_NUM_THREADS=1
L="$PY $D/sf_label.py $S/sf19/sf19"
log labels; $L $G/rows/val.btd $G/lab/val-n5000 --nodes 5000 --parts 0:2 --workers 4 && $L $G/rows/train.btd $G/lab/train-n5000 --nodes 5000 --parts 0:50 --workers 4 || { log LABEL-FAILED; exit 1; }
export OMP_NUM_THREADS=4
[ -f $G/t-train/targets.json ] || $PY $D/make_targets.py $G/rows/train.btd $G/lab/train-n5000 $G/t-train --base $G/warm/gen13-c0.pt || { log TARGETS-FAILED; exit 1; }
K=$($PY -c "import json;print(json.load(open('$G/t-train/targets.json'))['k_used'])")
[ -f $G/t-val/targets.json ] || $PY $D/make_targets.py $G/rows/val.btd $G/lab/val-n5000 $G/t-val --base $G/warm/gen13-c0.pt --k $K --map $G/t-train/targets.json || { log TARGETS-FAILED; exit 1; }
. $S/scale/env.sh; export G17=$G
cp $D/pilot1.json $W/pilot1.json
log pilot1; $PY $T/research_scaling/run.py $W/pilot1.json $W --jobs 1 --threads 4 > $G/pilot1.log 2>&1 || { log "PILOT-FAILED $(tail -1 $G/pilot1.log)"; exit 1; }
log PILOT1-DONE
# back up the best arm (both seeds) on the private nets branch, restore-checked
BEST=$($PY -c "import json;m=[x for x in json.load(open('$W/summary-pilot1.json'))['matches']];print(max(m,key=lambda x:x['elo'])['cand'])"); log "best pilot arm $BEST"
C=$(git -C $T rev-parse HEAD); for s in 1 2; do $PY $D/secure.py $W $BEST-s$s $S/wt-nets/gen17 $C || log "SECURE-FAILED $BEST-s$s"; done
cp $W/summary-pilot1.json $S/wt-nets/gen17/; (cd $S/wt-nets && git add gen17 && git commit -qm "GEN17 pilot 1: $BEST, both seeds, with optimizer state (RESEARCH_ONLY)

Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>
Claude-Session: https://claude.ai/code/session_0114tTx4L6P8apQKdDHAtvrY" && git push -q origin HEAD:claude/research-nets-20261224) && log secured || log PUSH-FAILED
# MAX-B speed builds against the unchanged MAX-A2 build of the same compiler
log speed; bash $T/research_scaling/pgo.sh $S $S/recovered/gen13-c0.bnn $S/wt-maxb $S/speed-maxb > $G/speed-maxb.log 2>&1; bash $T/research_scaling/pgo.sh $S $S/recovered/gen13-c0.bnn $S/wt-wide $S/speed > $G/speed-max.log 2>&1; log "$(tail -6 $G/speed-maxb.log | tr '\n' ';')"
# more teacher labels for the scale-up
log labels2; OMP_NUM_THREADS=1 $L $G/rows/train.btd $G/lab/train-n5000 --nodes 5000 --parts 50:200 --workers 4 || log LABEL2-FAILED
log NIGHT3-DONE
