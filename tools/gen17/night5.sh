#!/bin/bash
# After night4: hard-position mixture vs representative control at equal teacher nodes, tablebase endgame arm, independent time-control confirmation.
S=$1; D=$(cd "$(dirname "$0")" && pwd); T=$(dirname $D); PY=$S/venv/bin/python; G=$S/gen17; W=$G/e; E=$G/elite
log(){ echo "$(date -u +%T) $*"; }
. $S/scale/env.sh; export G17=$G OMP_NUM_THREADS=1
TE=$S/build-wide/blackthink; [ -x $S/speed/pgolto/blackthink ] && grep -q 'repeats: True' $G/speed-max.log && TE=$S/speed/pgolto/blackthink
until grep -q NIGHT4-DONE $S/night4.log; do grep -q 'FAILED' <(tail -1 $S/night4.log) && { log 'night4 failed'; exit 1; }; sleep 30; done
pilot(){ OMP_NUM_THREADS=4 $PY $T/research_scaling/run.py $D/$1.json $W --jobs 1 --threads 4 > $G/$1.log 2>&1 || { log "PILOT-FAILED $1 $(tail -1 $G/$1.log)"; return 1; }; log "$1 $(grep ' vs ' $G/$1.log | tr '\n' ';')"; }
# data scaling first: 1M rows at the learning rate of the best 500k arm, then 2.5M
log "quiet-position test at 500k"
mkdir -p $E/d20q; for i in $(seq -w 0 24); do ln -sf $E/d20/part-000$i.npy $E/d20q/; done
$PY $D/own_targets.py $G/rows/train.btd $E/d20q $E/t/q20.btd --quiet > $G/q20.log 2>&1 || log QUIET-TARGETS-FAILED
python3 - $D <<'PY'
import json,sys,os; d=sys.argv[1]; r=json.load(open(d+'/elite-b.json')); q=json.load(open(os.environ['G17']+'/elite/t/q20.json'))['rows']
base={'lr':3e-5,'visits':1000000,'extra':['--save-every-epoch']}
r['arms']={'ctl1m':dict(base,sources=[['$G17/elite/t/b20.btd',495000]]),'quiet':dict(base,sources=[['$G17/elite/t/q20.btd',int(q*0.99)]])}
r['matches']=[['ctl1m','gen13',{'nodes':5000,'pairs':786}],['quiet','gen13',{'nodes':5000,'pairs':786}],['quiet','ctl1m',{'nodes':5000,'pairs':786}]]; json.dump(r,open(d+'/elite-q.json','w'))
PY
OMP_NUM_THREADS=4; pilot elite-q; export OMP_NUM_THREADS=1
QUIET=$($PY -c "import json;print(int(any(m['cand']=='quiet' and m['base']=='ctl1m' and m['ci'][0]>0 for m in json.load(open('$W/summary-elite-q.json'))['matches'])))")
LR=$($PY -c "import json;print(3e-5)")
mk(){ python3 - $D "$@" <<'PY'
import json,sys; d,name,rows,lr,btd=sys.argv[1:6]; r=json.load(open(d+'/elite-b.json'))
r['arms']={name:{'sources':[['$G17/elite/t/'+btd,int(rows)]],'lr':float(lr),'visits':max(1000000,int(rows)),'extra':['--save-every-epoch']}}
r['matches']=[[name,'gen13',{'nodes':5000,'pairs':786}]]; json.dump(r,open(d+'/elite-'+name+'.json','w'))
PY
}
C20=c20.btd; R1=990000
if [ "$QUIET" = 1 ]; then $PY $D/own_targets.py $G/rows/train.btd $E/d20 $E/t/c20q.btd --quiet > $G/c20q.log 2>&1 && { C20=c20q.btd; R1=$(( $(stat -c %s $E/t/c20q.btd)/32*99/100 )); }; fi
log "1M arm lr $LR data $C20 rows $R1"; mk b1000 $R1 $LR $C20; OMP_NUM_THREADS=4; pilot elite-b1000; export OMP_NUM_THREADS=1
H=$E/hard; mkdir -p $H/pool; for i in $(seq -w 0 9); do cp -n $E/d20/part-0000$i.npy $H/pool/; done
log "hard selection (200k pool)"; $PY $D/hard_select.py $G/rows/train.btd $H/pool $H/sel --nets $G/warm/gen13-c0.pt $G/warm/n7a-mirror-seed1.pt > $H/sel.log 2>&1 || { log "SELECT-FAILED $(tail -2 $H/sel.log)"; exit 1; }
ENGINE_=$TE; $PY - $H/sel/mixture.json > $H/cmds.sh <<PY
import json,sys
for c in json.load(open(sys.argv[1]))['commands']:
    c=c.replace('\$ENGINE','$TE').replace('\$NET','$G/nets/gen13-c0.bnn')
    print('$PY $D/'+c+(' --workers 4' if c.startswith('own_label') else '')+' || exit 1')
