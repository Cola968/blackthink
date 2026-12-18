#!/usr/bin/env python3
"""Controlled one-factor screens of search margins on the A8F net (hypothesis: A8F's cp scale is ~1.3-1.6x stretched vs the scale RC1's margins were tuned on, so margins may be too tight).
FIXED-NODE (25k) paired SPRT [0,15], candidate = one UCI value changed, baseline = same exe defaults, A8F net on both sides: not clock dependent, so it can share the machine with the Gen10 chain
(concurrency 4, results only slow it down). Starts after 'direct phase finished' in gen2-run/calib/calib.log. Groups are run in the listed order; a group whose first two values are both H0 is skipped
(direction wrong). NOTHING is adopted: positive screens go to a 3+0.03 and 10+0.1 confirmation (queue2-style, reversed openings) and only combined values to SPSA validation.
usage: n6_param_screen.py [--now]"""
import re,subprocess,sys,time,json
from pathlib import Path
W=Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work');R=W/'gen2-run';P=R/'params';P.mkdir(exist_ok=True)
py=str(W/'pytorch-v05-cu132/Scripts/python.exe');EXE=str(W/'s1-build/bt-s1-q.exe');NET=str(R/'champions/h512-a8f.bnn')
GROUPS=[('RFP',['RFPMargin=100','RFPMargin=125','RFPMargin=65']),('FUT',['FutMargin=140','FutMargin=175','FutMargin=85']),
 ('NMP',['NMPDiv=5','NMPDiv=8','NMPBase=4']),('LMR',['LMRBase=95','LMRDiv=270','LMRBase=60','LMRDiv=190']),('SEE',['SEEQ=80','SEEC=125','SEEQ=45'])]
def L(m):open(P/'screen.log','a').write(time.strftime('%F %T ')+m+'\n')
def go(tag,opt):
    u=subprocess.run([EXE],input='uci\nquit\n',capture_output=True,text=True).stdout
    if ('name '+opt.split('=')[0]+' ') not in u:
        L(f'SKIP {tag}: exe lacks option');return {'tag':tag,'opt':opt,'verdict':'SKIP','elo':None}
    st=P/tag;cmd=[py,'-u',str(W/'bt-nr/tools/sprt.py'),'--candidate',EXE,'--baseline',EXE,'--cand-opt',f'EvalFile={NET}','--base-opt',f'EvalFile={NET}','--cand-opt','Hash=64','--base-opt','Hash=64','--cand-opt',opt,'--nodes','25000','--concurrency','4','--max-pairs','300','--elo0','0','--elo1','15','--state',str(st)+'.jsonl','--pgn',str(st)+'.pgn']
    with open(str(st)+'.log','a') as f:subprocess.call(cmd,cwd=str(W/'bt-nr'),stdout=f,stderr=subprocess.STDOUT,timeout=5400)
    t=open(str(st)+'.log').read();v=re.search(r'verdict: (H0|H1|INCONCLUSIVE|TECHNICAL)',t);e=re.search(r'Elo ([+-][\d.]+) \[([+-][\d.]+), ([+-][\d.]+)\]',t[::-1][::-1][t.rfind('final') if 'final' in t else t.rfind('decision-point'):])
    r={'tag':tag,'opt':opt,'verdict':v.group(1) if v else '?','elo':e.groups() if e else None};open(P/'results.jsonl','a').write(json.dumps(r)+'\n');L(str(r));return r
def main():
    if '--now' not in sys.argv:
        while 'direct phase finished' not in ((R/'calib/calib.log').read_text() if (R/'calib/calib.log').exists() else ''):time.sleep(60)
    for g,vals in GROUPS:
        bad=0
        for i,o in enumerate(vals):
            tag=f'{g}-{o.replace("=","")}'
            if (P/(tag+'.log')).exists() and 'verdict:' in (P/(tag+'.log')).read_text():continue
            if (R/'auto/OWNER_QUIET').exists():L('OWNER_QUIET: stop');return
            r=go(tag,o)
            if i<2 and r['verdict']=='H0':bad+=1
            if i==1 and bad==2:L(f'{g}: both first values H0 -> remaining values of the group only the opposite direction');
    L('screens finished (no adoption)')
main()
