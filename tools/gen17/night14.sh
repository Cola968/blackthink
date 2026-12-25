#!/bin/bash
# Search screen (selection only) on MAX-A2 (PGO+LTO), Gen13: one switch each, 20,000 nodes, 2 x 786 pairs.
# Fixed in advance: a candidate goes to a time-control confirmation (fresh openings) only if the pooled 95 % interval lies above zero.
S=$1; D=$(cd "$(dirname "$0")" && pwd); T=$(dirname $D); PY=$S/venv/bin/python; G=$S/gen17; W=$G/e; E=$G/elite
log(){ echo "$(date -u +%T) $*"; }
export OMP_NUM_THREADS=1; A=$S/speed/pgolto/blackthink
o=(); for x in EvalFile=$G/nets/gen13-c0.bnn PawnHist=1 ContHist=1 CaptHist=1 BadCaptOrder=2 IIR=1 TTEval=2 Razor=1 LmrAdapt=1 LmrHist=1 HistPrune=1 FutLmr=1; do o+=(--cand-opt $x --base-opt $x); done
for c in ProbCut CounterMove ContSkipNull Cont4; do
  for s in 1 2; do $PY $T/sprt.py --candidate $A --baseline $A "${o[@]}" --cand-opt $c=1 --openings $W/openings/s$s.txt --nodes 20000 --concurrency 4 --max-pairs 786 --no-sprt-stop --state $E/sw-$c-s$s.jsonl > $E/sw-$c-s$s.log 2>&1; done
  log "$c $(for s in 1 2; do grep '^final:' $E/sw-$c-s$s.log | grep -o 'Elo [^ ]* \[[^]]*\]'; done | tr '\n' ' ')"
done
log NIGHT14-DONE
