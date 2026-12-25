#!/usr/bin/env python3
"""AG07 independent B3 hash-only verifier; no chess, decompression or source generation."""
import argparse,datetime as dt,hashlib,json,os,pathlib,re,stat,time
P=pathlib.Path
RUN='AG05-V3-DIFF-QUARANTINE-DEVREF-20261225';BATCH='E104_HASH_B3_OTHER_BROAD_CANDIDATES'
PLAN_SHA='0e7c86bd67b609bb3af266a79c2cfeffd2362870ad0da418e7de1138e87390e1';BASE_SHA='bdcd10f2e25b0b31b7f299d0adaf3cc877d02e075cd672d599213821680752cd';DELTA_SHA='425d6976230f504dc320d595a564dcbd3a41d2899df06a0dccffa5b96d404d9b'
RUNNER_SHA='a8fa475110cf1bc8d812f06f7213825580406ca5a0ea92ca9694a8ee3498fdb5'
PATHS_SHA='55440cc893e59630c8ea8c8b42e0b93fe7d7ffd3f615cfc1852ee39d1fb2ebb1';HEX=re.compile('[0-9a-f]{64}')
BROAD_PATHS_SHA='a18993bfd6015b083d5d1d25b4728c68ad3ca90273e0d614d66453dd2904205d';DISCOVERY_SHA='4231c4ea1163b9890e287ecbba840a45697de3898967b7e8779a6173635efecc'
COMPOSITION_SHA='6f8f09d3af97bcf493dc328df1e5279ff4cad6b24cff2530c169da94f9b49140';COMPLETE_SHA='14e84baed5799b6bc06f78d60a86418c65fb542d8f91cc202d85cd58e0a8a82c';PARTIAL_SHA='b1555153a58e33089a3fd47010552f17cbb95711c2506fd3a33508c3a588af8f'
FLOOR='day25-expansion/agent05-quarantine-remaining-scopes/OTHER-SCOPES-METADATA.json';FLOOR_SHA='ae8cfd6ed843a938ea370f03d6103e3b5786c6ef403e2339c9c7fa2306211ee4'
OWN='day25-expansion/agent05-v3-diff-quarantine-raw'
BATCH_PINS=[('E105-B1','b095bdd398ecef591eb1f7721d9b3b0abbbb653abe4e935ecf856b0d33435c3a','b3e86053f36888ef22cc62c0bc3303bc917298044040dce3c7f37331478d4231','86e0aaba6ef53525917aa6e459e8f56974163236e828966141d32c99ce0fd8e0',871,59568807,868,3),('E107-B2','5d4bf45944ca6907514cb12a81ccf69c0f31718db2763ba48ef2334e5f6d25bb','2a6176dcaf171f0800e7ef864f112d6b587b09119cb37b5225e39f1957e2f23f','016b4e42a3c5650619dd268694efd3ecbbf35b762f8c83e8d9c546d15636832c',3630,1123844607,3606,24)]
canon=lambda x:json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=True,allow_nan=False).encode()+b'\n'
sha=lambda b:hashlib.sha256(b).hexdigest()
now=lambda:dt.datetime.now(dt.timezone.utc)
def need(ok,msg):
 if not ok:raise ValueError(msg)
def issha(x):return type(x)is str and HEX.fullmatch(x)is not None
def pairs(xs):
 d={}
 for k,v in xs:need(k not in d,'duplicate JSON field '+k);d[k]=v
 return d
def bad(x):raise ValueError('invalid JSON '+x)
def read(f,cap=2*2**20):
 need(f.is_file()and not f.is_symlink()and f.stat().st_size<=cap,'bounded actual regular input');b=f.read_bytes();return b,json.loads(b,object_pairs_hook=pairs,parse_constant=bad)
def rel(root,path):
 f=P(path);need(type(path)is str and not f.is_absolute()and '..'not in f.parts and f.as_posix()==path,'exact relative path')
 x=root
 for n in f.parts:x=x/n;need(not x.is_symlink(),'symlink '+path)
 need(x.is_file(),'regular path '+path);return x
