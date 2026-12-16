#!/usr/bin/env python3
"""Per-net gross-blunder counts, rescued/new vs baseline A (H512-25M), exact McNemar. usage: n6_stage0_summary.py gate.json..."""
import json,sys
from math import comb
def p2(b,c):
    n=b+c
    if n==0:return 1.0
    k=min(b,c);return min(1.0,2*sum(comb(n,i) for i in range(k+1))/2**n)
for f in sys.argv[1:]:
    R=json.load(open(f))['results']
    for bud,d in R.items():
        rows=d['rows'];names=[k for k in rows[0] if k not in('fen','category','judge_best_cp')]
        names=sorted({n for r in rows for n in r if n not in('fen','category','judge_best_cp')})
        print(f,bud,len(rows))
        for n in names:
            g=lambda r,m:r.get(m,{}).get('gross')
            tot=sum(1 for r in rows if g(r,n));base=sum(1 for r in rows if g(r,'A'))
            resc=sum(1 for r in rows if g(r,'A') and not g(r,n));new=sum(1 for r in rows if g(r,n) and not g(r,'A'))
            print(f"  {n:4s} gross {tot:3d}  (A {base})  rescued {resc:2d} new {new:2d}  McNemar p={p2(resc,new):.2f}")
