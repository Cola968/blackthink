#!/bin/bash
# Independent confirmation of NodeTM (+10.6 [+2.0,+19.3] at 4+0.04): longer time control 10+0.1, new openings, 600 pairs, no early stop.
# Fixed in advance: confirmed only if the 95 % interval lies above zero.
S=$1; D=$(cd "$(dirname "$0")" && pwd); T=$(dirname $D); PY=$S/venv/bin/python; G=$S/gen17; E=$G/elite
log(){ echo "$(date -u +%T) $*"; }
export OMP_NUM_THREADS=1
while pgrep -F $S/night11.pid >/dev/null 2>&1; do sleep 60; done
A=$S/speed/pgolto/blackthink; op=$E/nodetm2-openings.txt
[ -s $op ] || $PY $T/research_scaling/calib_openings.py $S/build-wide/blackthink $T/../docs/holdout/20261223 600 $op "$S/scale/pool2*.btd" 2026122592 || { log OPENINGS-FAILED; exit 1; }
o=(); for x in EvalFile=$G/e/nets/gen13-s1.bnn PawnHist=1 ContHist=1 CaptHist=1 BadCaptOrder=2 IIR=1 TTEval=2 Razor=1 LmrAdapt=1 LmrHist=1 HistPrune=1 FutLmr=1; do o+=(--cand-opt $x --base-opt $x); done
log "NodeTM 1 vs 0, 10+0.1, 600 pairs"
$PY $T/sprt.py --candidate $A --baseline $A "${o[@]}" --cand-opt NodeTM=1 --openings $op --tc 10+0.1 --concurrency 3 --max-pairs 600 --no-sprt-stop --pgn $E/nodetm2.pgn --state $E/nodetm2.jsonl > $E/nodetm2.log 2>&1
log "NODETM $(grep '^final:' $E/nodetm2.log || tail -2 $E/nodetm2.log)"
log NIGHT12-DONE
