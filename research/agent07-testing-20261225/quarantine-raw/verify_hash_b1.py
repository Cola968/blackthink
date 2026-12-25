#!/usr/bin/env python3
"""AG07 independent B1 hash-only verifier; no chess, decompression or source generation."""
import argparse,datetime as dt,hashlib,json,os,pathlib,re,stat,time
P=pathlib.Path
RUN='AG05-V3-DIFF-QUARANTINE-DEVREF-20261225';BATCH='E104_HASH_B1_GEN17_REPORT_JOBS_EMPTY_STDERR'
PLAN_SHA='788987cc7c23be4f42c5d493b38c5d66b127fd5538cef98e8af3dd4a0783425a';BASE_SHA='bdcd10f2e25b0b31b7f299d0adaf3cc877d02e075cd672d599213821680752cd';DELTA_SHA='425d6976230f504dc320d595a564dcbd3a41d2899df06a0dccffa5b96d404d9b'
RUNNER_SHA='ddb77c256f1b00f59e6d5f09c5bebf76f090a11c832b6e8703cf07c9dbf44e5d'
PATHS_SHA='e61d5ccf455686fe3125b826618f9c269cf84b2abf8d8801b445fe989b17664e';HEX=re.compile('[0-9a-f]{64}');EMPTY={f'gen17-night/shard-244535600-2400-40000/worker{i}.stderr'for i in(0,2,4,6)}
PARTIAL={f'gen17-night/{d}/jobs.json'for d in('shard-244535600-2400-40000','shard-244540400-2400-40000','shard-244705280-2400-40000')}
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
def read(f,cap=2**20):
 need(f.is_file()and not f.is_symlink()and f.stat().st_size<=cap,'bounded actual regular input');b=f.read_bytes();return b,json.loads(b,object_pairs_hook=pairs,parse_constant=bad)
def rel(root,path):
 f=P(path);need(type(path)is str and not f.is_absolute()and '..'not in f.parts and f.as_posix()==path,'exact relative path')
 x=root
 for n in f.parts:x=x/n;need(not x.is_symlink(),'symlink '+path)
 need(x.is_file(),'regular path '+path);return x
def stamp(st):return(st.st_dev,st.st_ino,st.st_mode,st.st_size,st.st_mtime_ns,st.st_ctime_ns)
def discover(root):
 jobs={str(p.relative_to(root))for p in (root/'gen17-night').glob('shard-*/jobs.json')};reports={str(p.relative_to(root))for p in (root/'gen17-night').glob('shard-*/REPORT.json')};stderr={str(p.relative_to(root))for p in (root/'gen17-night/shard-244535600-2400-40000').glob('worker*.stderr')}
 need(len(reports)==432 and len(jobs)==435 and stderr==EMPTY and jobs-{str(P(r).parent/'jobs.json')for r in reports}==PARTIAL,'exact fixed B1 namespace');return jobs|reports|stderr
def time_gate(doc,current):
 lo=dt.datetime.fromisoformat(doc['issued_utc']);hi=dt.datetime.fromisoformat(doc['expires_utc']);need(lo.utcoffset()==hi.utcoffset()==dt.timedelta(0)and 0<(hi-lo).total_seconds()<=300 and (not current or lo<=now()<hi),'five minute hash-only lease');return lo,hi
def lease_gate(doc,bindings,source_lease_sha,receipt_sha,current=True):
 lo,hi=time_gate(doc,current)
 expected=dict(schema='AG07_QUARANTINE_HASH_BATCH_TERMINAL_VERIFICATION_LEASE_V1',source_run=RUN,batch_id=BATCH,coordinator='Ram Dotman',exclusive_verify_lease=doc.get('exclusive_verify_lease'),issued_utc=lo.isoformat(),expires_utc=hi.isoformat(),producer_exit=0,no_active_hash_process=True,producer_receipt_sha256=receipt_sha,producer_root_lease_sha256=source_lease_sha,bindings=bindings,exclusive_hash_only=True,no_other_heavy_jobs=True,maximum_cpu_threads=1,actual_replay_authorized=False,source_generation_authorized=False,labels_authorized=False,training_authorized=False,global_historical_clearance=False,pc_off=True,budget_eur=0)
 need(doc==expected and type(doc['exclusive_verify_lease'])is str and doc['exclusive_verify_lease'].startswith('DOT-') and all(type(doc[k])is int for k in ('producer_exit','maximum_cpu_threads','budget_eur'))and all(doc[k]is True for k in ('no_active_hash_process','exclusive_hash_only','no_other_heavy_jobs','pc_off'))and all(doc[k]is False for k in ('actual_replay_authorized','source_generation_authorized','labels_authorized','training_authorized','global_historical_clearance')),'actual independent B1 terminal hash-only lease')
 return hi
