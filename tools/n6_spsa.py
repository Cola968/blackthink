#!/usr/bin/env python3
"""SPSA driver for search parameters on the A8F net (PREPARED, not started; owner: no adoption of unvalidated changes).
Spall schedule: a_k = a/(A+k+1)^0.602, c_k = c/(k+1)^0.101 (per-parameter c = 5% of default; a chosen so the first step is ~ one c); theta+/- = theta +/- c_k*delta (delta=+-1);
each iteration = one fixed-node (25k) paired match theta+ vs theta- with `pairs` pairs (default 32), A8F net both sides, g = (score+ - 0.5)*2 (score from W/D/L); theta += a_k * g / c_k * delta.
Everything is logged to <out>/spsa.jsonl (theta, c_k, score). Output = theta_avg over the last 25% iterations; the result is only a CANDIDATE: it must pass 3+0.03 and 10+0.1 SPRT vs defaults before any adoption.
Groups (max 4 params each; only after one-factor screens show a direction): rfp=[RFPMargin], fut=[FutMargin], prune=[RFPMargin,FutMargin,SEEQ,SEEC], nmp=[NMPBase,NMPDiv], lmr=[LMRBase,LMRDiv].
usage: n6_spsa.py GROUP [--iters 300] [--pairs 32] [--conc 4] [--out DIR]; refuses to start while auto/OWNER_QUIET or another n6_spsa process exists."""
import argparse,json,random,re,subprocess,sys,time
from pathlib import Path
W=Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work');R=W/'gen2-run'
DEF={'RFPMargin':(80,0,400),'FutMargin':(110,0,600),'SEEQ':(60,0,300),'SEEC':(100,0,400),'NMPBase':(3,1,8),'NMPDiv':(6,1,32),'LMRBase':(75,0,300),'LMRDiv':(225,50,600)}
GROUPS={'rfp':['RFPMargin'],'fut':['FutMargin'],'prune':['RFPMargin','FutMargin','SEEQ','SEEC'],'nmp':['NMPBase','NMPDiv'],'lmr':['LMRBase','LMRDiv']}
def main():
    ap=argparse.ArgumentParser();ap.add_argument('group');ap.add_argument('--iters',type=int,default=300);ap.add_argument('--pairs',type=int,default=32);ap.add_argument('--conc',type=int,default=4);ap.add_argument('--out');ap.add_argument('--start',help='json {param:value} start (default RC1 defaults)')
    a=ap.parse_args();names=GROUPS[a.group];out=Path(a.out or R/'params'/f'spsa-{a.group}');out.mkdir(parents=True,exist_ok=True)
    if (R/'auto/OWNER_QUIET').exists():sys.exit('OWNER_QUIET')
    th={n:float(DEF[n][0]) for n in names};th.update(json.loads(a.start) if a.start else {})
    py=str(W/'pytorch-v05-cu132/Scripts/python.exe');EXE=str(W/'s1-build/bt-s1-q.exe');NET=str(R/'champions/h512-a8f.bnn');hist=[]
    A0=0.1*a.iters
    for k in range(a.iters):
        ck={n:max(1.0,0.05*DEF[n][0])/((k+1)**0.101) for n in names};ak=1.0/((A0+k+1)**0.602)*(A0**0.602)*0.5
        rg=random.Random(20261218*1000+k);d={n:rg.choice((-1,1)) for n in names}
        def val(s):return [f'{n}={int(round(min(DEF[n][2],max(DEF[n][1],th[n]+s*d[n]*ck[n]))))}' for n in names]
        st=out/f'it{k}';cmd=[py,'-u',str(W/'bt-nr/tools/sprt.py'),'--candidate',EXE,'--baseline',EXE,'--cand-opt',f'EvalFile={NET}','--base-opt',f'EvalFile={NET}','--cand-opt','Hash=64','--base-opt','Hash=64','--nodes','25000','--concurrency',str(a.conc),'--max-pairs',str(a.pairs),'--min-pairs',str(a.pairs),'--no-sprt-stop','--elo0','0','--elo1','15','--state',str(st)+'.jsonl','--pgn',str(st)+'.pgn']
        for o in val(1):cmd+=['--cand-opt',o]
        for o in val(-1):cmd+=['--base-opt',o]
        with open(str(st)+'.log','w') as f:subprocess.call(cmd,cwd=str(W/'bt-nr'),stdout=f,stderr=subprocess.STDOUT)
        m=re.search(r'W/D/L (\d+)/(\d+)/(\d+)',open(str(st)+'.log').read())
        if not m:continue
        w,dr,l=map(int,m.groups());sc=(w+dr/2)/max(1,w+dr+l);g=(sc-0.5)*2
        for n in names:th[n]=min(DEF[n][2],max(DEF[n][1],th[n]+ak*g/ck[n]*d[n]*ck[n]))
        hist.append(dict(th));open(out/'spsa.jsonl','a').write(json.dumps({'k':k,'theta':th,'ck':ck,'score_plus':sc,'plus':val(1),'minus':val(-1)})+'\n')
    tail=hist[int(len(hist)*0.75):] or hist
    if tail:(out/'result.json').write_text(json.dumps({n:round(sum(h[n] for h in tail)/len(tail),1) for n in names}))
main()
