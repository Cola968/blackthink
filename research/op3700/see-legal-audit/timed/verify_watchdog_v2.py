"""Independently verify watchdog pressure/lease evidence plus V3 complete audit.
Must run after actual root-owned lease; no engine launch. A clean pressure record is
necessary, not proof of dedicated CPUs or absence of external namespace contention.
"""
import argparse,datetime as dt,hashlib,json,pathlib,math
B=pathlib.Path('/workspace/scratch/972cfbcc380e/blackthink-audit/ram72');P=B/'endgame/see-timed-frozen-20261230'
WD='f78a160bef3768826261c43fa4f7732df7997af383d9bd4690500cf9678e9049';EXECUTOR='43ac2b978aa9904e0da041f31682fcd651f511ae8b4b3b2e9c0f0a00dd28d2fd';RUN='9af929a15b325fe96683dda8072fd6430ad7e2c45cad5a03a362a85c116454af';AUD='6b001462da880246997b8dcec3ea545bd2381ee777cbd95422551cd4822070a5'
MF='e5699f170829d1e32923945f79019b50272542e7d0b96bcdc9c77cf172701cf4';KEYS='0410ce3c698e68b4be43a037fcca0e4157926e11e1392ae728f3eb04c0a0170d';GIDS='355b8f6c7770524956f6f6fbd341cbaae81ee3361d8526a68459c014f9f83844';GATE='3a4ab6cc89be97cccaf7ff8475f232738926d20b0e3f2dd7aade0533a3bcb90f';SWITCH='d6260633e2a7a8fd51348162940bd78b61401e0572f2547b095e14d1531dcb0f'
BASE='51426706edb9e3eecd1c30ac95049a6af57d49a1eb362d8b6f15792527570b7f';CAND='2ec5b58d70077210bfa50c08bf1d79fd248de841d901c76ecf21024b3140896a';NET='73fa6381fed503740bc7f339bf1f5035beb2288d1254c17d32dc6b3041a1cce1'
SIDECAR='d74055f66a1461757ee8df1c080841fecc653aa82b65cca209be9ae7c292b771';N=B/'night/handover-g3';HOLD=B/'night/claimsafe-v1-post-see-timed-holdout-20261230'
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
 for f,h in [(P/'watchdog_v2.py',WD),(P/'execute_audit_bound.py',EXECUTOR),(P/'timed_runner_v2.py',RUN),(P/'timed_audit_v3.py',AUD),(P/'manifest.json',MF),(P/'eval-only-source-paths.hex',KEYS),(P/'eval-only-source-game-ids.txt',GIDS)]:req(sha(f)==h,'exact source/manifest pin')
 s=get(a.watch/'setup.json');r=get(a.watch/'receipt.json')
 req(r['status']=='WATCHDOG_CLEAN'and r['reason']=='RUNNER_EXIT'and r['runner_returncode']==0 and r['boundary_unchanged']is True and not r['owned_survivors']and not r['unknown_group_members']and not any(x[2]=='SIGNALED'for x in r['forced_signals'])and not r['reaped_adopted'],'watchdog invalid')
 req(r['setup_sha']==sha(a.watch/'setup.json')and r['monitor_sha']==sha(a.watch/'monitor.jsonl')and r['runner_receipt_sha']==sha(a.run/'receipt.json'),'watchdog receipt binding')
 req(s['schema']=='SEE_TIMED_WATCHDOG_V1'and s['watchdog_sha']==WD and s['runner_sha']==RUN and s['audit_sha']==AUD and s['manifest_sha']==MF and s['source_key_sha']==KEYS and s['source_gid_sha']==GIDS and s['interval_seconds']==8 and s['floor_bytes']>=3250000000 and s['mem_floor']==2*1024**3 and s['subreaper_enabled']is True and len(s['subreaper_identity'])==2,'setup contract')
 req(s['boundary']['gate_sha']==GATE and s['boundary']['switch_sha']==SWITCH and s['boundary']['qa_target']==10000 and s['boundary']['qa_sha']==s['qa_sha']==sha(a.qa),'source QA pin')
 # Recompute retained frozen controller proof, not the wrapper's unchanged boolean.
 bound=s['boundary'];ts=a.watch/'terminal-status.json';tl=a.watch/'terminal-controller.log';tr=a.watch/'terminal-last-receipt.json'
 req(sha(ts)==bound['status_sha'] and sha(tl)==bound['controller_log_sha']and sha(tr)==bound['last_receipt_sha'],'retained boundary byte pins')
 st=get(ts);last=None
 for line in tl.open():
  try:j=json.loads(line)
  except json.JSONDecodeError:continue
  if isinstance(j,dict)and j.get('status')=='WAVE_COMPLETE':last=j
 req(st['status']=='DEADLINE_COMPLETE'and st['controller']=='CLAIMSAFE_V2'and st['gate_sha256']==GATE and dt.datetime.fromisoformat(st['updated_utc'])>=STOP-dt.timedelta(seconds=90),'retained terminal state')
 req(last and last['controller']=='CLAIMSAFE_V2'and last['gate_sha256']==GATE and dt.datetime.fromisoformat(last['stop_utc'])==STOP and last['next_wave']==st['next_wave'] and last['last_wave']==bound['last_wave']==st['next_wave']-1 and last['totals']==st['totals'] and last['receipt_sha256']==sha(tr),'retained final receipt/log')
 rv=get(tr);req(rv['schema']=='RAM72_CLAIMSAFE_VERIFIED_V2'and rv['gate_sha256']==GATE and rv['status']=='VERIFIED_KNOWN_SCOPE_QUARANTINE_ONLY','retained last receipt scope')
 qqa=get(a.qa);req(qqa['status']=='COMPLETE_FIXED_COHORT_QUARANTINE_ONLY' and qqa['first_wave']==181 and qqa['target_complete']==10000 and qqa['cutoff']==bound['qa_cutoff'] and sum(x['games']for x in qqa['primary_by_budget'].values())==10000,'actual QA cohort')
 l=get(a.lease);req(sha(a.lease)==s['lease_sha']and l['schema']=='SEE_TIMED_ROOT_LEASE_V1' and l['lease_id']==s['lease_id']and l['cpus']==s['cpus']and l['monitor_cpu']==s['monitor_cpu']and l['no_other_jobs_verified']is True and l['training_locked']is True and l['qa_sha']==s['qa_sha']and l['gate_sha']==GATE and l['manifest_sha']==MF and l['source_key_sha']==KEYS and l['source_gid_sha']==GIDS and l['gid_sidecar_sha']==SIDECAR,'external lease pin')
 # Independent all-source coverage against the actual prospective gate (may differ from active V2 gate).
 hold=s['hold'];gp=N/l['prospective_gate_file'];req(gp.resolve().is_relative_to(N)and gp.name==hold['prospective_gate_file'] and sha(gp)==l['prospective_gate_sha']==hold['prospective_gate_sha']==sha(a.watch/'prospective-gate.json'),'prospective gate pin')
 qg=get(a.watch/'prospective-gate.json');req(qg['scope']=='QUARANTINE_ONLY'and qg['quarantine_only']and qg['own_only'],'prospective scope');di=qg['known_all_digests'];dp=(N/di['path']).resolve();req(dp.is_relative_to(N)and sha(dp)==di['sha256']==hold['digest_sha']and di['path']==hold['digest_path'],'digest pin')
 import numpy as np
 arr=np.memmap(dp,dtype='<u8',mode='r');req(len(arr)>0 and np.all(arr[1:]>arr[:-1]),'digest ordering');paths=[bytes.fromhex(x)for x in(P/'eval-only-source-paths.hex').read_text().splitlines()];req(len(paths)==len(set(paths))==hold['source_path_keys']==28132 and all(len(k)==25 for k in paths),'source path inventory');vals=np.array([int.from_bytes(hashlib.sha256(k).digest()[:8],'little')for k in paths],dtype='<u8');ix=np.searchsorted(arr,vals);req(np.all(ix<len(arr))and np.all(arr[ix]==vals),'prospective key coverage')
 sr=a.watch/'gid-sidecar-receipt.json';req(sha(sr)==sha(HOLD/'receipt.json')==hold['gid_sidecar_sha']==SIDECAR,'sidecar receipt');sh=get(sr);ids={int(x)for x in(P/'eval-only-source-game-ids.txt').read_text().splitlines()};req(ids=={x['id']for x in get(P/'manifest.json')['starts']}and len(ids)==hold['source_gid_count']==200 and sh['source_gid_sha']==GIDS and sh['source_manifest_sha']==MF and sh['all_source_gid_count']==200 and sh['v1_held_source_gids_observed']==200,'whole GID scope');rem=HOLD/'v1-removals.jsonl';req(sha(rem)==sh['v1_removals_sha']==hold['v1_removals_sha']and sha(HOLD/'v2-snapshot-removals.jsonl')==sh['v2_snapshot_removals_sha']==hold['v2_snapshot_removals_sha'],'sidecar rows pin');rows=[json.loads(x)for x in rem.open()];req({x['gid']for x in rows if x['mask']&1}==ids and sum(bool(x['mask']&1)for x in rows)==sh['v1_held_source_gid_rows'],'whole GID exclusion coverage')
 t=dt.datetime.fromisoformat(s['start_utc']);req(t>=STOP and dt.datetime.fromisoformat(l['issued_utc'])<=t and (dt.datetime.fromisoformat(l['expires_utc'])-t).total_seconds()>=s['lease_seconds'],'lease validity')
 cpus=set(s['cpus']);req(4<=len(cpus)<=6 and s['monitor_cpu']not in cpus,'CPU selection')
 rs=get(a.run/'setup.json');rr=get(a.run/'receipt.json')
 req(rr['setup_sha']==sha(a.run/'setup.json')and rs['runner_sha']==RUN and rs['base_sha']==BASE and rs['candidate_sha']==CAND and rs['net_sha']==NET and rs['manifest_sha']==MF and rs['lease_id']==s['lease_id']and rs['cpus']==s['cpus']and rs['monitor_cpu']==s['monitor_cpu']and rs['floor_bytes']==s['floor_bytes']and rs['seconds']==s['seconds'],'actual runner setup')
 req(rs['lease_end_monotonic_ns']<s['deadline_ns']and rr['pins_unchanged'] and not rr['surviving_groups']and not rr['forced_groups']and rr['worker_exitcodes']==[0]*len(cpus),'runner cleanup')
 events=[json.loads(x)for x in (a.watch/'monitor.jsonl').open()]
 req(events[0]['event']=='preflight_start'and events[1]['event']=='preflight_end'and events[2]['event']=='runner_start'and events[-1]['event']=='final','monitor sequence')
 req(events[0]['boundary']==s['boundary']and events[0]['hold']==hold and events[0]['subreaper_identity']==s['subreaper_identity']and events[1]['pass_idle']is True,'preflight boundary/subreaper')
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
 final=events[-1];req(final['reason']=='RUNNER_EXIT'and final['runner_returncode']==0 and final['boundary_unchanged']is True and not final['survivors']and not final['unknown_group_members']and not final['forced_signals']and not final['reaped_adopted']and final['issue']is None,'final resource/cleanup')
 resources(final['snapshot']);req(final['snapshot']['monotonic_ns']<s['deadline_ns'],'lease deadline')
 if final['rates']is not None:inspect(final['snapshot'],final['rates'],final['gap_s'],final['streak'])
 else:req(0<=(final['snapshot']['monotonic_ns']-prev['monotonic_ns'])<1e9,'unmeasured final interval')
 req(samples==r['samples']and samples>0,'monitor sample count')
 worker_ids=set()
 for p in a.run.glob('lane-*.jsonl'):
  first=json.loads(next(p.open()));req(first['event']=='worker_start'and first['pid']==first['pgid']and first['cpu']in cpus,'lane group')
  worker_ids.add(first['pid'])
 req(len(worker_ids)==len(cpus)and {anchor['pid']}|worker_ids<={x[0]for x in groups},'worker group receipts')
 # Independently bind this V3 audit output to actual immutable run receipt and every lane file.
 be=get(a.audit_execution);actual_snapshot=dict(run_path=str(a.run.resolve()),setup_sha=sha(a.run/'setup.json'),receipt_sha=sha(a.run/'receipt.json'),ledger_sha={p.name:sha(p)for p in sorted(a.run.glob('lane-*.jsonl'))},receipt_consistent=True)
 req(rr['ledger_sha']==actual_snapshot['ledger_sha'],'actual ledger receipt pin');req(be['schema']=='SEE_TIMED_BOUND_AUDIT_V1' and be['executor_sha']==EXECUTOR and be['audit_sha']==AUD and be['manifest_sha']==MF and be['source_key_sha']==KEYS and be['source_gid_sha']==GIDS and be['run_path']==str(a.run.resolve()) and be['audit_path']==str(a.audit.resolve()) and be['before']==be['after']==actual_snapshot and be['unchanged']is True and be['returncode']==0 and be['primary_valid']is True,'bound V3 execution receipt')
 expected_cmd=['-B',str(P/'timed_audit_v3.py'),'--manifest',str(P/'manifest.json'),'--run',str(a.run.resolve()),'--out',str(a.audit.resolve()),'--source-keys',str(P/'eval-only-source-paths.hex'),'--source-gids',str(P/'eval-only-source-game-ids.txt')];req(be['command'][1:]==expected_cmd and sha(a.audit_execution.with_suffix('.log'))==be['log_sha'],'V3 command/log binding');actual_outputs={n:sha(a.audit/n)for n in ('report.json','eval-only-orbits.hex','salvage-receipt.json','salvage-eval-only-orbits.hex','strict-failure.json')if(a.audit/n).is_file()};req(actual_outputs==be['output_hashes'] and 'strict-failure.json'not in actual_outputs and all(x in actual_outputs for x in ('report.json','eval-only-orbits.hex','salvage-receipt.json','salvage-eval-only-orbits.hex')),'V3 output binding')
 audit=get(a.audit/'report.json');req(audit['status']=='COMPLETE_CLEAN'and audit['primary_valid']is True and audit['attempted_games']==400 and audit['complete_pairs']==200 and not audit['faults']and audit['paired_primary']is not None,'V3 complete primary')
 req(audit['keys_sha']==sha(a.audit/'eval-only-orbits.hex'),'audit key pin')
 allkeys=set((a.audit/'eval-only-orbits.hex').read_text().splitlines());source=set((P/'eval-only-source-paths.hex').read_text().splitlines());req(source<=allkeys and len(allkeys)==audit['eval_only_keys'],'source key union')
 return {'status':'WATCHDOG_AND_V3_CLEAN','scope':'EVAL_ONLY; conditional paired timed cohort, not official Elo; no training clearance','lease_id':s['lease_id'],'watchdog_receipt_sha':sha(a.watch/'receipt.json'),'runner_receipt_sha':sha(a.run/'receipt.json'),'audit_report_sha':sha(a.audit/'report.json'),'audit_execution_sha':sha(a.audit_execution),'prospective_gate_sha':hold['prospective_gate_sha'],'gid_sidecar_sha':SIDECAR,'samples':samples,'max_observed_steal':worst['steal'],'max_observed_iowait':worst['iowait'],'min_sampled_mem_available':min_mem,'min_sampled_disk_free':min_disk,'known_groups':len(groups),'primary_valid':True,'notes':'External root CPU exclusivity/pressure declaration still required; /proc samples not dedicated hardware or proof against all invisible contention.'}
if __name__=='__main__':
 p=argparse.ArgumentParser()
 for k in ('watch','run','audit','audit-execution','qa','lease','out'):p.add_argument('--'+k,type=pathlib.Path,required=True)
 a=p.parse_args();req(not a.out.exists(),'fresh independent verifier output required')
 try:v=verify(a)
 except Exception as x:
  v={'status':'WATCHDOG_OR_AUDIT_INVALID','primary_valid':False,'error':repr(x),'notes':'No Elo or training clearance'}
  with a.out.open('x')as f:json.dump(v,f,indent=2,sort_keys=True);f.write('\n')
  raise
 with a.out.open('x')as f:json.dump(v,f,indent=2,sort_keys=True);f.write('\n')
 print(json.dumps(v))

