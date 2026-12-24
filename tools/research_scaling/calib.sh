#!/bin/bash
# External pilot calibration, run alone on the machine. usage: calib.sh SCRATCHPAD [NET MATCHDIR]  (RESEARCH_ONLY, no CCRL claim)
# Opponents rotate in blocks, so that every interim report covers all of them: 5, 17, 50, 100 pairs per opponent.
S=$1; C=$S/calib; T=$(cd "$(dirname "$0")/.." && pwd); PY=$S/venv/bin/python
NET=${2:-$S/scale/w/nets/n8000-e8-s1.bnn}; M=${3:-$C/match}
mkdir -p $M
log(){ echo "$(date -u +%T) $*"; }
(cd $C/bin && sha256sum *) > $C/engines.sha256
[ -s $C/openings.txt ] || $PY $T/research_scaling/calib_openings.py $S/build-wide/blackthink $T/../docs/holdout/20261223 100 $C/openings.txt "$S/scale/pool*.btd" || exit 1
cand=(--cand-opt EvalFile=$NET --cand-opt Hash=64 --cand-opt Threads=1)
for o in PawnHist=1 ContHist=1 CaptHist=1 BadCaptOrder=2 IIR=1 TTEval=2 Razor=1 LmrAdapt=1 LmrHist=1 HistPrune=1 FutLmr=1; do cand+=(--cand-opt $o); done
for pairs in 5 17 50 100; do
  for e in drofa-4.1.0 cadie-2.1 stash-33.0 stash-37.0; do
    base=(--base-opt Hash=64); [ $e = cadie-2.1 ] || base+=(--base-opt Threads=1)
    $PY $T/sprt.py --candidate $S/build-wide/blackthink --baseline $C/bin/$e "${cand[@]}" "${base[@]}" --openings $C/openings.txt \
      --tc 10+0.1 --concurrency 3 --max-pairs $pairs --no-sprt-stop --pgn $M/$e.pgn --state $M/$e.jsonl > $M/$e.log 2>&1 || log "ERROR $e $(tail -2 $M/$e.log)"
  done
  log "ROUND $pairs pairs per opponent"; $PY $T/research_scaling/calib_elo.py $M
done
log CALIB-DONE
