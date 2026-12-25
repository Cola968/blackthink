#!/bin/bash
# After night12. (1) Is Gen13's own output offset/scale optimal? Output-layer-only variants against Gen13 (screen, selection only).
# (2) The corrected (normalised) label recipe with 5x the data: does it get past Gen13?  RESEARCH_ONLY.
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
$PY - <<PY
import numpy as np
d=np.fromfile('$E/t/d20full.btd',np.uint8).reshape(-1,32).copy(); s=d[:,24:26].copy().view('<i2').reshape(-1)
d[:,24:26]=np.clip(np.rint((s-28.5)/1.134),-2000,2000).astype('<i2').reshape(-1,1).view(np.uint8); d.tofile('$E/t/d20fulln.btd'); print('normalised',len(d))
PY
python3 - $D <<'PY'
import json,sys; d=sys.argv[1]; r=json.load(open(d+'/elite-n.json'))
r['arms']={'normbig':{'sources':[['$G17/elite/t/d20fulln.btd',2500000]],'visits':20000000,'extra':['--save-every-epoch']}}
r['matches']=[['normbig','gen13',{'nodes':5000,'pairs':1572}]]; json.dump(r,open(d+'/elite-nb.json','w'))
PY
log "pilot normbig (2.5M normalised, 8 epochs)"; OMP_NUM_THREADS=4 $PY $T/research_scaling/run.py $D/elite-nb.json $W --jobs 1 --threads 4 > $G/elite-nb.log 2>&1 || log "PILOT-FAILED $(tail -1 $G/elite-nb.log)"
log "elite-nb $(grep ' vs ' $G/elite-nb.log | grep '\[' | tr '\n' ';')"
mkdir -p $S/wt-nets/gen17/inference; cp --update=none $W/nets/normbig-s*.bnn $S/wt-nets/gen17/inference/
for s in 1 2; do $PY $D/secure.py $W normbig-s$s $S/wt-nets/gen17 $(git -C $T rev-parse HEAD) || log SECURE-FAILED; done
(cd $S/wt-nets/gen17/inference && sha256sum *.bnn > SHA256SUMS && cd $S/wt-nets && git add gen17 && git commit -qm "Back up normbig candidate (RESEARCH_ONLY)" && git push -q origin HEAD:claude/research-nets-20261224) || log PUSH-FAILED
log NIGHT13-DONE
