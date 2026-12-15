#!/usr/bin/env python3
"""Conditional suppression within exactly one causal child, never a production setting."""
import argparse,concurrent.futures,json
from types import SimpleNamespace
import n6_quiet_root_trace as qt
from n6_causal_replay import prefix_digest,NET_SHA
def load(path):
 with open(path) as f:return [json.loads(l) for l in f if l.strip()]
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--engine',required=True);p.add_argument('--net',required=True);p.add_argument('--targets',required=True);p.add_argument('--output',required=True);p.add_argument('--filters',default='0,1,2,3,4,5,6,7,8,9,10,11');p.add_argument('--workers',type=int,default=8)
 a=p.parse_args()
 assert qt.sha(a.net)==NET_SHA
 t=load(a.targets)
 tasks=[(x,m) for m in map(int,a.filters.split(',')) for x in t]
 def run(task):
  t,m=task;r={k:v for k,v in t.items() if k not in ('case','target_context')};r.update(filter=m,verified_prefix=False)
  try:
   budget=max(2000000,t['budget']*4)
   opts={'Move Overhead':0,'OwnBook':'false','RootTrialAt':t['event'],'RootTrialCap':0,'RootTrialMask':0,'RootTrialHalt':1,'RootRfpFilter':m}
   cfg=SimpleNamespace(engine=a.engine,net=a.net,hash=128,options=json.dumps(opts),timeout=120)
   raw=qt.run(cfg,t['case'],budget,0);new=qt.parse(raw,t['case'],budget)
   if prefix_digest(new,t)!=t['prefix_sha256']:raise ValueError('root prefix mismatch')
   ev=new['attempts'][t['attempt']]['events'][t['child_index']]
   if any(ev[k]!=v for k,v in t['target_context'].items()):raise ValueError('target context mismatch')
   if ev['naturalr']!=t['natural_r'] or ev['event']!=t['event'] or ev['mask']!=0 or ev['trial']!=1 or ev['nodes']-ev['spent']!=t['prefix_nodes']:raise ValueError('target marker mismatch')
   if sum(e.get('trial',0) for z in new['attempts'] for e in z['events'])!=1:raise ValueError('not exactly one target intervention')
   logs=[l for l in raw if l.startswith('info string rfptrace filterresult ')]
   if m:
    assert len(logs)==1
    fields=logs[0].split()[4:]
    log={k:int(v) for k,v in zip(fields[::2],fields[1::2])}
    assert log['filter']==m
   else:
    assert not logs
    log={'bypassed':0}
   if m==0 and (ev['firstscore']!=t['full_firstscore'] or ev['firstspent']!=t['full_firstspent'] or ev['firststop']):raise ValueError('zero-filter mismatch')
   if m==11 and (ev['firstscore']!=t['rfp_off_firstscore'] or ev['firstspent']!=t['rfp_off_firstspent'] or ev['firststop']):raise ValueError('all-off mismatch')
   r.update(verified_prefix=True,error=None,root_target=ev,filter_result=log,first_completed=not bool(ev['firststop']),crossed_alpha=None if ev['firststop'] else ev['firstscore']>ev['alpha'])
  except Exception as e:r['error']=str(e)
  return r
 print('tasks',len(tasks),flush=True)
 with open(a.output,'x') as out,concurrent.futures.ThreadPoolExecutor(max_workers=a.workers) as pool:
  for i,r in enumerate(pool.map(run,tasks),1):
   out.write(json.dumps(r,separators=(',',':'))+'\n');out.flush()
   if i%16==0 or not r['verified_prefix']:print(i,len(tasks),r['filter'],r['id'],r['verified_prefix'],r.get('error'),flush=True)
 print('COMPLETE',len(tasks),flush=True)
if __name__=='__main__':main()
