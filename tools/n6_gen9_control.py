#!/usr/bin/env python3
"""Gen9 control experiment (owner order 2026-12-17 22:2x): why were a9/a9w/a9f rejected?  Findings: not a pipeline fault but a CONFOUNDED design
(gen9 pool = 3.15M new 10k-node rows + 11.46M old 2.5k-node rows, 12 epochs x 891 steps = 10.7k steps / 175M samples vs gen8 59k steps / 970M samples).
Controls (all score-only lambda 0, init p16, seed 6, same trainer/export/SPRT as the orchestrator; fixed-node 25k SPRT [0,15] vs A8F + direct T100 vs T25):
  T100 : gen9 10k-node rows only (3,145,834 rows), 12 ep, lr 3e-4
  T25  : first 3,145,834 rows of gen8 (2.5k-node), same recipe -> ONLY the teacher budget differs (size-matched)
  X    : pool gen9+gen8+gen7+gen6+gen5 (prev 4 recipe of gen8), 20 ep, lr 2e-4 -> tests the 'undertraining' hypothesis with the new data included
Never touches champions; A8F stays champion. Honours PAUSE-free start: waits until OWNER_QUIET is gone (scheduler lifts it at 09:00).
usage: n6_gen9_control.py [--now]"""
import json,os,subprocess,sys,time,hashlib
from pathlib import Path
W=Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work');R=W/'gen2-run';A=R/'auto';T=W/'bt-nr/tools';C=R/'ctl9';C.mkdir(exist_ok=True)
py=str(W/'pytorch-v05-cu132/Scripts/python.exe');rc1=str(W/'n51-night-2026-12-12/n6pilot/rc-package1/package/blackthink.exe')
sprt=str(W/'blackthink-n4-rapid-iteration/tools/sprt.py');op=str(W/'blackthink-n4-rapid-iteration/tools/openings/balanced_8ply.txt')
champ=str(R/'champions/h512-a8f.bnn');N=3145834
def L(m):open(C/'ctl.log','a').write(time.strftime('%F %T ')+m+'\n');print(m,flush=True)
def sha(p):
    h=hashlib.sha256()
    with open(p,'rb') as f:
        for b in iter(lambda:f.read(1<<24),b''):h.update(b)
    return h.hexdigest()
def mk(name,trains,val,rows):
    d=C/f'pack-{name}'
    if (d/'manifest.json').exists():return d
    d.mkdir(exist_ok=True);files=[]
    for i,(src,n) in enumerate(trains):
        dst=d/f'p{i}-train.btd'
        if n is None:os.link(src,dst)
        else:
            with open(src,'rb') as f,open(dst,'wb') as o:o.write(f.read(n*32))
        files.append({'file':dst.name,'rows':rows[i],'sha256':sha(dst),'split':'train'})
    dv=d/'p0-validation.btd'
    if not dv.exists():os.link(val,dv)
    files.append({'file':dv.name,'rows':os.path.getsize(dv)//32,'sha256':sha(dv),'split':'validation'})
    (d/'manifest.json').write_text(json.dumps({'format':'BTDATA1','record_bytes':32,'files':files,'release_approved':False,'status':'quarantine-own-selfplay-control'},indent=1));return d
def run(cmd,log):
    with open(log,'a') as f:return subprocess.call(cmd,stdout=f,stderr=subprocess.STDOUT,cwd=str(W/'bt-nr'))
def cand(name,pack,ep,lr):
    run_dir=R/name;bnn=R/f'{name}.bnn'
    if not (run_dir/'best.pt').exists():
        cmd=[py,'-u',str(T/'nnue_train.py'),'--pack',str(pack),'--out',str(run_dir),'--hidden','512','--arch','2','--bucket-scheme','1','--qat','--epochs',str(ep),'--batch','16384','--lr',str(lr),'--lr-final-ratio','0.1','--wdl-lambda','0.0','--save-best','--seed','6','--device','cuda','--owner-approved-gpu','--stream-chunk-rows','262144','--init-checkpoint',str(R/'h512-p16/best.pt')]
        L(f'train {name}');run(cmd,C/f'train-{name}.log')
    if not bnn.exists():
        L(f'export {name}');run([py,'-u',str(T/'nnue_export.py'),'--run',str(run_dir),'--pack',str(pack),'--checkpoint','best.pt','--out',str(bnn),'--report',str(R/f'{name}-q3.json'),'--engine',rc1,'--fast-validation'],C/f'export-{name}.log')
    return bnn
def match(a,b,tag):
    st=C/tag
    if (st.with_suffix('.done')).exists():return
    cmd=[py,'-u',sprt,'--candidate',rc1,'--baseline',rc1,'--cand-opt',f'EvalFile={a}','--cand-opt','Hash=64','--base-opt',f'EvalFile={b}','--base-opt','Hash=64','--openings',op,'--concurrency','14','--max-pairs','1500','--min-pairs','100','--elo0','0','--elo1','15','--state',str(st)+'.jsonl','--pgn',str(st)+'.pgn','--nodes','25000']
    L(f'sprt {tag}');run(cmd,str(st)+'.log');st.with_suffix('.done').write_text('x')
if '--now' not in sys.argv:
    while (A/'OWNER_QUIET').exists() or time.strftime('%H%M')<'0900' and time.strftime('%F')<='2026-12-18':time.sleep(30)
v9=R/'pack-auto-9';v8=R/'pack-auto-8'
t100=mk('t100',[(R/'pack-auto-9-train/p0-train.btd',None)],R/'pack-auto-9-train/p0-validation.btd',[N])
t25=mk('t25',[(v8/'train.btd',N)],R/'pack-auto-9-train/p0-validation.btd',[N])
b100=cand('h512-ctl-t100',t100,12,0.0003);b25=cand('h512-ctl-t25',t25,12,0.0003)
match(b100,champ,'t100-vs-a8f');match(b25,champ,'t25-vs-a8f');match(b100,b25,'t100-vs-t25')
m8=json.loads((R/'pack-auto-8-train/manifest.json').read_text());tr8=[f for f in m8['files'] if f['split']=='train']
pool=[(R/'pack-auto-9-train/p0-train.btd',None)]+[(R/'pack-auto-8-train'/f['file'],None) for f in tr8]
x=mk('x',pool,R/'pack-auto-9-train/p0-validation.btd',[N]+[f['rows'] for f in tr8])
bx=cand('h512-ctl-x',x,20,0.0002);match(bx,champ,'x-vs-a8f')
L('control finished: read the three/four SPRT logs; no promotion from this script (A8F stays champion)')
