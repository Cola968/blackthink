#!/bin/bash
# Root-cause test after night10: (1) is the loss of b500 (-25) only its inflated evaluation scale? b500 scaled back by its slope, and
# Gen13 scaled up by the same factor, each against Gen13. (2) Same training as b500 but with labels divided by the label/static slope.
S=$1; D=$(cd "$(dirname "$0")" && pwd); T=$(dirname $D); PY=$S/venv/bin/python; G=$S/gen17; W=$G/e; E=$G/elite
log(){ echo "$(date -u +%T) $*"; }
. $S/scale/env.sh; export G17=$G OMP_NUM_THREADS=1
while pgrep -F $S/night10.pid >/dev/null 2>&1; do sleep 60; done
for s in 1 2; do $PY $D/scale_net.py $W/nets/b500-s$s.bnn $W/nets/b500rs-s$s.bnn 0.9332 && $PY $D/scale_net.py $W/nets/gen13-s$s.bnn $W/nets/gen13up-s$s.bnn 1.0716 || { log SCALE-FAILED; exit 1; }; done
opts=(); for x in PawnHist=1 ContHist=1 CaptHist=1 BadCaptOrder=2 IIR=1 TTEval=2 Razor=1 LmrAdapt=1 LmrHist=1 HistPrune=1 FutLmr=1; do opts+=(--cand-opt $x --base-opt $x); done
for c in b500rs gen13up; do
  for s in 1 2; do $PY $T/sprt.py --candidate $S/build-wide/blackthink --baseline $S/build-wide/blackthink "${opts[@]}" --cand-opt EvalFile=$W/nets/$c-s$s.bnn --base-opt EvalFile=$W/nets/gen13-s$s.bnn --openings $W/openings/s$s.txt --nodes 5000 --concurrency 4 --max-pairs 786 --no-sprt-stop --state $E/scale-$c-s$s.jsonl > $E/scale-$c-s$s.log 2>&1; done
  log "$c $(for s in 1 2; do grep '^final:' $E/scale-$c-s$s.log | grep -o 'Elo [^ ]* \[[^]]*\]'; done | tr '\n' ' ')"
done
$PY - <<PY
import numpy as np
d=np.fromfile('$E/t/b20.btd',np.uint8).reshape(-1,32).copy(); s=d[:,24:26].copy().view('<i2').reshape(-1)
d[:,24:26]=np.rint(s/1.134).astype('<i2').reshape(-1,1).view(np.uint8); d.tofile('$E/t/b20n.btd'); print('normalised',len(d))
PY
python3 - $D <<'PY'
import json,sys; d=sys.argv[1]; r=json.load(open(d+'/elite-b.json'))
r['arms']={'norm':{'sources':[['$G17/elite/t/b20n.btd',495000]],'extra':['--save-every-epoch']}}
r['matches']=[['norm','gen13',{'nodes':5000,'pairs':1572}]]; json.dump(r,open(d+'/elite-n.json','w'))
PY
log "pilot norm (same recipe as b500, normalised labels)"; OMP_NUM_THREADS=4 $PY $T/research_scaling/run.py $D/elite-n.json $W --jobs 1 --threads 4 > $G/elite-n.log 2>&1 || log "PILOT-FAILED $(tail -1 $G/elite-n.log)"
log "elite-n $(grep ' vs ' $G/elite-n.log | grep '\[' | tr '\n' ';')"
log NIGHT11-DONE
