"""Independently verify watchdog pressure/lease evidence plus V3 complete audit.
Must run after actual root-owned lease; no engine launch. A clean pressure record is
necessary, not proof of dedicated CPUs or absence of external namespace contention.
"""
import argparse,datetime as dt,hashlib,json,pathlib,math
B=pathlib.Path('/workspace/scratch/972cfbcc380e/blackthink-audit/ram72');P=B/'endgame/see-timed-frozen-20261230'
WD='5373181d46d9f6f27eb4cc8892b5240aa3c60fd9e744d492dbe9f5e9f4ea5b20';RUN='9af929a15b325fe96683dda8072fd6430ad7e2c45cad5a03a362a85c116454af';AUD='6b001462da880246997b8dcec3ea545bd2381ee777cbd95422551cd4822070a5'
MF='e5699f170829d1e32923945f79019b50272542e7d0b96bcdc9c77cf172701cf4';KEYS='0410ce3c698e68b4be43a037fcca0e4157926e11e1392ae728f3eb04c0a0170d';GIDS='355b8f6c7770524956f6f6fbd341cbaae81ee3361d8526a68459c014f9f83844';GATE='3a4ab6cc89be97cccaf7ff8475f232738926d20b0e3f2dd7aade0533a3bcb90f';SWITCH='d6260633e2a7a8fd51348162940bd78b61401e0572f2547b095e14d1531dcb0f'
BASE='51426706edb9e3eecd1c30ac95049a6af57d49a1eb362d8b6f15792527570b7f';CAND='2ec5b58d70077210bfa50c08bf1d79fd248de841d901c76ecf21024b3140896a';NET='73fa6381fed503740bc7f339bf1f5035beb2288d1254c17d32dc6b3041a1cce1'
STOP=dt.datetime.fromisoformat('2026-12-30T15:00:00+00:00')
def req(x,m):
 if not x:raise RuntimeError(m)
def sha(p):
 h=hashlib.sha256()
 with open(p,'rb')as f:
  for b in iter(lambda:f.read(1048576),b''):h.update(b)
 return h.hexdigest()
def get(p):return json.loads(p.read_text())
def ratios(a,b):
 z={}
 for k,after in b['cpu_ticks'].items():
  before=a['cpu_ticks'][k];d=[x-y for x,y in zip(after,before)]
  req(len(d)==8 and all(x>=0 for x in d)and sum(d)>0,'CPU counter continuity')
  n=sum(d);z[k]={'idle':d[3]/n,'iowait':d[4]/n,'steal':d[7]/n,'busy':sum(d[i]for i in [0,1,2,5,6])/n,'total_ticks':n}
 return z
def compare(a,b):
 req(set(a)==set(b),'CPU sample keys')
 for k in a:
  req(set(a[k])==set(b[k])and all(math.isclose(a[k][q],b[k][q],rel_tol=0,abs_tol=1e-12)for q in a[k]),'CPU rate arithmetic')
