#!/bin/bash
# BT-B-001: one feature against MAX-A2: NodeTM=1 vs NodeTM=0, same binary (PGO+LTO, MAX-A2), Gen13, 4+0.04, 1000 pairs, fresh openings,
# no early stop. Fixed in advance: a gain counts only if the 95 % interval lies above zero.
S=$1; D=$(cd "$(dirname "$0")" && pwd); T=$(dirname $D); PY=$S/venv/bin/python; G=$S/gen17; E=$G/elite
log(){ echo "$(date -u +%T) $*"; }
export OMP_NUM_THREADS=1
A=$S/speed/pgolto/blackthink; op=$E/nodetm-openings.txt
[ -s $op ] || $PY $T/research_scaling/calib_openings.py $S/build-wide/blackthink $T/../docs/holdout/20261223 1000 $op "$S/scale/pool2*.btd" 2026122591 || { log OPENINGS-FAILED; exit 1; }
o=(); for x in EvalFile=$G/e/nets/gen13-s1.bnn PawnHist=1 ContHist=1 CaptHist=1 BadCaptOrder=2 IIR=1 TTEval=2 Razor=1 LmrAdapt=1 LmrHist=1 HistPrune=1 FutLmr=1; do o+=(--cand-opt $x --base-opt $x); done
log "NodeTM 1 vs 0, 4+0.04, 1000 pairs"
$PY $T/sprt.py --candidate $A --baseline $A "${o[@]}" --cand-opt NodeTM=1 --openings $op --tc 4+0.04 --concurrency 3 --max-pairs 1000 --no-sprt-stop --pgn $E/nodetm.pgn --state $E/nodetm.jsonl > $E/nodetm.log 2>&1
log "NODETM $(grep '^final:' $E/nodetm.log || tail -2 $E/nodetm.log)"
log NIGHT10-DONE
