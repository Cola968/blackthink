#!/usr/bin/env python3
"""Summary of the sampling experiment: validation by side to move and pooled matches. usage: summarise.py WORKDIR"""
import json, math, sys, statistics as st
R = sys.argv[1]  # experiment work directory (run.sh)
e=json.load(open(R+'/eval.json'))
print('arm  side   MSE(x1000) seeds          MAE cp  bias cp')
for arm in 'ABCDE':
    for side in ('white','black','all'):
        v=[e[f'{arm}-s{s}'][side] for s in (1,2,3)]
        print(f"{arm}  {side:5s}  {st.mean(x['mse'] for x in v)*1000:.3f}  [{' '.join(f'{x['mse']*1000:.3f}' for x in v)}]  {st.mean(x['mae_cp'] for x in v):6.1f}  {st.mean(x['bias_cp'] for x in v):+6.1f}  rows {v[0]['rows']}")
def elo(p): return -400*math.log10(1/p-1)
for pair in ('A-vs-B','C-vs-B','D-vs-E','D-vs-F'):
    pent=[0]*5; per=[]
    for s in (1,2,3):
        rows=[json.loads(l) for l in open(f'{R}/match/{pair}-s{s}.jsonl')]
        pp=[0]*5
        for r in rows: pp[r['penta']]+=1
        n=sum(pp); m=sum(i*c for i,c in enumerate(pp))/(4*n); per.append(round(elo(m),1)); pent=[a+b for a,b in zip(pent,pp)]
    n=sum(pent); m=sum(i/4*c for i,c in enumerate(pent))/n; var=sum(c*(i/4-m)**2 for i,c in enumerate(pent))/n; se=math.sqrt(var/n)
    print(f'{pair}: pairs {n} games {2*n} penta {pent} Elo {elo(m):+.1f} [{elo(m-1.96*se):+.1f}, {elo(m+1.96*se):+.1f}] per seed {per}')
