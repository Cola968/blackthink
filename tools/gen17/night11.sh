#!/bin/bash
# Root-cause test after night10: (1) is the loss of b500 (-25) only its inflated evaluation scale? b500 scaled back by its slope, and
# Gen13 scaled up by the same factor, each against Gen13. (2) Same training as b500 but with labels divided by the label/static slope.
S=$1; D=$(cd "$(dirname "$0")" && pwd); T=$(dirname $D); PY=$S/venv/bin/python; G=$S/gen17; W=$G/e; E=$G/elite
log(){ echo "$(date -u +%T) $*"; }
. $S/scale/env.sh; export G17=$G OMP_NUM_THREADS=1
while pgrep -F $S/night10.pid >/dev/null 2>&1; do sleep 60; done
$PY - <<PY
import numpy as np
d=np.fromfile('$E/t/b20.btd',np.uint8).reshape(-1,32).copy(); s=d[:,24:26].copy().view('<i2').reshape(-1)
d[:,24:26]=np.clip(np.rint((s-28.5)/1.134),-2000,2000).astype('<i2').reshape(-1,1).view(np.uint8); d.tofile('$E/t/b20n.btd'); print('normalised',len(d))
PY
python3 - $D <<'PY'
import json,sys; d=sys.argv[1]; r=json.load(open(d+'/elite-b.json'))
r['arms']={'norm':{'sources':[['$G17/elite/t/b20n.btd',495000]],'extra':['--save-every-epoch']}}
r['matches']=[['norm','gen13',{'nodes':5000,'pairs':1572}]]; json.dump(r,open(d+'/elite-n.json','w'))
PY
log "pilot norm (same recipe as b500, normalised labels)"; OMP_NUM_THREADS=4 $PY $T/research_scaling/run.py $D/elite-n.json $W --jobs 1 --threads 4 > $G/elite-n.log 2>&1 || log "PILOT-FAILED $(tail -1 $G/elite-n.log)"
log "elite-n $(grep ' vs ' $G/elite-n.log | grep '\[' | tr '\n' ';')"
mkdir -p $S/wt-nets/gen17/inference; cp --update=none $W/nets/norm-s*.bnn $S/wt-nets/gen17/inference/
for x in 1 2; do $PY $D/secure.py $W norm-s$x $S/wt-nets/gen17 $(git -C $T rev-parse HEAD) || log SECURE-FAILED; done
(cd $S/wt-nets && cd gen17/inference && sha256sum *.bnn > SHA256SUMS && cd $S/wt-nets && git add gen17 && git commit -qm "Back up label-normalised candidate (RESEARCH_ONLY)" && git push -q origin HEAD:claude/research-nets-20261224) || log PUSH-FAILED
log "norm secured $(git -C $S/wt-nets rev-parse --short HEAD) $(sha256sum $W/nets/norm-s1.bnn $W/nets/norm-s2.bnn | awk '{print $1}' | tr '\n' ' ')"
for s in 1 2; do $PY $D/scale_net.py $W/nets/b500-s$s.bnn $W/nets/b500ra-s$s.bnn 0.9334 -23.9 && $PY $D/scale_net.py $W/nets/gen13-s$s.bnn $W/nets/gen13aff-s$s.bnn 1.0713 25.6 && $PY $D/scale_net.py $W/nets/gen13-s$s.bnn $W/nets/gen13off-s$s.bnn 1.0 25.6 || { log SCALE-FAILED; exit 1; }; done
opts=(); for x in PawnHist=1 ContHist=1 CaptHist=1 BadCaptOrder=2 IIR=1 TTEval=2 Razor=1 LmrAdapt=1 LmrHist=1 HistPrune=1 FutLmr=1; do opts+=(--cand-opt $x --base-opt $x); done
for c in b500ra gen13aff gen13off; do
  for s in 1 2; do $PY $T/sprt.py --candidate $S/build-wide/blackthink --baseline $S/build-wide/blackthink "${opts[@]}" --cand-opt EvalFile=$W/nets/$c-s$s.bnn --base-opt EvalFile=$W/nets/gen13-s$s.bnn --openings $W/openings/s$s.txt --nodes 5000 --concurrency 4 --max-pairs 786 --no-sprt-stop --state $E/scale-$c-s$s.jsonl > $E/scale-$c-s$s.log 2>&1; done
  log "$c $(for s in 1 2; do grep '^final:' $E/scale-$c-s$s.log | grep -o 'Elo [^ ]* \[[^]]*\]'; done | tr '\n' ' ')"
done
log NIGHT11-DONE
