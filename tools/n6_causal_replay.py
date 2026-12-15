#!/usr/bin/env python3
"""Replay selected root-child events against archived SHA-256 search prefixes.
Requires exact H512 net and the diagnostic build; only single-thread fixed nodes.
A halt trial reports a null-window bound, NOT a final chess choice.
"""
import argparse
import concurrent.futures
import hashlib
import json
from pathlib import Path
from types import SimpleNamespace
import n6_quiet_root_trace as qt

NET_SHA = '38f96fade3a34fc59a6ddb3173727b22fd9e2035401c39cd9730e1f184f767f9'
TRIAL_FIELDS = {'event','mask','naturalr','trial','firststop','firstspent'}

def prefix_digest(row, t):
    attempts = row['attempts']
    ai, ei = t['attempt'], t['child_index']
    def strip(events):
        return [{k:v for k,v in e.items() if k not in TRIAL_FIELDS} for e in events]
    prefix = [{'start': a['start'], 'end':a['end'], 'events':strip(a['events'])} for a in attempts[:ai]]
    a = attempts[ai]
    prefix.append({'start':a['start'], 'events':strip(a['events'][:ei])})
    return hashlib.sha256(json.dumps(prefix,sort_keys=True,separators=(',',':')).encode()).hexdigest()

def load(path):
    with open(path) as f:
        return [json.loads(l) for l in f if l.strip()]

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--engine',required=True)
    p.add_argument('--net',required=True)
    p.add_argument('--targets',required=True)
    p.add_argument('--mode',choices=['halt','cap1','same-budget','subtree'],required=True)
    p.add_argument('--output',required=True)
    p.add_argument('--prior-halt')
    p.add_argument('--masks',default='0,1,2,4,8,16,32,64,128')
    p.add_argument('--residual-budget',type=int,default=100000)
    p.add_argument('--min-budget',type=int,default=0)
    p.add_argument('--role',choices=['practical','control','dev'])
    p.add_argument('--workers',type=int,default=4)
    p.add_argument('--limit',type=int)
    a=p.parse_args()
    if qt.sha(a.net)!=NET_SHA: raise ValueError('Wrong frozen net')
    targets=[t for t in load(a.targets) if t['budget']>=a.min_budget and (a.role is None or t['role']==a.role)]
    key=lambda t:(t['role'],t['id'],t['budget'])
    if a.mode=='subtree':
        if not a.prior_halt: p.error('--prior-halt required for subtree')
        prior={key(x):x for x in load(a.prior_halt)}
        targets=[t for t in targets if t['budget']<=a.residual_budget and prior[key(t)]['verified_prefix'] and prior[key(t)]['crossed_alpha'] is False]
        masks=list(map(int,a.masks.split(',')))
    else:
        prior={}; masks=[0]
    tasks=[(t,m) for t in targets[:a.limit] for m in masks]
    def run(task):
        t,mask=task
        r={k:v for k,v in t.items() if k!='case'}
        r.update(mode=a.mode,mask=mask,verified_prefix=False)
        try:
            budget=t['budget'] if a.mode=='same-budget' else max(2000000,t['budget']*4)
            opts={'Move Overhead':0,'OwnBook':'false','RootTrialAt':t['event'],'RootTrialCap':int(a.mode=='cap1'),'RootTrialMask':mask,'RootTrialHalt':int(a.mode!='same-budget')}
            cfg=SimpleNamespace(engine=a.engine,net=a.net,hash=128,options=json.dumps(opts),timeout=120)
            row=qt.parse(qt.run(cfg,t['case'],budget,0),t['case'],budget)
            if prefix_digest(row,t)!=t['prefix_sha256']: raise ValueError('Prefix digest mismatch')
            ev=row['attempts'][t['attempt']]['events'][t['child_index']]
            if any(ev[k]!=v for k,v in t['target_context'].items()): raise ValueError('Target context mismatch')
            if ev['naturalr']!=t['natural_r'] or ev['event']!=t['event'] or ev['mask']!=mask or ev['trial']!=1 or ev['nodes']-ev['spent']!=t['prefix_nodes']:raise ValueError('Intervention mismatch')
            if sum(e.get('trial',0) for z in row['attempts'] for e in z['events'])!=1: raise ValueError('Not exactly one intervention')
            if a.mode=='subtree' and mask==0:
                old=prior[key(t)]['target']
                if any(old[k]!=ev[k] for k in ('firstscore','firstspent','firststop')):raise ValueError('Unmasked full-depth replay mismatch')
            r.update(verified_prefix=True,error=None,search_budget=budget,new_final=row['final'],new_bestmove=row['bestmove'],target=ev,first_completed=not bool(ev['firststop']),crossed_alpha=None if ev['firststop'] else ev['firstscore']>ev['alpha'],first_cost_ratio=ev['firstspent']/max(1,t['baseline_spent']),new_ref_selected=row['final']['move']==t['reference'])
        except Exception as e:
            r['error']=str(e)
        return r
    with open(a.output,'x') as out, concurrent.futures.ThreadPoolExecutor(max_workers=a.workers) as pool:
        for i,r in enumerate(pool.map(run,tasks),1):
            out.write(json.dumps(r)+'\n');out.flush()
            if i%20==0 or not r['verified_prefix']: print(i,len(tasks),r['id'],r['mask'],r['verified_prefix'],r.get('error'),flush=True)
    print('COMPLETE',len(tasks))
if __name__=='__main__':main()
