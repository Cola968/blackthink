#!/usr/bin/env python3
"""MODE (argv[1]): direct = A8F-default and candidate vs N5.1 (starts after the confirmations, then RELEASES the lock so Gen10 starts); external = deferred: waits until the machine is idle (CPU<20% for 10 min),
holds ctl9/RUNNING, runs the 6-opponent calibration, releases. Order of the owner 2026-12-18: direct vs N5.1 now, external after/around Gen10.
Owner order 2026-12-18: after the confirmation runs, external re-calibration of the strongest COMBINED candidate (A8F net + search options) vs Stash 37/33/30, Sonnet, Opus, Fable (10+0.1, 1 thread, 64 MB,
50 pairs per opponent as in the champion calibrations) plus a direct 10+0.1 match (100 pairs) of the A8F default and of the candidate vs the N5.1 production exe (blackthink-publish/_references N5.1-C_R2).
Holds ctl9/RUNNING (own pid) while running, so the parked orchestrator (Gen10 release by n6_confirm_then_gen10.py) cannot start heavy stages concurrently. Measurements only; never promotes.
Candidate rule (fixed-sample 10+0.1 confirmations): the combination if its point Elo > 0 and >= every positive single; else the best positive single; else only the default (control) is run.
Opponent Elo values are NOT absolute: only differences vs the same opponents are comparable; internal SPRT Elo is never added to external Elo."""
import json,re,subprocess,sys,time,os
from pathlib import Path
sys.path.insert(0,r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work\bt-nr\tools')
from n6_ctl_guard import acquire_ctl,release_ctl
W=Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work');R=W/'gen2-run';Q=R/'queue2';C=R/'calib';C.mkdir(exist_ok=True)
py=str(W/'pytorch-v05-cu132/Scripts/python.exe');EXE=str(W/'s1-build/bt-s1-q.exe');NET=str(R/'champions/h512-a8f.bnn')
N51=W/'blackthink-publish/_references/N5.1-C_R2-449H1-2026-12-13/blackthink-n51.exe';N51NET=W/'blackthink-publish/_references/N5.1-C_R2-449H1-2026-12-13/C_R2-calibrated.bnn'
OPEN=str(W/'blackthink-n4-rapid-iteration/tools/openings/balanced_8ply.txt')
def L(m):open(C/'calib.log','a').write(time.strftime('%F %T ')+m+'\n')
def elo(n):
    try:
        t=(Q/f'{n}.log').read_text().splitlines();l=[x for x in t if x.startswith('final')][-1];return float(re.search(r'Elo ([+-][\d.]+)',l).group(1))
    except Exception:return None
MODE=sys.argv[1] if len(sys.argv)>1 else 'direct'
def cpu():
    o=subprocess.run(['powershell','-NoProfile','-Command','(Get-CimInstance Win32_Processor | Measure-Object -Property LoadPercentage -Average).Average'],capture_output=True,text=True).stdout.strip()
    try:return float(o)
    except Exception:return 100.0
if MODE=='direct':acquire_ctl(R);L('direct: lock acquired at start (parked orchestrator must not start Gen10 before the N5.1 match)')
try:
    while not (Q/'c-combo-sing-iir-bc2.done').exists():time.sleep(60)
    if MODE=='external':
        calm=0
        while calm<10:
            calm=calm+1 if cpu()<20 else 0;time.sleep(60)
        acquire_ctl(R);L('external: machine idle, lock acquired')
    S={'singular':(['Singular=1'],elo('c-singular')),'badcapt2':(['BadCaptOrder=2'],elo('c-badcapt2')),'iir':(['IIR=1'],elo('c-iir'))}
    combo=elo('c-combo-sing-iir-bc2');pos={k:v for k,v in S.items() if v[1] is not None and v[1]>0}
    if combo is not None and combo>0 and all(combo>=v[1] for v in pos.values()):cand=('combo',['Singular=1','IIR=1','BadCaptOrder=2'])
    elif pos:k=max(pos,key=lambda z:pos[z][1]);cand=(k,pos[k][0])
    else:cand=None
    L(f'confirmation Elo: {S} combo={combo}; candidate={cand}')
    def run(tag,opts,opp,oppopts,tc,pairs):
        st=C/tag
        if (C/f'{tag}.done').exists():return
        cmd=[py,'-u',str(W/'bt-nr/tools/sprt.py'),'--candidate',EXE,'--baseline',str(opp),'--cand-opt',f'EvalFile={NET}','--cand-opt','Hash=64','--cand-opt','Threads=1','--base-opt','Hash=64','--base-opt','Threads=1','--openings',OPEN,'--tc',tc,'--concurrency','14','--max-pairs',str(pairs),'--min-pairs',str(pairs),'--no-sprt-stop','--elo0','0','--elo1','15','--state',str(st)+'.jsonl','--pgn',str(st)+'.pgn']
        for o in opts:cmd+=['--cand-opt',o]
        for o in oppopts:cmd+=['--base-opt',o]
        L('start '+tag)
        with open(str(st)+'.log','a') as f:subprocess.call(cmd,cwd=str(W/'bt-nr'),stdout=f,stderr=subprocess.STDOUT)
        (C/f'{tag}.done').write_text('x');L('done '+tag)
    n51o=[f'EvalFile={N51NET}']
    if MODE=='direct':
        run('direct-default-vs-n51',[],N51,n51o,'10+0.1',100)
        if cand:run('direct-cand-vs-n51',cand[1],N51,n51o,'10+0.1',100)
    if MODE=='direct':L('direct phase finished');raise SystemExit
    for oname,opp in [(f'stash-{v}',W/f'ext-engines/stash-{v}.exe') for v in (37,33,30)]+[(n,W/f'ext-engines/llm/{n}.exe') for n in ('sonnet-5.5','opus-5.5','fable-5.2')]:
        if cand and opp.exists():run(f'ext-cand-{oname}',cand[1],opp,[],'10+0.1',50)
    L('calibration finished')
finally:release_ctl(R);L('lock released')