def stamp(st):return(st.st_dev,st.st_ino,st.st_mode,st.st_size,st.st_mtime_ns,st.st_ctime_ns)
def prior_scope(root,folder):
 def load(name,h,cap=2*2**20):
  b,x=read(folder/name,cap);need(sha(b)==h and b==canon(x),'exact prior composition/hash receipt '+name);return x
 c=load('GEN17-COMPLETE-SCOPE.json',COMPLETE_SHA);p=load('GEN17-PARTIAL-SCOPE.json',PARTIAL_SHA);co=load('GEN17-SCOPE-HASH-COMPOSITION.json',COMPOSITION_SHA)
 need(c['schema']=='AG04_GEN17_WHOLEPATH_SCOPE_V1' and c['scope']=='gen17-night/shard-*' and c['historical_clearance']is False and c['counts']==dict(shards=432,worker_files=3174,attempts=528440,complete=184819)and len(c['files'])==4470 and p['schema']=='AG04_GEN17_PARTIAL_WHOLEPATH_SCOPE_V1'and len(p['files'])==27 and len(p['nonpath_files'])==4 and p['planned_attempts_are_not_actual_attempts']is True and p['unknown_historical_gaps_retained']is True and p['global_historical_clearance']is False,'prior scopes exact kinds and no history claim')
 need(co['complete_manifest_sha256']==COMPLETE_SHA and co['partial_manifest_sha256']==PARTIAL_SHA and co['all_4501_scoped_hashes_independently_verified']is True and co['actual_manifest_replay_executed']is False and co['global_historical_clearance']is False,'prior scoped byte composition only')
 actual={}
 for name,ph,ih,fh,n,b,old,new in BATCH_PINS:
  a=load(name+'-ACTUAL.json',ph);i=load(name+'-AG07-ACTUAL.json',ih)
  need(i['producer_receipt_sha256']==ph and i['independent_exact_file_digest_equality']is True and i['files_sha256']==a['files_sha256']==fh==sha(canon(a['files'])) and (i['file_count'],i['actual_bytes_hashed'],i['actual_previous_pins_matched'],i['new_actual_hashes'])==(n,b,old,new) and all(i[k]is False for k in ('actual_legal_paths_replayed','source_generation_authorized','labels_authorized','training_authorized','global_historical_clearance')),'actual B1/B2 prior independent bytes equality')
  for x in a['files']:
   name=x['path'];need(name not in actual,'prior hash batch paths overlap');actual[name]={k:x[k]for k in ('path','sha256','bytes')}
 declared=c['files']+p['files']+p['nonpath_files'];need(len(declared)==4501 and len(actual)==4501 and {x['path']:x for x in declared}==actual and sum(x['bytes']for x in declared)==1183413414,'exact previous scoped file ledger')
 return set(actual)

