#!/usr/bin/env python3
"""Oracle-only intervention: place the known quiet reference first/second, never force it. Not a game-playing candidate."""
import argparse,concurrent.futures,collections,json,threading
from n6_candidate_screen import read,UCI,sha,NET_SHA
p=argparse.ArgumentParser(description=__doc__);p.add_argument('--engine',required=True);p.add_argument('--net',required=True);p.add_argument('--manifest',required=True);p.add_argument('--output',required=True);p.add_argument('--budget',type=int,default=100000);p.add_argument('--workers',type=int,default=8);a=p.parse_args();assert sha(a.net)==NET_SHA
cases=[x for x in read(a.manifest) if x['quiet']];tasks=[(mode,c) for mode in (0,1,2) for c in cases];lock=threading.Lock()
def sq(s):return ord(s[0])-97+8*(int(s[1])-1)
with open(a.output,'x') as out,concurrent.futures.ThreadPoolExecutor(max_workers=a.workers) as pool:
 def work(batch):
  e=UCI(a.engine,{'Threads':1,'Hash':128,'Move Overhead':0,'OwnBook':'false','EvalFile':a.net,'RootTrace':0},net=True)
  try:
   for mode,c in batch:
    m=c['ref'];assert len(m)==4
    e.send(f'setoption name DiagOracleMove value {1+64*sq(m[:2])+sq(m[2:])}');e.send(f'setoption name DiagOraclePriority value {mode}');r=e.run(c,a.budget);assert r['move'];r.update(id=c['id'],budget=a.budget,mode=mode,role=c['role'],ref=m,played=c['played'])
    with lock:out.write(json.dumps(r)+'\n');out.flush()
  finally:e.close()
 list(pool.map(work,[tasks[i::a.workers] for i in range(a.workers)]))