def source_lease_gate(doc,bindings):
 lo,hi=time_gate(doc,False);expected=dict(schema='AG05_QUARANTINE_ROOT_HASH_ONLY_LEASE_V1',source_run=RUN,batch_id=BATCH,coordinator='Ram Dotman',lease_id=doc.get('lease_id'),issued_utc=lo.isoformat(),expires_utc=hi.isoformat(),bindings=bindings,exclusive_hash_only=True,no_other_heavy_jobs=True,maximum_cpu_threads=1,maximum_receipt_bytes=2**20,actual_replay_authorized=False,source_generation_authorized=False,labels_authorized=False,training_authorized=False,global_historical_clearance=False,pc_off=True,budget_eur=0)
 need(doc==expected and type(doc['lease_id'])is str and doc['lease_id'].startswith('DOT-')and all(type(doc[k])is int for k in ('maximum_cpu_threads','maximum_receipt_bytes','budget_eur'))and all(doc[k]is True for k in ('exclusive_hash_only','no_other_heavy_jobs','pc_off'))and all(doc[k]is False for k in ('actual_replay_authorized','source_generation_authorized','labels_authorized','training_authorized','global_historical_clearance')),'historical exact producer B1 hash-only lease');return lo,hi
def hash_one(root,ref,expires,initial):
 p=rel(root,ref['path']);need(now()<expires and stamp(p.stat())==initial,'B1 stat or lease drift');fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW)
 with os.fdopen(fd,'rb')as f:
  need(stamp(os.fstat(f.fileno()))==initial,'B1 fd identity drift');h=hashlib.file_digest(f,'sha256').hexdigest();need(stamp(os.fstat(f.fileno()))==initial,'B1 fd changed')
 need(stamp(p.stat())==initial and now()<expires and (ref['expected_sha256']is None or ref['expected_sha256']==h),'B1 independent SHA/identity/lease mismatch');return dict(path=ref['path'],bytes=ref['bytes'],sha256=h,matched_previous_pin=ref['expected_sha256']is not None)
