#!/bin/bash
# Label depth on identical rows: 260,000 rows with 80k-node Gen13 labels against the same rows with 20k labels, same training budget.
S=$1; D=$(cd "$(dirname "$0")" && pwd); T=$(dirname $D); PY=$S/venv/bin/python; G=$S/gen17; W=$G/e; E=$G/elite
log(){ echo "$(date -u +%T) $*"; }
. $S/scale/env.sh; export G17=$G OMP_NUM_THREADS=1
TE=$S/speed/pgolto/blackthink
log "label 260k at 80k nodes"; $PY $D/own_label.py $TE $G/nets/gen13-c0.bnn $G/rows/train.btd $E/d80 --nodes 80000 --parts 0:13 --workers 4 > $G/lab80.log 2>&1 || { log LABEL-FAILED; exit 1; }
mkdir -p $E/d20s; for i in $(seq -w 0 12); do ln -sf $E/d20/part-000$i.npy $E/d20s/; done
$PY $D/own_targets.py $G/rows/train.btd $E/d80 $E/t/d80.btd > $G/t80.log 2>&1 && $PY $D/own_targets.py $G/rows/train.btd $E/d20s $E/t/d20s.btd > $G/t20s.log 2>&1 || { log TARGETS-FAILED; exit 1; }
python3 - $D <<'PY'
import json,sys; d=sys.argv[1]; r=json.load(open(d+'/elite-b.json')); base={'lr':3e-5,'visits':1000000,'extra':['--save-every-epoch']}
r['arms']={'deep20':dict(base,sources=[['$G17/elite/t/d20s.btd',255000]]),'deep80':dict(base,sources=[['$G17/elite/t/d80.btd',255000]])}
r['matches']=[['deep80','deep20',{'nodes':5000,'pairs':1572}],['deep80','gen13',{'nodes':5000,'pairs':786}],['deep20','gen13',{'nodes':5000,'pairs':786}]]; json.dump(r,open(d+'/elite-d.json','w'))
PY
log "pilot depth"; OMP_NUM_THREADS=4 $PY $T/research_scaling/run.py $D/elite-d.json $W --jobs 1 --threads 4 > $G/elite-d.log 2>&1 || { log "PILOT-FAILED $(tail -1 $G/elite-d.log)"; exit 1; }
log "elite-d $(grep ' vs ' $G/elite-d.log | grep '\[' | tr '\n' ';')"
mkdir -p $S/wt-nets/gen17/inference; cp --update=none $W/nets/deep*.bnn $S/wt-nets/gen17/inference/
log NIGHT8-DONE
