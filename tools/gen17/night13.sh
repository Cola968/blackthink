#!/bin/bash
# After night12. (1) Is Gen13's own output offset/scale optimal? Output-layer-only variants against Gen13 (screen, selection only).
# No training here.  RESEARCH_ONLY.
S=$1; D=$(cd "$(dirname "$0")" && pwd); T=$(dirname $D); PY=$S/venv/bin/python; G=$S/gen17; W=$G/e; E=$G/elite
log(){ echo "$(date -u +%T) $*"; }
. $S/scale/env.sh; export G17=$G OMP_NUM_THREADS=1
while pgrep -F $S/night12.pid >/dev/null 2>&1; do sleep 60; done
opts=(); for x in PawnHist=1 ContHist=1 CaptHist=1 BadCaptOrder=2 IIR=1 TTEval=2 Razor=1 LmrAdapt=1 LmrHist=1 HistPrune=1 FutLmr=1; do opts+=(--cand-opt $x --base-opt $x); done
for v in "offm25 1.0 -25" "offm12 1.0 -12" "offp12 1.0 12" "sc090 0.9 0" "sc111 1.11 0"; do
  set -- $v; c=gen13$1
  for s in 1 2; do $PY $D/scale_net.py $W/nets/gen13-s$s.bnn $W/nets/$c-s$s.bnn $2 $3 >/dev/null && $PY $T/sprt.py --candidate $S/build-wide/blackthink --baseline $S/build-wide/blackthink "${opts[@]}" --cand-opt EvalFile=$W/nets/$c-s$s.bnn --base-opt EvalFile=$W/nets/gen13-s$s.bnn --openings $W/openings/s$s.txt --nodes 5000 --concurrency 4 --max-pairs 786 --no-sprt-stop --state $E/scale-$c-s$s.jsonl > $E/scale-$c-s$s.log 2>&1; done
  log "$c $(for s in 1 2; do grep '^final:' $E/scale-$c-s$s.log | grep -o 'Elo [^ ]* \[[^]]*\]'; done | tr '\n' ' ')"
done
# The 2.5M normalised training is held back: it starts only after a documented data release (order in issue #57, 2026-12-25 16:08Z).
log NIGHT13-DONE
