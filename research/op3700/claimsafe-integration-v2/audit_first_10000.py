"""Predeclared independent after-switch audit, no training or production writes.
Primary cohort: first 10,000 complete natural terminal attempts (eligible and held),
ordered by wave/worker/attempt ID, never by outcome or selected rows.
Unresolved/prefix rejects preceding cutoff included; crossing whole wave verified
and accounted for separately. Run with bounded CPU time after enough complete waves.
"""
import argparse,collections,datetime,hashlib,json,time
from pathlib import Path
import chess,numpy as np
from verify_claimsafe import verify
from verify_night_selfplay import require,sha,phase,REC
from produce_night_selfplay import prefix_moves,digest_hit
from gate_v2 import gate_load
N=10000
BASE=range(152,163)
def baseline(root):
 by=collections.defaultdict(collections.Counter);receipts=[]
 for w in BASE:
  p=root/'runs'/f'wave-{w:03d}';v=json.loads((p/'verified/verified.json').read_text())
  require(v['status']=='VERIFIED_KNOWN_SCOPE_QUARANTINE_ONLY' and v.get('schema')!='RAM72_CLAIMSAFE_VERIFIED_V2','baseline receipt invalid')
  receipts.append({'wave':w,'sha256':sha(p/'verified/verified.json')})
  for x in v['workers']:
   r=json.loads((p/x['path']/'receipt.json').read_text());require(sha(p/x['path']/'receipt.json')==x['receipt_sha256'],'baseline worker receipt')
   q=by[str(r['budget'])];q['allocated_worker_seconds']+=r['wall_seconds'];q['child_cpu_seconds_reported']+=r['child_cpu_seconds'];q['games']+=r['terminal_games'];q['raw_candidates']+=r['candidates'];q['accepted']+=x['accepted'];q['nodes']+=r['native_nodes']
 return {'waves':receipts,'by_budget':{b:rates(q) for b,q in by.items()}}
def rates(q):
 q=dict(q);sec=q.get('allocated_worker_seconds',0)
 if sec:q.update(accepted_per_allocated_core_hour=q.get('accepted',0)*3600/sec,raw_candidates_per_allocated_core_hour=q.get('raw_candidates',0)*3600/sec,nodes_per_allocated_core_hour=q.get('nodes',0)*3600/sec,games_per_allocated_core_hour=q.get('games',0)*3600/sec)
 return q
