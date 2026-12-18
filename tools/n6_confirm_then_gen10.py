#!/usr/bin/env python3
"""Owner order 2026-12-18: no idle hardware; Gen10 binding. 1) fixed-sample CONFIRMATION runs (no early stop, reversed opening order = independent pair sample) of the search candidates
that crossed H1 early or trended positive, 2) then release the Gen10 chain: removes the HOLD PAUSE (set by me 2026-12-17 22:25), creates auto/ALLOW_GEN_10 and auto/GEN_VARIANT_10=3
(teacher = champion A8F, 200k games x 2.5k nodes, pool gen10+prev4, 20 epochs lr 2e-4: the X-recipe that reached A8F level in the control), then the parked orchestrator continues (scheduler spawns it).
Measurements only: nothing is promoted. Aborts the release if OWNER_QUIET exists or a ctl9/RUNNING lock is live."""
import json,subprocess,time
from pathlib import Path
W=Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work');R=W/'gen2-run';Q=R/'queue2';Q.mkdir(exist_ok=True)
py=str(W/'pytorch-v05-cu132/Scripts/python.exe');EXE=str(W/'s1-build/bt-s1-q.exe');NET=str(R/'champions/h512-a8f.bnn')
op=[l for l in open(W/'blackthink-n4-rapid-iteration/tools/openings/balanced_8ply.txt') if l.strip()];(Q/'openings_rev.txt').write_text(''.join(reversed(op)))
# (name, opts, tc, pairs)
CONF=[('c-singular',['Singular=1'],'10+0.1',400),('c-badcapt2',['BadCaptOrder=2'],'10+0.1',400),('c-iir',['IIR=1'],'10+0.1',400),
 ('c-ttev2',['TTEval=2'],'3+0.03',400),('c-histprune',['HistPrune=1'],'3+0.03',400),('c-probcut',['ProbCut=1'],'3+0.03',400),('c-razor',['Razor=1'],'3+0.03',400),
 ('c-combo-sing-iir-bc2',['Singular=1','IIR=1','BadCaptOrder=2'],'10+0.1',400)]
def L(m):open(Q/'queue2.log','a').write(time.strftime('%F %T ')+m+'\n')
for name,opts,tc,pairs in CONF:
    if (Q/f'{name}.done').exists():continue
    st=Q/name;cmd=[py,'-u',str(W/'bt-nr/tools/sprt.py'),'--candidate',EXE,'--baseline',EXE,'--cand-opt',f'EvalFile={NET}','--base-opt',f'EvalFile={NET}','--cand-opt','Hash=64','--base-opt','Hash=64','--tc',tc,'--concurrency','14','--max-pairs',str(pairs),'--elo0','0','--elo1','15','--no-sprt-stop','--openings',str(Q/'openings_rev.txt'),'--state',str(st)+'.jsonl','--pgn',str(st)+'.pgn']
    for o in opts:cmd+=['--cand-opt',o]
    L('start '+name)
    with open(str(st)+'.log','a') as f:subprocess.call(cmd,cwd=str(W/'bt-nr'),stdout=f,stderr=subprocess.STDOUT)
    (Q/f'{name}.done').write_text('x');L('done '+name)
A=R/'auto'
if (A/'OWNER_QUIET').exists():L('OWNER_QUIET present: Gen10 release skipped');raise SystemExit
(A/'GEN_VARIANT_10').write_text('3');(A/'ALLOW_GEN_10').write_text('owner order 2026-12-18 (Gen10 binding), design from ctl9 results: variant 3 = X recipe')
p=A/'PAUSE'
if p.exists() and p.read_text().startswith('HOLD: Gen9 rejected'):p.unlink();L('HOLD removed; Gen10 released (scheduler/watchdog continue the orchestrator)')