PY
log "relabel hard/endgame/control"; bash $H/cmds.sh > $H/relabel.log 2>&1 || { log "RELABEL-FAILED $(tail -2 $H/relabel.log)"; exit 1; }
sed 's/"visits": 4000000/"visits": 800000/; s/"batch": 8192/"batch": 4096/' $H/sel/recipe.json > $D/elite-h.json
log "TB arm data"; $PY - <<PY
import numpy as np
d=np.fromfile('$S/hard-test/tb4.btd',np.uint8).reshape(-1,32); i=np.load('$S/hard-test/tb4.npy'); assert len(i)==len(d); d[i>=1000000].tofile('$E/t/tb4.btd'); print((i>=1000000).sum())
PY
N=$(( $(stat -c %s $E/t/tb4.btd)/32 )); N=$(( N>50000 ? 50000 : N ))
python3 - $D $N <<'PY'
import json,sys; d,n=sys.argv[1],int(sys.argv[2]); r=json.load(open(d+'/elite-b.json'))
base={'lr':3e-5,'visits':1000000,'extra':['--save-every-epoch']}
r['arms']={'ctl1m':dict(base,sources=[['$G17/elite/t/b20.btd',495000]]),'tb':dict(base,sources=[['$G17/elite/t/b20.btd',495000],['$G17/elite/t/tb4.btd',n]])}
r['matches']=[['tb','ctl1m',{'nodes':5000,'pairs':786}],['tb','gen13',{'nodes':5000,'pairs':786}]]; json.dump(r,open(d+'/elite-f.json','w'))
PY
pilot elite-h; pilot elite-f
# 2.5M rows: more labels (about two hours), one arm
log "label up to 2.5M"; $PY $D/own_label.py $TE $G/nets/gen13-c0.bnn $G/rows/train.btd $E/d20 --nodes 20000 --parts 0:128 --workers 4 > $G/lab25.log 2>&1 && $PY $D/own_targets.py $G/rows/train.btd $E/d20 $E/t/d20full.btd > $G/t25.log 2>&1 && { mk b2500 2500000 $LR d20full.btd; pilot elite-b2500; } || log "2.5M-FAILED"
# independent confirmation: best candidate against Gen13, fresh openings, time control; only if a pilot interval lies above zero
BEST=$($PY - <<PY
import json,glob
m=[x for f in glob.glob('$W/summary-elite-*.json') for x in json.load(open(f))['matches'] if x['base']=='gen13' and x['ci'][0]>0]
print(max(m,key=lambda x:x['elo'])['cand'] if m else '')
PY
)
if [ -n "$BEST" ]; then
  log "confirm $BEST"; C=$(git -C $T rev-parse HEAD); for s in 1 2; do $PY $D/secure.py $W $BEST-s$s $S/wt-nets/gen17 $C || log SECURE-FAILED; done
  $PY $T/research_scaling/calib_openings.py $S/build-wide/blackthink $T/../docs/holdout/20261223 400 $E/confirm-openings.txt "$S/scale/pool1*.btd"
  eo=(); for o in PawnHist=1 ContHist=1 CaptHist=1 BadCaptOrder=2 IIR=1 TTEval=2 Razor=1 LmrAdapt=1 LmrHist=1 HistPrune=1 FutLmr=1; do eo+=(--cand-opt $o --base-opt $o); done
  $PY $T/sprt.py --candidate $S/build-wide/blackthink --baseline $S/build-wide/blackthink "${eo[@]}" --cand-opt EvalFile=$W/nets/$BEST-s1.bnn --base-opt EvalFile=$W/nets/gen13-s1.bnn --openings $E/confirm-openings.txt --tc 10+0.1 --concurrency 3 --max-pairs 400 --no-sprt-stop --pgn $E/confirm.pgn --state $E/confirm.jsonl > $E/confirm.log 2>&1
  log "CONFIRM $(grep '^final:' $E/confirm.log)"
else log "no candidate with an interval above zero: no confirmation run"; fi
log NIGHT5-DONE