def audit(root,gate,gate_sha,first):
 cfg,checked=gate_load(gate,gate_sha,'QUARANTINE_ONLY');dig=np.memmap(checked('known_all_digests'),dtype='<u8',mode='r')
 inventory=[];available=0
 for w in range(first,10000):
  p=root/'runs'/f'wave-{w:03d}';out=p/'verified/verified.json'
  if not out.is_file():break
  v=json.loads(out.read_text());require(v['schema']=='RAM72_CLAIMSAFE_VERIFIED_V2' and v['gate_sha256']==gate_sha,'unrecognized audit wave')
  inventory.append((w,p,v));available+=v['policy_counts'].get('NATURAL_ELIGIBLE',0)+v['policy_counts'].get('HELD_AMBIGUOUS',0)
  if available>=N:break
 if available<N:return {'status':'WAIT_FOR_FIXED_COHORT','available_complete':available,'target':N,'first_wave':first,'last_verified_wave':inventory[-1][0] if inventory else None}
 primary=collections.defaultdict(collections.Counter);allwave=collections.defaultdict(collections.Counter);cohort=[];cutoff=None;complete=0;seen_gids=set();seen_seeds=set();raw_inventory=[]
 for w,p,v in inventory:
  worker_rc=[];eligible={};held=set();wave_counts=collections.Counter()
  for x in sorted(v['workers'],key=lambda x:x['path']):
   s=p/x['path'];r=json.loads((s/'receipt.json').read_text());require(sha(s/'receipt.json')==x['receipt_sha256'] and r['gate_sha256']==gate_sha and r['sources']==cfg['sources'],'worker binding')
   al=s/'attempts.jsonl';gl=s/'all-trajectories.jsonl';require(sha(al)==r['attempts_sha256'] and sha(gl)==r['ledger_sha256'],'raw worker integrity')
   raw_inventory.append({'wave':w,'worker':x['path'],'receipt_sha256':x['receipt_sha256'],'attempts_sha256':r['attempts_sha256'],'ledger_sha256':r['ledger_sha256']})
   trace={g['game_id']:g for g in map(json.loads,gl.open())};attempts=list(map(json.loads,al.open()));require(len(attempts)==r['attempts'],'attempt count')
   worker_counts=collections.Counter();budget=str(r['budget']);allwave[budget]['allocated_worker_seconds']+=r['wall_seconds'];allwave[budget]['accepted']+=x['accepted']
   for i,a in enumerate(attempts):
    gid=a['gid'];seed=a['seed'];require(gid==r['game_id_base']+i and seed==r['seed_base']+i and gid not in seen_gids and seed not in seen_seeds,'duplicate lease');seen_gids.add(gid);seen_seeds.add(seed)
    q=collections.Counter();q['attempts']=1;q['nodes']=a['nodes'];q[a['reason']]+=1
    if a['reason']=='TERMINAL_PREFIX':require(prefix_moves(seed) is None and a['nodes']==0,'prefix rejection unsupported')
    else:
     g=trace.pop(gid);require(g['budget']==r['budget'] and g['seed']==seed and g['prefix']==prefix_moves(seed) and g['native_nodes']==a['nodes'] and g['eligibility']==a['reason'],'trajectory mismatch')
     result=verify(g,scope='QUARANTINE_ONLY');q['raw_candidates']=result['raw_candidates'];q['eligible_candidates']=result['admitted_candidates'];q['claims']=len(g['claims']);q['plies']=len(g['prefix'])+len(g['search']);q['misaligned']=sum(not m['aligned'] for m in g['search'])
     for e in g['claims']:
      for rule in e['witnesses']:q['claim_'+rule]+=1
     q['protected_rejected']=sum(m['protected_rejected'] for m in g['search'])
     b=chess.Board()
     for u in g['prefix']:b.push_uci(u)
     for m in g['search']:
      if m['sel']:
       require(not digest_hit(b,dig),'selected known protected key');q['raw_phase_'+phase(b)]+=1
       if g['eligibility']=='NATURAL_ELIGIBLE':
        cp=m['cp'];q['eligible_cp_abs_'+('0_49' if abs(cp)<50 else '50_199' if abs(cp)<200 else '200_499' if abs(cp)<500 else '500_999' if abs(cp)<1000 else '1000_3999')]+=1
        q['eligible_stm_'+('W' if b.turn else 'B')]+=1
        q['eligible_wdl_stm_'+('D' if g['result']=='1/2-1/2' else 'W' if g['result']==('1-0' if b.turn else '0-1') else 'L')]+=1
      if m['sel'] and g['eligibility']=='NATURAL_ELIGIBLE':q['eligible_phase_'+phase(b)]+=1
      if m['protected_rejected']:require(digest_hit(b,dig),'false protected rejection')
      b.push_uci(m['uci'])
     if result['status']=='NATURAL_ELIGIBLE':eligible[gid]=0
     else:held.add(gid)
     if g['result'] is not None:q['games']+=1;q['terminal_'+g['termination']]+=1;q['result_'+g['result']]+=1
    worker_counts.update(q);wave_counts.update(q);allwave[budget].update(q)
    if cutoff is None:
     primary[budget].update(q);cohort.append({'gid':gid,'seed':seed,'budget':budget,'status':a['reason']});complete+=q['games']
     if complete==N:cutoff={'wave':w,'worker':x['path'],'gid':gid}
   require(not trace,'unlinked trajectory')
   require(worker_counts['nodes']==r['native_nodes'] and worker_counts['attempts']==r['attempts'],'worker totals')
   for k in ('NATURAL_ELIGIBLE','HELD_AMBIGUOUS','UNRESOLVED_REJECT','TERMINAL_PREFIX','raw_candidates','protected_rejected','misaligned'):
    require(worker_counts[k]==r['counts'].get(k,0),'worker policy count '+k)
   require(worker_counts['eligible_candidates']==r['counts'].get('admitted_candidates',0),'worker eligible count')
  # Crosscheck BTD counts and disallow any held/unresolved raw IDs.
  count=0
  for name,spec in v['files'].items():
   f=p/'verified'/name;require(sha(f)==spec['sha256'] and f.stat().st_size==spec['rows']*REC.size,'BTD receipt')
   with f.open('rb') as h:
    for row in iter(lambda:h.read(REC.size),b''):
     gid=REC.unpack(row)[-1];require(gid in eligible and gid not in held,'held/unresolved BTD leak');eligible[gid]+=1;count+=1
  require(count==sum(v['counts'].values()),'BTD total mismatch')
  require(count+v['dedup']==wave_counts['eligible_candidates'],'wave candidate no leakage accounting')
  for k in ('NATURAL_ELIGIBLE','HELD_AMBIGUOUS','UNRESOLVED_REJECT','TERMINAL_PREFIX','raw_candidates','protected_rejected','misaligned'):
   require(wave_counts[k]==v['policy_counts'].get(k,0),'wave policy count '+k)
  for gid in list(eligible):
   if cutoff is None or gid<=cutoff['gid']:
    # Leases monotonic by wave/worker/attempt; exact BTD admitted count in primary.
    budget='10000' if (gid-(3500000000+w*100000))//10000<len(v['workers'])//2 else '20000'
    primary[budget]['accepted']+=eligible[gid]
 require(complete==N and cutoff is not None,'incorrect cutoff')
 return {'status':'COMPLETE_FIXED_COHORT_QUARANTINE_ONLY','scope':'no clearance','first_wave':first,'cutoff':cutoff,'target_complete':N,'primary_by_budget':{k:dict(v) for k,v in primary.items()},'whole_wave_by_budget':{k:rates(v) for k,v in allwave.items()},'raw_inventory':raw_inventory,'cohort':cohort,'baseline':baseline(root),'throughput_note':'Measured allocated worker wall seconds x one CPU per worker; no actual CPU-time equivalence. Prior child_cpu_seconds may be zero due telemetry. Rate comparison uses all whole waves to avoid assigning fractional worker time to primary cutoff.'}
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--root',required=True);p.add_argument('--gate',required=True);p.add_argument('--gate-sha256',required=True);p.add_argument('--first-wave',type=int,required=True);p.add_argument('--out',required=True);a=p.parse_args()
 result=audit(Path(a.root).resolve(),Path(a.gate).resolve(),a.gate_sha256,a.first_wave)
 out=Path(a.out);require(not out.exists(),'output already exists');out.write_text(json.dumps(result,sort_keys=True,indent=2)+'\n');print(result['status'])