def verify(a):
 for f,h in [(P/'watchdog.py',WD),(P/'timed_runner_v2.py',RUN),(P/'timed_audit_v3.py',AUD),(P/'manifest.json',MF),(P/'eval-only-source-paths.hex',KEYS),(P/'eval-only-source-game-ids.txt',GIDS)]:req(sha(f)==h,'exact source/manifest pin')
 s=get(a.watch/'setup.json');r=get(a.watch/'receipt.json')
 req(r['status']=='WATCHDOG_CLEAN'and r['reason']=='RUNNER_EXIT'and r['runner_returncode']==0 and r['boundary_unchanged']is True and not r['owned_survivors']and not r['unknown_group_members']and not any(x[2]=='SIGNALED'for x in r['forced_signals']),'watchdog invalid')
 req(r['setup_sha']==sha(a.watch/'setup.json')and r['monitor_sha']==sha(a.watch/'monitor.jsonl')and r['runner_receipt_sha']==sha(a.run/'receipt.json'),'watchdog receipt binding')
 req(s['schema']=='SEE_TIMED_WATCHDOG_V1'and s['watchdog_sha']==WD and s['runner_sha']==RUN and s['audit_sha']==AUD and s['manifest_sha']==MF and s['source_key_sha']==KEYS and s['source_gid_sha']==GIDS and s['interval_seconds']==8 and s['floor_bytes']>=3250000000 and s['mem_floor']==2*1024**3,'setup contract')
 req(s['boundary']['gate_sha']==GATE and s['boundary']['switch_sha']==SWITCH and s['boundary']['qa_target']==10000 and s['boundary']['qa_sha']==s['qa_sha']==sha(a.qa),'source QA pin')
 l=get(a.lease);req(sha(a.lease)==s['lease_sha']and l['schema']=='SEE_TIMED_ROOT_LEASE_V1' and l['lease_id']==s['lease_id']and l['cpus']==s['cpus']and l['monitor_cpu']==s['monitor_cpu']and l['no_other_jobs_verified']is True and l['training_locked']is True and l['qa_sha']==s['qa_sha']and l['gate_sha']==GATE and l['manifest_sha']==MF and l['source_key_sha']==KEYS and l['source_gid_sha']==GIDS,'external lease pin')
 t=dt.datetime.fromisoformat(s['start_utc']);req(t>=STOP and dt.datetime.fromisoformat(l['issued_utc'])<=t and (dt.datetime.fromisoformat(l['expires_utc'])-t).total_seconds()>=s['lease_seconds'],'lease validity')
 cpus=set(s['cpus']);req(4<=len(cpus)<=6 and s['monitor_cpu']not in cpus,'CPU selection')
 rs=get(a.run/'setup.json');rr=get(a.run/'receipt.json')
 req(rr['setup_sha']==sha(a.run/'setup.json')and rs['runner_sha']==RUN and rs['base_sha']==BASE and rs['candidate_sha']==CAND and rs['net_sha']==NET and rs['manifest_sha']==MF and rs['lease_id']==s['lease_id']and rs['cpus']==s['cpus']and rs['monitor_cpu']==s['monitor_cpu']and rs['floor_bytes']==s['floor_bytes']and rs['seconds']==s['seconds'],'actual runner setup')
 req(rs['lease_end_monotonic_ns']<s['deadline_ns']and rr['pins_unchanged'] and not rr['surviving_groups']and not rr['forced_groups']and rr['worker_exitcodes']==[0]*len(cpus),'runner cleanup')
 events=[json.loads(x)for x in (a.watch/'monitor.jsonl').open()]
 req(events[0]['event']=='preflight_start'and events[1]['event']=='preflight_end'and events[2]['event']=='runner_start'and events[-1]['event']=='final','monitor sequence')
 req(events[0]['boundary']==s['boundary']and events[1]['pass_idle']is True,'preflight boundary')
 def resources(z):
  req(set(z['cpu_ticks'])=={str(x)for x in cpus} and z['disk_free']>=s['floor_bytes']and z['mem_available']>=s['mem_floor'],'snapshot resource floor')
  req(z['visible_cpu_count']>=len(cpus)+1 and z['runnable']>=0 and len(z['loadavg'])==3,'snapshot host fields')
 pre=events[0]['snapshot'];prev=events[1]['snapshot'];resources(pre);resources(prev);req(5<=(prev['monotonic_ns']-pre['monotonic_ns'])/1e9<=8,'preflight sample duration')
 q=ratios(pre,prev);compare(q,events[1]['rates']);req(all(x['idle']>=.80 and x['steal']<=.10 and x['iowait']<=.05 for x in q.values()),'preflight idle/steal/io')
 anchor=events[2]['runner'];req(anchor['pid']==anchor['pgid']==anchor['sid'] and events[2]['watchdog_affinity']==[s['monitor_cpu']] and prev['monotonic_ns']<=events[2]['monotonic_ns']<rs['lease_end_monotonic_ns'],'runner start evidence')
 ids={tuple(x)for x in r['known_process_identities']};groups={tuple(x)for x in r['known_groups']};req((anchor['pid'],anchor['start'])in groups and groups<=ids,'group ancestry receipt')
 streak={'STEAL':0,'IOWAIT':0,'RUNQUEUE':0};samples=0;worst={'steal':0.,'iowait':0.};min_mem=pre['mem_available'];min_disk=pre['disk_free']
 def inspect(z,logged,gap,record):
  nonlocal prev,min_mem,min_disk
  resources(z);actual_gap=(z['monotonic_ns']-prev['monotonic_ns'])/1e9
  req(1<=actual_gap<=15 and math.isclose(actual_gap,gap,rel_tol=0,abs_tol=1e-9),'pressure sample gap')
  rr=ratios(prev,z);compare(rr,logged)
  maxima={k:max(x[k]for x in rr.values())for k in ('steal','iowait')};averages={k:sum(x[k]for x in rr.values())/len(rr)for k in maxima}
  req(maxima['steal']<=.50,'extreme steal')
  bad={'STEAL':maxima['steal']>.15 or averages['steal']>.10,'IOWAIT':maxima['iowait']>.25 or averages['iowait']>.10,'RUNQUEUE':z['runnable']>z['visible_cpu_count']+2}
  for k,v in bad.items():streak[k]=streak[k]+1 if v else 0
  req(max(streak.values())<3 and record==streak,'sustained pressure/rate provenance')
  for k in worst:worst[k]=max(worst[k],maxima[k])
  min_mem=min(min_mem,z['mem_available']);min_disk=min(min_disk,z['disk_free']);prev=z
 for e in events[3:-1]:
  if e['event']=='group_discovery':
   req(all(tuple(x)in groups for x in e['groups']),'group discovery unknown');continue
  req(e['event']=='sample'and e['issue']is None,'unexpected/error/signal event')
  req(e['gap_s']>=8,'sample interval')
  inspect(e['snapshot'],e['rates'],e['gap_s'],e['streak']);samples+=1
  req(all((p['pid'],p['start'])in ids for p in e['owned']),'unknown sampled process identity')
  req(all(tuple(g)in groups for g in e['known_groups']),'unknown sampled group')
  for proc in e['owned']:
   aff=proc.get('affinity')
   if proc['pid']==anchor['pid']:req(aff==[s['monitor_cpu']]or aff is None,'runner monitor affinity')
   elif proc['state']!='Z'and aff is not None:req(len(aff)==1 and aff[0]in cpus,'worker/engine CPU affinity')
 final=events[-1];req(final['reason']=='RUNNER_EXIT'and final['runner_returncode']==0 and final['boundary_unchanged']is True and not final['survivors']and not final['unknown_group_members']and not final['forced_signals']and final['issue']is None,'final resource/cleanup')
 resources(final['snapshot']);req(final['snapshot']['monotonic_ns']<s['deadline_ns'],'lease deadline')
 if final['rates']is not None:inspect(final['snapshot'],final['rates'],final['gap_s'],final['streak'])
 else:req(0<=(final['snapshot']['monotonic_ns']-prev['monotonic_ns'])<1e9,'unmeasured final interval')
 req(samples==r['samples']and samples>0,'monitor sample count')
 worker_ids=set()
 for p in a.run.glob('lane-*.jsonl'):
  first=json.loads(next(p.open()));req(first['event']=='worker_start'and first['pid']==first['pgid']and first['cpu']in cpus,'lane group')
  worker_ids.add(first['pid'])
 req(len(worker_ids)==len(cpus)and {anchor['pid']}|worker_ids<={x[0]for x in groups},'worker group receipts')
 audit=get(a.audit/'report.json');req(audit['status']=='COMPLETE_CLEAN'and audit['primary_valid']is True and audit['attempted_games']==400 and audit['complete_pairs']==200 and not audit['faults']and audit['paired_primary']is not None,'V3 complete primary')
 req(audit['keys_sha']==sha(a.audit/'eval-only-orbits.hex'),'audit key pin')
 allkeys=set((a.audit/'eval-only-orbits.hex').read_text().splitlines());source=set((P/'eval-only-source-paths.hex').read_text().splitlines());req(source<=allkeys and len(allkeys)==audit['eval_only_keys'],'source key union')
 return {'status':'WATCHDOG_AND_V3_CLEAN','scope':'EVAL_ONLY; conditional paired timed cohort, not official Elo; no training clearance','lease_id':s['lease_id'],'watchdog_receipt_sha':sha(a.watch/'receipt.json'),'runner_receipt_sha':sha(a.run/'receipt.json'),'audit_report_sha':sha(a.audit/'report.json'),'samples':samples,'max_observed_steal':worst['steal'],'max_observed_iowait':worst['iowait'],'min_sampled_mem_available':min_mem,'min_sampled_disk_free':min_disk,'known_groups':len(groups),'primary_valid':True,'notes':'External root CPU exclusivity/pressure declaration still required; /proc samples not dedicated hardware or proof against all invisible contention.'}
if __name__=='__main__':
 p=argparse.ArgumentParser()
 for k in ('watch','run','audit','qa','lease','out'):p.add_argument('--'+k,type=pathlib.Path,required=True)
 a=p.parse_args();req(not a.out.exists(),'fresh independent verifier output required')
 try:v=verify(a)
 except Exception as x:
  v={'status':'WATCHDOG_OR_AUDIT_INVALID','primary_valid':False,'error':repr(x),'notes':'No Elo or training clearance'}
  with a.out.open('x')as f:json.dump(v,f,indent=2,sort_keys=True);f.write('\n')
  raise
 with a.out.open('x')as f:json.dump(v,f,indent=2,sort_keys=True);f.write('\n')
 print(json.dumps(v))

