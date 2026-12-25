#!/bin/bash
# Preregistered end test (owner, issue #57 comment 8074294227): NodeTM 1 vs 0, identical MAX-A2 (PGO+LTO) binary, Gen13, 10+0.1.
# Fixed before the start: 3850 pairs (about 80 % power for +6 Elo from the night12 pair variance), no early stop,
# time forfeits count as played, paired 95 % interval; confirmed only if it lies above zero. Restartable via --state.
S=$1; D=$(cd "$(dirname "$0")" && pwd); T=$(dirname $D); PY=$S/venv/bin/python; G=$S/gen17; E=$G/elite
log(){ echo "$(date -u +%T) $*"; }
export OMP_NUM_THREADS=1; A=$S/speed/pgolto/blackthink; op=$E/nodetm3-openings.txt
[ -s $op ] || $PY $D/nodetm3_openings.py $S 3850 $op || { log OPENINGS-FAILED; exit 1; }
while pgrep -F $S/night15.pid >/dev/null 2>&1; do sleep 60; done
log "binary $(sha256sum $A | cut -c1-12) net $(sha256sum $G/e/nets/gen13-s1.bnn | cut -c1-12) openings $(sha256sum $op | cut -c1-12)"
o=(); for x in EvalFile=$G/e/nets/gen13-s1.bnn PawnHist=1 ContHist=1 CaptHist=1 BadCaptOrder=2 IIR=1 TTEval=2 Razor=1 LmrAdapt=1 LmrHist=1 HistPrune=1 FutLmr=1; do o+=(--cand-opt $x --base-opt $x); done
$PY $T/sprt.py --candidate $A --baseline $A "${o[@]}" --cand-opt NodeTM=1 --openings $op --tc 10+0.1 --concurrency 3 --max-pairs 3850 --no-sprt-stop --pgn $E/nodetm3.pgn --state $E/nodetm3.jsonl > $E/nodetm3.log 2>&1
log "NODETM3 $(grep '^final:' $E/nodetm3.log || tail -2 $E/nodetm3.log)"
log NIGHT16-DONE