def discover(root,done):
 # Recompute broad candidate names via metadata-only independent discovery, no producer imports.
 b,f=read(rel(root,FLOOR));need(sha(b)==FLOOR_SHA,'exact prior floor');paths={z['path']for s in f['scopes'].values()for z in s['files']}|set(done)
 for dirname in ('gen17-night','gen17-gpu-prep','gen17-quality','gen17-recovery','day25-expansion','compute-coordinator-20261225','bt-feature-audit','blackthink-audit'):
  for f in (root/dirname).rglob('*'):
   if not f.is_file():continue
   name=str(f.relative_to(root));n=f.name.lower();ext=f.suffix
   if name.startswith(OWN+'/'):continue
   hard=(n.endswith('.pgn')or n.endswith('games.tsv')or n.endswith('moves.tsv')or n=='openings.tsv'or ('openings'in n and ext=='.jsonl')or n in ('games-complete.jsonl','complete-games.jsonl')or ('worker'in n and ext=='.jsonl')or('/gworker'in name and n=='raw.jsonl')or('shard-'in name and n=='jobs.json')or any(name.startswith('day25-expansion/'+d+'/')and n.startswith('raw-')for d in ('agent05-fresh-source-small','agent05-v3-normal','agent05-v3-special')))
   if hard or n in ('raw.jsonl','jobs.jsonl','jobs.json','holdout.jsonl')or ext.lower()=='.epd'or('game'in n and ext in('.jsonl','.tsv','.json'))or('opening'in n and ext in('.jsonl','.tsv','.json')):paths.add(name)
 for dirname in ('gen17-night','day25-expansion'):
  for pattern in ('*worker*.jsonl','games-complete.jsonl','COMPLETE-GAMES.jsonl'):
   for f in (root/dirname).rglob(pattern):paths.add(str(f.relative_to(root)))
 for folder in root.iterdir():
  if not folder.is_dir()or not folder.name.startswith(('blackthink','gen17','kaggle','bt-feature','compute-coord','day25')):continue
  for f in folder.rglob('*'):
   if not f.is_file():continue
   name=str(f.relative_to(root));n=f.name.lower();ext=f.suffix.lower()
   if name in paths or name.startswith((OWN+'/','day25-expansion/agent05-quarantine-outer-inventory/','day25-expansion/agent05-quarantine-remaining-scopes/','day25-expansion/agent05-differential-quarantine-prereg/')):continue
   if name.startswith('gen17-night/shard-'):
    if n in ('retained.jsonl','excluded.jsonl'):paths.add(name)
    continue
   if ext in ('.zip','.gz','.tgz','.tar','.7z','.xz','.zst','.btd','.epd','.pgn','.u64')or (ext in('.json','.jsonl','.tsv','.txt','.csv')and any(k in n for k in ('fen','moves','positions','keys','holdout','path','openings','raw','games','sample'))):paths.add(name)
 for f in root.glob('*.zip'):
  if f.name.startswith(('GEN17','blackthink-')):paths.add(f.name)
 need(len(paths)==8869 and sha(canon(sorted(paths)))==BROAD_PATHS_SHA,'actual exact broader discovery no path omission or drift');return paths-done
def time_gate(doc,current):
 lo=dt.datetime.fromisoformat(doc['issued_utc']);hi=dt.datetime.fromisoformat(doc['expires_utc']);need(lo.utcoffset()==hi.utcoffset()==dt.timedelta(0)and 0<(hi-lo).total_seconds()<=600 and (not current or lo<=now()<hi),'ten minute hash-only lease');return lo,hi
def lease_gate(doc,bindings,source_lease_sha,receipt_sha,current=True):
 lo,hi=time_gate(doc,current)
 expected=dict(schema='AG07_QUARANTINE_HASH_BATCH_TERMINAL_VERIFICATION_LEASE_V1',source_run=RUN,batch_id=BATCH,coordinator='Ram Dotman',exclusive_verify_lease=doc.get('exclusive_verify_lease'),issued_utc=lo.isoformat(),expires_utc=hi.isoformat(),producer_exit=0,no_active_hash_process=True,producer_receipt_sha256=receipt_sha,producer_root_lease_sha256=source_lease_sha,bindings=bindings,exclusive_hash_only=True,no_other_heavy_jobs=True,maximum_cpu_threads=1,actual_replay_authorized=False,source_generation_authorized=False,labels_authorized=False,training_authorized=False,global_historical_clearance=False,pc_off=True,budget_eur=0)
 need(doc==expected and type(doc['exclusive_verify_lease'])is str and doc['exclusive_verify_lease'].startswith('DOT-') and all(type(doc[k])is int for k in ('producer_exit','maximum_cpu_threads','budget_eur'))and all(doc[k]is True for k in ('no_active_hash_process','exclusive_hash_only','no_other_heavy_jobs','pc_off'))and all(doc[k]is False for k in ('actual_replay_authorized','source_generation_authorized','labels_authorized','training_authorized','global_historical_clearance')),'actual independent B3 terminal hash-only lease')
 return hi
def source_lease_gate(doc,bindings):
 lo,hi=time_gate(doc,False);expected=dict(schema='AG05_QUARANTINE_ROOT_HASH_ONLY_LEASE_V1',source_run=RUN,batch_id=BATCH,coordinator='Ram Dotman',lease_id=doc.get('lease_id'),issued_utc=lo.isoformat(),expires_utc=hi.isoformat(),bindings=bindings,exclusive_hash_only=True,no_other_heavy_jobs=True,maximum_cpu_threads=1,maximum_receipt_bytes=2*2**20,actual_replay_authorized=False,source_generation_authorized=False,labels_authorized=False,training_authorized=False,global_historical_clearance=False,pc_off=True,budget_eur=0)
 need(doc==expected and type(doc['lease_id'])is str and doc['lease_id'].startswith('DOT-')and all(type(doc[k])is int for k in ('maximum_cpu_threads','maximum_receipt_bytes','budget_eur'))and all(doc[k]is True for k in ('exclusive_hash_only','no_other_heavy_jobs','pc_off'))and all(doc[k]is False for k in ('actual_replay_authorized','source_generation_authorized','labels_authorized','training_authorized','global_historical_clearance')),'historical exact producer B3 hash-only lease');return lo,hi
