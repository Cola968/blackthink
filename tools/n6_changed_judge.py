#!/usr/bin/env python3
"""Evaluate changed candidate moves on identical full history, supplemental SF11."""
import argparse,concurrent.futures,collections,json,threading,sys
from pathlib import Path
from n6_candidate_screen import read,sha,UCI
p=argparse.ArgumentParser(description=__doc__)
p.add_argument('--judge',required=True);p.add_argument('--manifest',required=True)
p.add_argument('--baseline',nargs='+',required=True);p.add_argument('--candidate',nargs='+',required=True)
p.add_argument('--arm',default='badcap2_fork');p.add_argument('--base-arm',default='badcap2')
p.add_argument('--budget',type=int,default=1000000);p.add_argument('--output',required=True);p.add_argument('--workers',type=int,default=6)
a=p.parse_args()
assert sha(a.judge)=='c3736d3eea3a860631db2b419b3ed97f3f9abae38b2318525e378548315abe1f'
cases={x['id']:x for x in read(a.manifest)}
base={(x['id'],x['budget']):x for f in a.baseline for x in read(f) if x['arm']==a.base_arm}
cand={(x['id'],x['budget']):x for f in a.candidate for x in read(f) if x['arm']==a.arm}
tests=collections.defaultdict(list)
for k,x in cand.items():
 y=base[k]
 if x['move']!=y['move']:tests[x['id']].append({'budget':x['budget'],'base':y['move'],'candidate':x['move']})
print('cases',len(tests),'changed decisions',sum(map(len,tests.values())),flush=True)
lock=threading.Lock()
with open(a.output,'x') as out,concurrent.futures.ThreadPoolExecutor(max_workers=a.workers) as pool:
 def work(batch):
  e=UCI(a.judge,{'Threads':1,'Hash':32})
  try:
   for i in batch:
    c=cases[i];pairs=tests[i]
    ref=e.run(c,a.budget);moves={x[y] for x in pairs for y in ('base','candidate')}
    scored={m:e.run(c,a.budget,m) for m in moves}
    assert all(x['move']==m for m,x in scored.items())
    row=dict(id=i,role=c['role'],fen=c['fen'],budget=a.budget,ref=ref,forced=scored,comparisons=pairs)
    with lock:out.write(json.dumps(row)+'\n');out.flush();print(i,len(pairs),ref['score'],flush=True)
  finally:e.close()
 batches=[list(tests)[i::a.workers] for i in range(a.workers)]
 list(pool.map(work,batches))
