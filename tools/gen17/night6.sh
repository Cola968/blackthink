#!/bin/bash
# Runs after night5, alone on the machine: MAX-B against MAX-A2 under time control, then external calibration of Gen13 and of the best candidate.
S=$1; D=$(cd "$(dirname "$0")" && pwd); T=$(dirname $D); PY=$S/venv/bin/python; G=$S/gen17; W=$G/e; E=$G/elite
log(){ echo "$(date -u +%T) $*"; }
export OMP_NUM_THREADS=1
while pgrep -F $S/night5.pid >/dev/null 2>&1; do sleep 60; done
log "night5 ended: $(tail -1 $S/night5.log | cut -c1-120)"
A=$S/speed/pgolto/blackthink; B=$S/speed-maxb/pgolto/blackthink; NET=$W/nets/gen13-s1.bnn
op=$E/maxb-openings.txt; [ -s $op ] || $PY $T/research_scaling/calib_openings.py $S/build-wide/blackthink $T/../docs/holdout/20261223 600 $op "$S/scale/pool2*.btd" || log OPENINGS-FAILED
o=(); for x in EvalFile=$NET PawnHist=1 ContHist=1 CaptHist=1 BadCaptOrder=2 IIR=1 TTEval=2 Razor=1 LmrAdapt=1 LmrHist=1 HistPrune=1 FutLmr=1; do o+=(--cand-opt $x --base-opt $x); done
log "MAX-B vs MAX-A2, both PGO+LTO, 4+0.04"
$PY $T/sprt.py --candidate $B --baseline $A "${o[@]}" --openings $op --tc 4+0.04 --concurrency 3 --max-pairs 600 --no-sprt-stop --pgn $E/maxb.pgn --state $E/maxb.jsonl > $E/maxb.log 2>&1
log "MAXB $(grep '^final:' $E/maxb.log)"
log "external calibration Gen13"; $T/research_scaling/calib.sh $S $NET $S/calib/match-gen13 > $G/calib-gen13.log 2>&1; log "CALIB-GEN13 $(tail -4 $G/calib-gen13.log | tr '\n' ';')"
BEST=$($PY - <<PY
import json,glob
m=[x for f in glob.glob('$W/summary-elite-*.json') for x in json.load(open(f))['matches'] if x['base']=='gen13' and x['ci'][0]>0]
print(max(m,key=lambda x:x['elo'])['cand'] if m else '')
PY
)
if [ -n "$BEST" ]; then log "external calibration $BEST"; $T/research_scaling/calib.sh $S $W/nets/$BEST-s1.bnn $S/calib/match-best > $G/calib-best.log 2>&1; log "CALIB-BEST $(tail -4 $G/calib-best.log | tr '\n' ';')"; fi
log NIGHT6-DONE
