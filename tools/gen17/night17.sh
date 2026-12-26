#!/bin/bash
# Preregistered test (owner order 2026-12-26): HistPruneSafe 1 vs 0, identical PGO+LTO binary (6134f14e), MAX-A2 options, Gen13, 10+0.1.
# Fixed before the start: 3000 pairs, no early stop, time forfeits count as played, paired 95 % interval.
# Restartable via --state. Openings: hps_openings.py SCRATCHPAD 3000 OUT (must exist).
S=$1; T=$(cd "$(dirname "$0")/.." && pwd); PY=$S/venv/bin/python; E=$S/gen17/elite
log(){ echo "$(date -u +%T) $*"; }
export OMP_NUM_THREADS=1; A=$S/hps/pgolto/blackthink; op=$E/hps-openings.txt; NET=$S/gen17/e/nets/gen13-s1.bnn
[ "$(wc -l < $op)" = 3000 ] || { log OPENINGS-MISSING; exit 1; }
log "binary $(sha256sum $A | cut -c1-12) net $(sha256sum $NET | cut -c1-12) openings $(sha256sum $op | cut -c1-12)"
o=(); for x in EvalFile=$NET PawnHist=1 ContHist=1 CaptHist=1 BadCaptOrder=2 IIR=1 TTEval=2 Razor=1 LmrAdapt=1 LmrHist=1 HistPrune=1 FutLmr=1; do o+=(--cand-opt $x --base-opt $x); done
$PY $T/sprt.py --candidate $A --baseline $A "${o[@]}" --cand-opt HistPruneSafe=1 --openings $op --tc 10+0.1 --concurrency 3 --max-pairs 3000 --no-sprt-stop --pgn $E/hps.pgn --state $E/hps.jsonl > $E/hps.log 2>&1
log "HPS $(grep '^final:' $E/hps.log || tail -2 $E/hps.log)"
log NIGHT17-DONE
