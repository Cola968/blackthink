#!/usr/bin/env python3
"""Score changed moves with exact supplemental SF11 configuration; do not treat it as SF19."""
import argparse, concurrent.futures, json, statistics, threading, collections
from pathlib import Path
from n6_candidate_screen import read,sha,UCI
SF_SHA='c3736d3eea3a860631db2b419b3ed97f3f9abae38b2318525e378548315abe1f'
def main():
 p=argparse.ArgumentParser(description=__doc__)
 p.add_argument('--judge',required=True);p.add_argument('--cache',required=True);p.add_argument('--screens',nargs='+',required=True)
 p.add_argument('--new-scores',required=True);p.add_argument('--summary',required=True);p.add_argument('--worklist',required=True)
 p.add_argument('--workers',type=int,default=6)
 a=p.parse_args()
 if sha(a.judge)!=SF_SHA:raise ValueError('Wrong judge binary')
 cache={x['idx']:x for x in read(a.cache)}
 # Append-only scores from earlier passes if present.
 out=Path(a.new_scores)
 existing=read(out) if out.exists() else []
 for x in existing:cache[x['idx']]['scores'][x['move']]=x['score']
 rows=[x for f in a.screens for x in read(f)];groups=collections.defaultdict(dict)
 for x in rows:
  k=(x['arm'],x['budget']);i=x['id']
  if i in groups[k]:raise ValueError('Duplicate arm/position')
  groups[k][i]=x
 tasks=sorted({(x['id'],x['move']) for x in rows if x['move'] not in cache[x['id']]['scores']})
 print('missing SF11 scores:',len(tasks),flush=True)
 lock=threading.Lock();count=0
 with out.open('a') as f, concurrent.futures.ThreadPoolExecutor(max_workers=a.workers) as pool:
  def run(batch):
   nonlocal count
   e=UCI(a.judge,{'Threads':1,'Hash':32})
   try:
    for i,m in batch:
     x=e.run(cache[i],200000,m)
     if x['move']!=m:raise ValueError('forced move mismatch')
     row={'idx':i,'move':m,'score':x['score'],'info':x['info']}
     with lock:
      cache[i]['scores'][m]=x['score'];f.write(json.dumps(row)+'\n');f.flush();count+=1
      if count%50==0:print('judge',count,len(tasks),flush=True)
   finally:e.close()
  list(pool.map(run,[tasks[i::a.workers] for i in range(a.workers)]))
 # independent ranking: SF11 gross count, paired saved/new, mean capped loss, official direct bounds.
 def metric(i,m):
  c=cache[i];loss=max(0,c['ref']-c['scores'][m]);return loss,c['ref']>=-150 and loss>=150
 results=[];work=collections.defaultdict(set)
 for (arm,b),group in sorted(groups.items()):
  baseline=groups.get(('base',b))
  official_known=official_gross=official_saved=official_new=0
  gross=save=new=changed=0;losses=[];bloss=[];depth=[]
  cat=collections.defaultdict(lambda:[0,0,0])
  for i,r in group.items():
   c=cache[i];m=r['move'];loss,g=metric(i,m);gross+=g;losses.append(loss);depth.append(r['depth'])
   z=c['official'].get(m)
   if z is not None:official_known+=1;official_gross+=bool(z['gross'])
   else:work[(i,m)].add((arm,b))
   cat[c['category']][0]+=1;cat[c['category']][1]+=g
   if baseline and i in baseline:
    bm=baseline[i]['move'];l,bg=metric(i,bm);bloss.append(l);save+=bg and not g;new+=g and not bg;changed+=bm!=m
    cat[c['category']][2]+=bg
    bz=c['official'].get(bm)
    if z is not None and bz is not None:official_saved+=bz['gross'] and not z['gross'];official_new+=z['gross'] and not bz['gross']
  results.append(dict(arm=arm,budget=b,n=len(group),gross_sf11=gross,saved_sf11=save,new_sf11=new,mean_capped_loss=statistics.mean(min(v,1000) for v in losses),median_depth=statistics.median(depth),changed=changed,official_known=official_known,official_gross=official_gross,official_unknown=len(group)-official_known,official_gross_low=official_gross,official_gross_high=official_gross+len(group)-official_known,official_saved_known=official_saved,official_new_known=official_new,by_category=cat))
 Path(a.summary).write_text(json.dumps(results,indent=2)+'\n')
 with open(a.worklist,'w') as f:
  for (i,m),arms in sorted(work.items()):f.write(json.dumps(dict(idx=i,fen=cache[i]['fen'],move=m,official_ref=cache[i]['official_ref'],arms=sorted(arms)))+'\n')
 print('COMPLETE',len(tasks),'new scores',len(work),'official pairs')
 for r in results:print(r['arm'],r['budget'],r['n'],r['gross_sf11'],r['saved_sf11'],r['new_sf11'],round(r['mean_capped_loss'],1),r['official_gross_low'],r['official_gross_high'])
if __name__=='__main__':main()