def hash_one(root,ref,expires,initial):
 p=rel(root,ref['path']);need(now()<expires and stamp(p.stat())==initial,'B3 stat or lease drift');fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW)
 with os.fdopen(fd,'rb')as f:
  need(stamp(os.fstat(f.fileno()))==initial,'B3 fd identity drift');h=hashlib.file_digest(f,'sha256').hexdigest();need(stamp(os.fstat(f.fileno()))==initial,'B3 fd changed')
 need(stamp(p.stat())==initial and now()<expires and (ref['expected_sha256']is None or ref['expected_sha256']==h),'B3 independent SHA/identity/lease mismatch');return dict(path=ref['path'],bytes=ref['bytes'],sha256=h,matched_previous_pin=ref['expected_sha256']is not None)
def actual(root,plan,producer_runner,producer_lease,producer_receipt,verification_lease,out):
 raw,pl=read(plan);need(sha(raw)==PLAN_SHA and raw==canon(pl),'exact pinned B3 plan');refs=pl['files'];names=[x['path']for x in refs];done=prior_scope(root,plan.parent)
 need(pl['schema']=='AG05_QUARANTINE_HASH_BATCH_PLAN_V1'and pl['source_run']==RUN and pl['batch_id']==BATCH and pl['base_metadata_sha256']==BASE_SHA and pl['role_delta_sha256']==DELTA_SHA and pl['broad_candidate_paths_sha256']==BROAD_PATHS_SHA and pl['discovery_code_sha256']==DISCOVERY_SHA and pl['gen17_scope_hash_composition_sha256']==COMPOSITION_SHA and pl['complete_scope_manifest_sha256']==COMPLETE_SHA and pl['partial_scope_manifest_sha256']==PARTIAL_SHA and names==sorted(set(names))and set(names)==discover(root,done)and len(names)==4368 and sum(x['bytes']for x in refs)==5369375955 and sha(canon(names))==PATHS_SHA==pl['ordered_path_list_sha256'] and sum(x['expected_sha256']is not None for x in refs)==1044,'exact B3 scope and 1044 prior pins +3324 new')
 for x in refs:need(all(type(x[k])is int for k in ('dev','inode','mode','bytes','mtime_ns','ctime_ns'))and x['bytes']>=0 and (x['expected_sha256']is None or issha(x['expected_sha256'])),'typed B3 plan refs')
 need(producer_runner.is_file()and not producer_runner.is_symlink()and sha(producer_runner.read_bytes())==RUNNER_SHA,'exact independently reviewed B3 runner')
 bindings=dict(hash_batch_plan_sha256=PLAN_SHA,hash_runner_sha256=RUNNER_SHA,base_metadata_sha256=BASE_SHA,role_delta_sha256=DELTA_SHA,broad_candidate_paths_sha256=BROAD_PATHS_SHA,discovery_code_sha256=DISCOVERY_SHA,gen17_scope_hash_composition_sha256=COMPOSITION_SHA,complete_scope_manifest_sha256=COMPLETE_SHA,partial_scope_manifest_sha256=PARTIAL_SHA)
 lb,l=read(producer_lease);lo,hi=source_lease_gate(l,bindings);rb,r=read(producer_receipt);vb,v=read(verification_lease);expires=lease_gate(v,bindings,sha(lb),sha(rb));need(v['exclusive_verify_lease']!=l['lease_id'],'separate actual exclusive hash verification lease')
 need(set(r)=={'schema','source_run','batch_id','status','bindings','root_lease_sha256','file_count','actual_bytes_hashed','actual_previous_pins_matched','new_actual_hashes','files','files_sha256','started_utc','ended_utc','wall_s','cpu_s','raw_workers_hashed','archive_members_decompressed','all_prior_coverage_complete','all_broad_candidate_bytes_hashed','actual_legal_paths_replayed','source_generation_authorized','labels_authorized','training_authorized','global_historical_clearance'} and rb==canon(r)and r['schema']=='AG05_QUARANTINE_HASH_BATCH_RECEIPT_V1'and r['source_run']==RUN and r['batch_id']==BATCH and r['status']=='HASH_ONLY_REVIEW_PENDING'and r['bindings']==bindings and r['root_lease_sha256']==sha(lb)and type(r['file_count'])is int and r['file_count']==4368 and r['actual_bytes_hashed']==5369375955 and r['actual_previous_pins_matched']==1044 and r['new_actual_hashes']==3324 and all(type(r[k])is int for k in ('actual_bytes_hashed','actual_previous_pins_matched','new_actual_hashes'))and r['raw_workers_hashed']is True and r['archive_members_decompressed']is False and r['all_prior_coverage_complete']is False and r['all_broad_candidate_bytes_hashed']is True and all(r[k]is False for k in ('actual_legal_paths_replayed','source_generation_authorized','labels_authorized','training_authorized','global_historical_clearance'))and lo<=dt.datetime.fromisoformat(r['started_utc'])<=dt.datetime.fromisoformat(r['ended_utc'])<=hi,'exact producer B3 terminal scope/time')
 need(not out.exists()and not out.is_symlink()and out.parent.resolve().is_relative_to(root),'new independent receipt')
 initial={x['path']:stamp(rel(root,x['path']).stat())for x in refs};need(all(stat.S_ISREG(s[2])and s==(x['dev'],x['inode'],x['mode'],x['bytes'],x['mtime_ns'],x['ctime_ns'])for x in refs for s in [initial[x['path']]]),'exact initial B3 metadata')
 start=time.monotonic();rows=[hash_one(root,x,expires,initial[x['path']])for x in refs]
 need(rows==r['files']and sha(canon(rows))==r['files_sha256'] and all(type(x['bytes'])is int and type(x['matched_previous_pin'])is bool for x in r['files'])and set(names)==discover(root,done)and all(stamp(rel(root,p).stat())==s for p,s in initial.items())and read(producer_receipt)[0]==rb and read(producer_lease)[0]==lb and read(verification_lease)[0]==vb and now()<expires,'exact independent B3 file ledger closure')
 result=dict(schema='AG07_QUARANTINE_HASH_BATCH_INDEPENDENT_V1',agent='AG07',source_run=RUN,batch_id=BATCH,status='HASH_ONLY_INDEPENDENT_VERIFIED_REVIEW_PENDING',bindings=bindings,producer_receipt_sha256=sha(rb),producer_root_lease_sha256=sha(lb),coordinator_terminal_receipt_sha256=sha(vb),exclusive_verification_lease=v['exclusive_verify_lease'],verifier_sha256=sha(P(__file__).read_bytes()),file_count=4368,actual_bytes_hashed=5369375955,actual_previous_pins_matched=1044,new_actual_hashes=3324,files_sha256=sha(canon(rows)),independent_exact_file_digest_equality=True,raw_workers_hashed=True,archive_members_decompressed=False,all_prior_coverage_complete=False,all_broad_candidate_bytes_hashed=True,actual_legal_paths_replayed=False,source_generation_authorized=False,labels_authorized=False,training_authorized=False,global_historical_clearance=False,wall_s=time.monotonic()-start)
 b=canon(result);need(len(b)<2**20,'output cap')
 with out.open('xb')as f:f.write(b);f.flush();os.fsync(f.fileno())
 need(out.read_bytes()==b and now()<expires,'terminal receipt readback/current lease');print(sha(b),flush=True)
def main():
 p=argparse.ArgumentParser()
 for k in ('root','plan','producer-runner','producer-lease','producer-receipt','verification-lease','out'):p.add_argument('--'+k,type=P,required=True)
 a=p.parse_args();actual(a.root.resolve(strict=True),a.plan,a.producer_runner,a.producer_lease,a.producer_receipt,a.verification_lease,a.out)
if __name__=='__main__':main()
