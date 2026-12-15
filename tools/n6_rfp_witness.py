#!/usr/bin/env python3
"""Causal cutoff-level replay. A single suppressed reverse-futility return per run."""
import argparse, collections, concurrent.futures, hashlib, json, pathlib, random, threading
from types import SimpleNamespace
import n6_quiet_root_trace as qt
from n6_causal_replay import prefix_digest, NET_SHA
def load(path):
 with open(path) as f:return [json.loads(l) for l in f if l.strip()]
def key(t):return t['role'],t['id'],t['budget']
def digest(seq):return hashlib.sha256(json.dumps(seq,sort_keys=True,separators=(',',':')).encode()).hexdigest()
def parse_rfp(lines):
 events=[];result=[]
 for l in lines:
  if l.startswith('info string rfptrace cutoff '):
   data,fen=l.split(' fen ',1);x=data.split()[4:];assert len(x)%2==0
   events.append(dict({k:int(v) for k,v in zip(x[::2],x[1::2])},fen=fen))
  elif l.startswith('info string rfptrace result '):
   x=l.split()[4:];result.append({k:int(v) for k,v in zip(x[::2],x[1::2])})
 return events,result
def run(a,t,skip,baseline=None):
 r={k:v for k,v in t.items() if k not in ('case','target_context')}
 r.update(skip=skip,verified_prefix=False)
 try:
  budget=max(2000000,t['budget']*4)
  opts={'Move Overhead':0,'OwnBook':'false','RootTrialAt':t['event'],'RootTrialCap':0,'RootTrialMask':0,'RootTrialHalt':1,'RootRfpTrace':1,'RootRfpSkip':skip}
  cfg=SimpleNamespace(engine=a.engine,net=a.net,hash=128,options=json.dumps(opts),timeout=120)
  raw=qt.run(cfg,t['case'],budget,0);new=qt.parse(raw,t['case'],budget)
  if prefix_digest(new,t)!=t['prefix_sha256']:raise ValueError('root prefix digest mismatch')
  ev=new['attempts'][t['attempt']]['events'][t['child_index']]
  if any(ev[k]!=v for k,v in t['target_context'].items()):raise ValueError('target context mismatch')
  if ev['naturalr']!=t['natural_r'] or ev['event']!=t['event'] or ev['mask']!=0 or ev['trial']!=1 or ev['nodes']-ev['spent']!=t['prefix_nodes']:raise ValueError('target marker mismatch')
  if sum(e.get('trial',0) for z in new['attempts'] for e in z['events'])!=1:raise ValueError('not exactly one target intervention')
  events,local=parse_rfp(raw)
  if not skip:
   if ev['firstscore']!=t['full_firstscore'] or ev['firstspent']!=t['full_firstspent'] or ev['firststop']:raise ValueError('unmodified full-depth child mismatch')
   if any(x['event']!=i or x['skip'] for i,x in enumerate(events,1)) or local:raise ValueError('unexpected RFP events')
   r.update(events=events,event_count=len(events),rfp_digest=digest(events))
  else:
   if len(events)!=skip or len(local)!=1:raise ValueError('not exactly one suppressed cutoff')
   selected=events[-1];assert selected['skip']==1
   normalized=[*events[:-1],dict(selected,skip=0)]
   if normalized!=baseline['events'][:skip]:raise ValueError('RFP prefix mismatch')
   loc=local[0];assert loc['call']==selected['call']
   r.update(cutoff=selected,rfp_prefix_sha256=digest(normalized),local_result=loc,
      false_cutoff=None if loc['stop'] else loc['score']<selected['beta'])
  r.update(verified_prefix=True,error=None,root_target=ev,first_completed=not bool(ev['firststop']),
           root_crossed=None if ev['firststop'] else ev['firstscore']>ev['alpha'])
 except Exception as e:r['error']=str(e)
 return r
def choose(t,b,n,exhaustive):
 events=b['events']
 if exhaustive or len(events)<=n:return [x['event'] for x in events]
 picked={}
 def take(lst,k):
  for x in lst:
   if k==0:break
   if x['event'] not in picked:picked[x['event']]=x;k-=1
 # deterministic multi-stratum sample; attempt exact single cutoff, not full disable.
 take(sorted(events,key=lambda x:(x['ply'],x['event'])),min(5,n//4))
 take(sorted(events,key=lambda x:(x['slack'],x['ply'],x['event'])),min(5,n//4))
 take(sorted(events,key=lambda x:(x['slack'],x['event'])),min(4,n//4))
 rem=[x for x in events if x['event'] not in picked]
 random.Random(20261215+t['event']).shuffle(rem);take(rem,n-len(picked))
 return sorted(picked)
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--engine',required=True);p.add_argument('--net',required=True);p.add_argument('--targets',required=True);p.add_argument('--output',required=True)
 p.add_argument('--mode',choices=['trace','skip'],required=True);p.add_argument('--baseline');p.add_argument('--workers',type=int,default=8);p.add_argument('--per-case',type=int,default=24);p.add_argument('--exhaustive-id');p.add_argument('--only-id');p.add_argument('--only-budget',type=int);p.add_argument('--event',type=int,help='only replay this baseline RFP event ordinal')
 a=p.parse_args()
 if qt.sha(a.net)!=NET_SHA:raise ValueError('Wrong net')
 targets=[t for t in load(a.targets) if (a.only_id is None or t['id']==a.only_id) and (a.only_budget is None or t['budget']==a.only_budget)]
 if a.mode=='trace':tasks=[(t,0,None) for t in targets]
 else:
  assert a.baseline
  b={key(x):x for x in load(a.baseline)}
  tasks=[(t,i,b[key(t)]) for t in targets if b[key(t)]['verified_prefix'] for i in ([a.event] if a.event is not None else choose(t,b[key(t)],a.per_case,t['id']==a.exhaustive_id))]
 # Round robin across cases to expose progress on all cohorts, not just first target.
 if a.mode=='skip':tasks.sort(key=lambda x:(x[1],x[0]['budget'],x[0]['id']))
 print('tasks',len(tasks),flush=True)
 with open(a.output,'x') as out,concurrent.futures.ThreadPoolExecutor(max_workers=a.workers) as pool:
  for i,r in enumerate(pool.map(lambda x:run(a,*x),tasks),1):
   out.write(json.dumps(r,separators=(',',':'))+'\n');out.flush()
   if a.mode=='trace' or i%20==0 or not r['verified_prefix'] or r.get('root_crossed'):
    print(i,len(tasks),r['id'],r['budget'],r['skip'],r['verified_prefix'],r.get('event_count'),r.get('false_cutoff'),r.get('root_crossed'),r.get('error'),flush=True)
 print('COMPLETE',len(tasks),flush=True)
if __name__=='__main__':main()
