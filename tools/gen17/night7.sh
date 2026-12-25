#!/bin/bash
# The MAX-B time-control test of night6 did not run (opening generator crashed, fixed). Run it after night6, alone on the machine.
S=$1; D=$(cd "$(dirname "$0")" && pwd); T=$(dirname $D); PY=$S/venv/bin/python; G=$S/gen17; W=$G/e; E=$G/elite
log(){ echo "$(date -u +%T) $*"; }
export OMP_NUM_THREADS=1
while pgrep -F $S/night6.pid >/dev/null 2>&1; do sleep 60; done
A=$S/speed/pgolto/blackthink; B=$S/speed-maxb/pgolto/blackthink; NET=$W/nets/gen13-s1.bnn
op=$E/maxb-openings.txt; [ -s $op ] || $PY $T/research_scaling/calib_openings.py $S/build-wide/blackthink $T/../docs/holdout/20261223 600 $op "$S/scale/pool2*.btd" || { log OPENINGS-FAILED; exit 1; }
o=(); for x in EvalFile=$NET PawnHist=1 ContHist=1 CaptHist=1 BadCaptOrder=2 IIR=1 TTEval=2 Razor=1 LmrAdapt=1 LmrHist=1 HistPrune=1 FutLmr=1; do o+=(--cand-opt $x --base-opt $x); done
log "MAX-B vs MAX-A2, both PGO+LTO, 4+0.04"
$PY $T/sprt.py --candidate $B --baseline $A "${o[@]}" --openings $op --tc 4+0.04 --concurrency 3 --max-pairs 600 --no-sprt-stop --pgn $E/maxb.pgn --state $E/maxb.jsonl > $E/maxb.log 2>&1
log "MAXB $(grep '^final:' $E/maxb.log || tail -2 $E/maxb.log)"
log NIGHT7-DONE
