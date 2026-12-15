#!/usr/bin/env python3
"""Experimental dual-net disagreement allocation. Fixed node budgets, independent searches. Not a UCI live wrapper or an Elo claim."""
import argparse, concurrent.futures, json, pathlib, threading
from n6_candidate_screen import read,UCI,sha
H256='43ee459a3707ca1514bb5b161385e5ee569449c6a7e4eb3fb2f74651d8d923d5'
H512='38f96fade3a34fc59a6ddb3173727b22fd9e2035401c39cd9730e1f184f767f9'
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--engine',type=pathlib.Path,required=True);p.add_argument('--h256',type=pathlib.Path,required=True);p.add_argument('--h512',type=pathlib.Path,required=True);p.add_argument('--manifest',type=pathlib.Path,required=True);p.add_argument('--output-dir',type=pathlib.Path,required=True);p.add_argument('--workers',type=int,default=6);p.add_argument('--probe',type=int,default=25000);p.add_argument('--base',type=int,default=25000);p.add_argument('--boost',type=int,default=500000);p.add_argument('--safe-final',type=int,default=0,help='Fresh H512 search on agreement cases; 0 reuses base');p.add_argument('--target-node-budget',type=int,help='If supplied, solve requested risky re-search budget to match this nominal mean');a=p.parse_args()
 assert sha(a.h256)==H256 and sha(a.h512)==H512
 rows=read(a.manifest);ident=lambda c:c.get('idx',c.get('id'));assert rows and len(set(map(ident,rows)))==len(rows)
 a.output_dir.mkdir(parents=True,exist_ok=False)
 def batch(spec,name):
  lock=threading.Lock();count=0
  with (a.output_dir/name).open('x') as out,concurrent.futures.ThreadPoolExecutor(max_workers=a.workers) as pool:
   def run(t):
    nonlocal count
    arm,net,budget,group=t;e=UCI(a.engine,{'Threads':1,'Hash':128,'Move Overhead':0,'OwnBook':'false','EvalFile':str(net.resolve()),'RootTrace':0,'BadCaptOrder':0},net=True)
    try:
     for c in group:
      x=e.run(c,budget);x.update(id=ident(c),arm=arm,budget=budget)
      with lock:
       out.write(json.dumps(x)+'\n');out.flush();count+=1
       if count%100==0:print(name,count,flush=True)
    finally:e.close()
   tasks=[(arm,net,n,g[i::max(1,a.workers//len(spec))]) for arm,net,n,g in spec for i in range(max(1,a.workers//len(spec)))];list(pool.map(run,tasks))
  print('COMPLETE',name,count,flush=True)
 batch([('probe',a.h256,a.probe,rows),('base',a.h512,a.base,rows)],'stage1.jsonl')
 stage=read(a.output_dir/'stage1.jsonl');base={x['id']:x for x in stage if x['arm']=='base'};probe={x['id']:x for x in stage if x['arm']=='probe'};assert len(base)==len(probe)==len(rows)
 selected=[c for c in rows if base[ident(c)]['move']!=probe[ident(c)]['move']];safe=[c for c in rows if base[ident(c)]['move']==probe[ident(c)]['move']]
 high=a.boost
 if a.target_node_budget is not None:
  if not selected:raise ValueError('Cannot solve risky budget without disagreements')
  high=round(((a.target_node_budget-a.probe-a.base)*len(rows)-a.safe_final*len(safe))/len(selected))
  if high<=0:raise ValueError('Target budget cannot afford selected policy')
 matched=round(a.probe+a.base+(high*len(selected)+a.safe_final*len(safe))/len(rows)); print('Selected',len(selected),'of',len(rows),'risk',high,'safe',a.safe_final,'matched nominal node budget',matched,flush=True)
 specs=[('boost',a.h512,high,selected),('uniform',a.h512,matched,rows)]
 if a.safe_final:specs.append(('safe',a.h512,a.safe_final,safe))
 batch(specs,'stage2.jsonl')
 stage2=read(a.output_dir/'stage2.jsonl');boost={x['id']:x for x in stage2 if x['arm']=='boost'};safe_final={x['id']:x for x in stage2 if x['arm']=='safe'};assert len(boost)==len(selected) and (not a.safe_final or len(safe_final)==len(safe))
 with (a.output_dir/'adaptive.jsonl').open('x') as out:
  for c in rows:
   i=ident(c);x=dict(boost.get(i,safe_final.get(i,base[i])));x.update(arm='adaptive',budget=matched);out.write(json.dumps(x)+'\n')
 (a.output_dir/'manifest.json').write_text(json.dumps(dict(engine_sha256=sha(a.engine),manifest_sha256=sha(a.manifest),h256_sha256=H256,h512_sha256=H512,base=a.base,probe=a.probe,boost=high,safe_final=a.safe_final,selected=len(selected),total=len(rows),nominal_matching_nodes=matched,scope='fresh searches; fixed nominal requested nodes, not equal elapsed time'),indent=2)+'\n')
if __name__=='__main__':main()
