#!/usr/bin/env python3
"""Verify actual net incremental-versus-fresh scalar accumulator bytes and SIMD output in real searches."""
import argparse,concurrent.futures,collections,json,random,threading,re
from n6_candidate_screen import read,UCI,sha,NET_SHA
p=argparse.ArgumentParser(description=__doc__);p.add_argument('--engine',required=True);p.add_argument('--net',required=True);p.add_argument('--manifest',required=True);p.add_argument('--suite',required=True);p.add_argument('--output',required=True);p.add_argument('--workers',type=int,default=8);a=p.parse_args();assert sha(a.net)==NET_SHA
rng=random.Random(20261215);cases=read(a.manifest);suite=read(a.suite);tasks=[]
for role in ('practical','control'):
 group=[x for x in cases if x['role']==role];tasks.extend((x,100000) for x in rng.sample(group,12))
by=collections.defaultdict(list)
for x in suite:by[x['category']].append(x)
for cat in sorted(by):tasks.extend((x,25000) for x in rng.sample(by[cat],2))
rng.shuffle(tasks);lock=threading.Lock()
with open(a.output,'x') as out,concurrent.futures.ThreadPoolExecutor(max_workers=a.workers) as pool:
 def work(batch):
  e=UCI(a.engine,{'Threads':1,'Hash':128,'Move Overhead':0,'OwnBook':'false','EvalFile':a.net,'RootTrace':0},net=True)
  try:
   for x,n in batch:
    e.send('setoption name DiagVerifyAcc value true');r=e.run(x,n);e.send('accmismatch');line=e.until('info string accmismatch ')[-1];m=re.fullmatch(r'info string accmismatch (\d+) checks (\d+) outputmismatch (\d+) simd (\d+)',line);assert m,line
    v=dict(id=x.get('id',x.get('idx')),fen=x['fen'],role=x.get('role',x.get('category')),budget=n,acc_mismatch=int(m[1]),checks=int(m[2]),output_mismatch=int(m[3]),simd=int(m[4]),**r)
    assert v['checks']>0 and v['simd']==1,v
    with lock:out.write(json.dumps(v)+'\n');out.flush();print(v['id'],v['checks'],v['acc_mismatch'],v['output_mismatch'],flush=True)
  finally:e.close()
 list(pool.map(work,[tasks[i::a.workers] for i in range(a.workers)]))
