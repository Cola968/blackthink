#!/usr/bin/env python3
"""Gen9 control experiment (owner order 2026-12-17 22:2x): why were a9/a9w/a9f rejected?  Findings: not a pipeline fault but a CONFOUNDED design
(gen9 pool = 3.15M new 10k-node rows + 11.46M old 2.5k-node rows, 12 epochs x 891 steps = 10.7k steps / 175M samples vs gen8 59k steps / 970M samples).
Controls (all score-only lambda 0, init p16, seed 6, same trainer/export/SPRT as the orchestrator; fixed-node 25k SPRT [0,15] vs A8F + direct T100 vs T25):
  RL100/RL25: IDENTICAL FENs (every 2nd gen9 train row, <=1.2M), IDENTICAL A8F teacher, fresh labels at 10000 vs 2500 nodes, 12 ep, lr 3e-4
  Y    : unchanged gen9 training data, 40 epochs lr 2e-4 (35.6k steps) -> undertraining hypothesis without new data
  X    : pool gen9+gen8+gen7+gen6+gen5 (prev 4 recipe of gen8), 20 ep, lr 2e-4 -> tests the 'undertraining' hypothesis with the new data included
Never touches champions; A8F stays champion. Honours PAUSE-free start: waits until OWNER_QUIET is gone (scheduler lifts it at 09:00).
usage: n6_gen9_control.py [--now]"""
import json,os,subprocess,sys,time,hashlib
from pathlib import Path
W=Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work');R=W/'gen2-run';A=R/'auto';T=W/'bt-nr/tools';C=R/'ctl9';C.mkdir(exist_ok=True)
sys.path.insert(0,str(T));from n6_ctl_guard import acquire_ctl,release_ctl;import atexit;acquire_ctl(R);atexit.register(release_ctl,R)  # ctl9/RUNNING: orchestrator gate() blocks heavy stages while this pid lives (removed at exit; stale pid ignored)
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
def cand(name,pack,ep,lr,init=None):
    run_dir=R/name;bnn=R/f'{name}.bnn'
    if not (run_dir/'best.pt').exists():
        cmd=[py,'-u',str(T/'nnue_train.py'),'--pack',str(pack),'--out',str(run_dir),'--hidden','512','--arch','2','--bucket-scheme','1','--qat','--epochs',str(ep),'--batch','16384','--lr',str(lr),'--lr-final-ratio','0.1','--wdl-lambda','0.0','--save-best','--seed','6','--device','cuda','--owner-approved-gpu','--stream-chunk-rows','262144','--init-checkpoint',str(init or R/'h512-p16/best.pt')]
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
# --- clean budget control (reviewer point: old T25 came from gen8 = other teacher a6f AND other positions): same FENs, same A8F teacher, only nodes differ
rl=C/'relabel'
if not (rl/'summary.json').exists():
    L('relabel 2500 vs 10000 (identical FENs, A8F)')
    if rl.exists():os.rename(rl,str(rl)+f'.old-{int(time.time())}')
    run([py,'-u',str(T/'n6_budget_relabel.py'),str(R/'pack-auto-9-train/p0-train.btd'),str(rl),'--stride','2','--max','1200000','--budgets','2500','10000','--workers','14'],C/'relabel.log')
def mkdir_pack(j,name):
    d=C/f'pack-{name}'
    if not (d/'manifest.json').exists():
        d.mkdir(exist_ok=True)
        for f in (f'b{j}-train.btd',f'b{j}-validation.btd'):
            if not (d/f).exists():os.link(rl/f,d/f)
        (d/'manifest.json').write_text((rl/f'manifest-b{j}.json').read_text())
    return d
r25=mkdir_pack(0,'rl25');r100=mkdir_pack(1,'rl100')
b100=cand('h512-ctl-rl100',r100,12,0.0003);b25=cand('h512-ctl-rl25',r25,12,0.0003)
match(b100,champ,'rl100-vs-a8f');match(b25,champ,'rl25-vs-a8f');match(b100,b25,'rl100-vs-rl25')
# --- Y: unchanged gen9 training data (pack-auto-9-train = gen9 + gen8 pool), much longer training (40 ep x 891 steps = 35.6k steps), lr 2e-4, score-only
bw=cand('h512-ctl-w2',R/'pack-auto-9-train',6,0.00005,init=R/'champions/h512-a8f-best.pt');match(bw,champ,'w2-vs-a8f')  # warm start: lr 5e-5, score-only like the champion (review: earlier w runs used lr 3e-4 + lambda .25)
by=cand('h512-ctl-y',R/'pack-auto-9-train',40,0.0002);match(by,champ,'y-vs-a8f')
m8=json.loads((R/'pack-auto-8-train/manifest.json').read_text());tr8=[f for f in m8['files'] if f['split']=='train']
pool=[(R/'pack-auto-9-train/p0-train.btd',None)]+[(R/'pack-auto-8-train'/f['file'],None) for f in tr8]
x=mk('x',pool,R/'pack-auto-9-train/p0-validation.btd',[N]+[f['rows'] for f in tr8])
bx=cand('h512-ctl-x',x,20,0.0002);match(bx,champ,'x-vs-a8f')
L('control finished: read the three/four SPRT logs; no promotion from this script (A8F stays champion)')