def actual(root,plan,producer_runner,producer_lease,producer_receipt,verification_lease,out):
 raw,pl=read(plan);need(sha(raw)==PLAN_SHA and raw==canon(pl),'exact pinned B1 plan');refs=pl['files'];names=[x['path']for x in refs]
 need(pl['schema']=='AG05_QUARANTINE_HASH_BATCH_PLAN_V1' and pl['source_run']==RUN and pl['batch_id']==BATCH and pl['base_metadata_sha256']==BASE_SHA and pl['role_delta_sha256']==DELTA_SHA and names==sorted(set(names))and set(names)==discover(root) and len(names)==871 and sum(x['bytes']for x in refs)==59568807 and sha(canon(names))==PATHS_SHA==pl['ordered_path_list_sha256'] and {x['path']for x in refs if x['expected_sha256']is None}==PARTIAL,'exact scope and 868 previous pins +3 new partial jobs')
 for x in refs:need(type(x['bytes'])is int and x['bytes']>=0 and type(x['mtime_ns'])is int and (x['expected_sha256']is None or issha(x['expected_sha256'])),'typed plan refs')
 # Runner exact bytes are bound by the actual root historical lease and current verifier lease.
 need(producer_runner.is_file()and not producer_runner.is_symlink()and sha(producer_runner.read_bytes())==RUNNER_SHA,'exact independently reviewed B1 runner')
 bindings=dict(hash_batch_plan_sha256=PLAN_SHA,hash_runner_sha256=RUNNER_SHA,base_metadata_sha256=BASE_SHA,role_delta_sha256=DELTA_SHA)
 lb,l=read(producer_lease);lo,hi=source_lease_gate(l,bindings);rb,r=read(producer_receipt);vb,v=read(verification_lease);expires=lease_gate(v,bindings,sha(lb),sha(rb));need(v['exclusive_verify_lease']!=l['lease_id'],'separate actual exclusive hash verification lease')
 need(set(r)=={'schema','source_run','batch_id','status','bindings','root_lease_sha256','file_count','actual_bytes_hashed','actual_previous_pins_matched','new_actual_hashes','files','files_sha256','started_utc','ended_utc','wall_s','cpu_s','raw_workers_hashed','actual_legal_paths_replayed','source_generation_authorized','labels_authorized','training_authorized','global_historical_clearance'} and rb==canon(r)and r['schema']=='AG05_QUARANTINE_HASH_BATCH_RECEIPT_V1'and r['source_run']==RUN and r['batch_id']==BATCH and r['status']=='HASH_ONLY_REVIEW_PENDING'and r['bindings']==bindings and r['root_lease_sha256']==sha(lb)and type(r['file_count'])is int and r['file_count']==871 and r['actual_bytes_hashed']==59568807 and r['actual_previous_pins_matched']==868 and r['new_actual_hashes']==3 and all(type(r[k])is int for k in ('actual_bytes_hashed','actual_previous_pins_matched','new_actual_hashes'))and all(r[k]is False for k in ('raw_workers_hashed','actual_legal_paths_replayed','source_generation_authorized','labels_authorized','training_authorized','global_historical_clearance'))and lo<=dt.datetime.fromisoformat(r['started_utc'])<=dt.datetime.fromisoformat(r['ended_utc'])<=hi,'exact producer B1 terminal scope/time')
 need(not out.exists()and not out.is_symlink()and out.parent.resolve().is_relative_to(root),'new independent receipt')
 initial={x['path']:stamp(rel(root,x['path']).stat())for x in refs};need(all(stat.S_ISREG(s[2]) and s[3]==x['bytes']and s[4]==x['mtime_ns']for x in refs for s in [initial[x['path']]]),'exact initial B1 metadata')
 start=time.monotonic();rows=[hash_one(root,x,expires,initial[x['path']])for x in refs]
 need(rows==r['files']and sha(canon(rows))==r['files_sha256'] and all(type(x['bytes'])is int and type(x['matched_previous_pin'])is bool for x in r['files'])and set(names)==discover(root)and all(stamp(rel(root,p).stat())==s for p,s in initial.items())and read(producer_receipt)[0]==rb and read(producer_lease)[0]==lb and read(verification_lease)[0]==vb and now()<expires,'exact independent B1 file ledger closure')
 result=dict(schema='AG07_QUARANTINE_HASH_BATCH_INDEPENDENT_V1',agent='AG07',source_run=RUN,batch_id=BATCH,status='HASH_ONLY_INDEPENDENT_VERIFIED_REVIEW_PENDING',bindings=bindings,producer_receipt_sha256=sha(rb),producer_root_lease_sha256=sha(lb),coordinator_terminal_receipt_sha256=sha(vb),exclusive_verification_lease=v['exclusive_verify_lease'],verifier_sha256=sha(P(__file__).read_bytes()),file_count=871,actual_bytes_hashed=59568807,actual_previous_pins_matched=868,new_actual_hashes=3,files_sha256=sha(canon(rows)),independent_exact_file_digest_equality=True,raw_workers_hashed=False,actual_legal_paths_replayed=False,source_generation_authorized=False,labels_authorized=False,training_authorized=False,global_historical_clearance=False,wall_s=time.monotonic()-start)
 b=canon(result);need(len(b)<2**20,'output cap')
 with out.open('xb')as f:f.write(b);f.flush();os.fsync(f.fileno())
 need(out.read_bytes()==b and now()<expires,'terminal receipt readback/current lease');print(sha(b),flush=True)
def main():
 p=argparse.ArgumentParser()
 for k in ('root','plan','producer-runner','producer-lease','producer-receipt','verification-lease','out'):p.add_argument('--'+k,type=P,required=True)
 a=p.parse_args();actual(a.root.resolve(strict=True),a.plan,a.producer_runner,a.producer_lease,a.producer_receipt,a.verification_lease,a.out)
if __name__=='__main__':main()
