#!/usr/bin/env python3
"""Frozen H256/H512 paired depth curve. Same executable, full history, two forced legal moves, 50k ceiling, depth <=6. No foreign labels or training."""
import argparse,concurrent.futures,collections,json,re,threading,random
from n6_candidate_screen import read,UCI,sha,NET_SHA
p=argparse.ArgumentParser(description=__doc__);p.add_argument('--engine',required=True);p.add_argument('--net',required=True);p.add_argument('--expected-net-sha',required=True);p.add_argument('--manifest',required=True);p.add_argument('--output',required=True);p.add_argument('--workers',type=int,default=8);a=p.parse_args();assert sha(a.net)==a.expected_net_sha;assert a.expected_net_sha in (NET_SHA,'43ee459a3707ca1514bb5b161385e5ee569449c6a7e4eb3fb2f74651d8d923d5')
cases=read(a.manifest);lock=threading.Lock()
with open(a.output,'x') as out,concurrent.futures.ThreadPoolExecutor(max_workers=a.workers) as pool:
 def work(batch):
  e=UCI(a.engine,{'Threads':1,'Hash':128,'Move Overhead':0,'OwnBook':'false','EvalFile':a.net,'RootTrace':0},net=True)
  try:
   for c in batch:
    r=dict(id=c['id'],role=c['role'],fen=c['fen'],ref=c['ref'],played=c['played'],quiet=c['quiet'],scores={})
    if c['ref']==c['played']:continue
    for m in (c['ref'],c['played']):
     e.send('ucinewgame');e.send('isready');e.until('readyok');e.send(c['position']);e.send('go depth 6 nodes 50000 searchmoves '+m);lines=e.until('bestmove ');assert lines[-1].split()[1]==m
     depth={}
     for line in lines:
      t=re.search(r'info depth (\d+).*?score (cp|mate) (-?\d+) nodes (\d+)',line)
      if t:depth[int(t[1])]=dict(score=int(t[3]) if t[2]=='cp' else (10000 if int(t[3])>0 else -10000),nodes=int(t[4]))
     assert 1 in depth,lines;r['scores'][m]=depth
    with lock:out.write(json.dumps(r)+'\n');out.flush()
  finally:e.close()
 list(pool.map(work,[cases[i::a.workers] for i in range(a.workers)]))
