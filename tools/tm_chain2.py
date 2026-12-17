import subprocess,sys,time
from pathlib import Path
W=Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work');R=W/'gen2-run'/'tm';R.mkdir(exist_ok=True)
py=str(W/'pytorch-v05-cu132/Scripts/python.exe');exe=str(W/'s1-build/bt-s1.exe');net=str(W/'gen2-run/champions/h512-a8f.bnn')
if not Path(net).exists():net=str(W/'gen2-run/h512-a8f.bnn')
STOP=time.mktime(time.strptime('2026-12-17 21:35','%Y-%m-%d %H:%M'))
jobs=[('corr',['CorrHist=1']),('cont',['ContHist=1']),('lmrctx',['LmrHist=1','LmrAdapt=1']),('badcapt1',['BadCaptOrder=1']),('iir',['IIR=1']),('capthist',['CaptHist=1'])]
import os
while not (R/'tm100m26-3p03.log').exists() or 'verdict' not in (R/'tm100m26-3p03.log').read_text():
    time.sleep(20)
for n,opts in jobs:
    tc='3+0.03'
    if time.time()>STOP:break
    st=R/n;cmd=[py,'-u',str(W/'bt-nr/tools/sprt.py'),'--candidate',exe,'--baseline',exe,'--cand-opt',f'EvalFile={net}','--base-opt',f'EvalFile={net}','--cand-opt','Hash=64','--base-opt','Hash=64','--tc',tc,'--concurrency','14','--max-pairs','300','--elo0','0','--elo1','15','--state',str(st)+'.jsonl','--pgn',str(st)+'.pgn']
    for o in opts:cmd+=['--cand-opt',o]
    with open(str(st)+'.log','a') as f:subprocess.call(cmd,cwd=str(W/'bt-nr'),stdout=f,stderr=subprocess.STDOUT)
