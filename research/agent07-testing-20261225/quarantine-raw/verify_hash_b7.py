#!/usr/bin/env python3
"""AG07 independent B7 hash-only verifier; no chess, decompression or source generation."""
import argparse,datetime as dt,hashlib,json,os,pathlib,re,stat,time
P=pathlib.Path
RUN='AG05-V3-DIFF-QUARANTINE-DEVREF-20261225';BATCH='E104_HASH_B7_DIRECT_COHORT_REFS'
PLAN_SHA='b65a02aa31ac919f4ea2153483debf3e079f46f0c7d8783ca288c6625ddd855c'
RUNNER_SHA='fae0ce4c9a02e67a23c2c7a12ef186f4425162c2abfdf85140c8f1569c43818e'
PATHS_SHA='f506169e21d1ce483868b18fc1d0487c82f8a8e484754181366b67f57b5db400';HEX=re.compile('[0-9a-f]{64}')
B4_PLAN_SHA='b0188f2a22ba75f1d5ed229048f09cd73b03f37c725931e676a897aa89e92b4a';B4_PROD_SHA='c6e7bc6e011007531ece0e22607f23d1487adc621ba27d73a2f2b6691569168a';B4_IND_SHA='8ace7c1f5734fd3899bb056a59df266787e825a658a293747be6f4da298b6980';B4_FILES_SHA='03b12a9ad2347882dc012bd3526ee13115a4693fda2a4d4e4f148edb880fcdfc'
B5_PLAN_SHA='1bc897f02f3bb30b1c16445794a1636288f2e6875cce1c94f04be2053f41d8fe';B5_PROD_SHA='1b6bc6e4b7c778f90050691c80f5df01891976e06a73b234c271fd06b9844e10';B5_IND_SHA='339cd764d45a6f1efc14f1acd73756c7b981cda80e9c2e4331eeca86134c0ac2';B5_FILES_SHA='05b920add31d84a35f57822b2fdefa49fa0e9c3b5e07d0e4167392285962cb3a'
B6_PLAN_SHA='e9fb1836384aeab9a99ec58267a1bcad1c3ed8a4076794ddcb2f39af42a53f65';B6_PROD_SHA='8c2174047c884e5a256d2e5524ea6c53634a0e5048389731feda18589231637a';B6_IND_SHA='d8493695c7089282edd386aa1ed86bad614e07d41415796eebb16799c9ab54ab';B6_FILES_SHA='4e24a0d1e3e99975841e5d0c5fbfde05295025d8f33a79364da350988d51c686'
INTEGRATED_SHA='369da42574df712f3f0106a1a01dfb87f7460c8840e6d6fccf6374a4c8c44b09';INTEGRATED_FILES_SHA='72f7f542f30726f8656fb3944071a529e0780dc1db13992ae7096d9819e5a8ca';B4_ROLE_SHA='d754be485c12a0a02bf1ba5a746d3db4bc674a65c72bcc582b4b64c7ac18a8f5'
COMPOSITION_SHA='f53c84f82b5f3ccd4807643dedb222b8bc1ae52608946da2e00fb787759ebdf5';ORIGINAL_FILES_SHA='d59cafcd8154107580dcd21131cdd99ad60a5630b4abd1ca09f93f3faa1869a9'

OWN='day25-expansion/agent05-v3-diff-quarantine-raw'
BATCH_PINS=[('E105-B1','b095bdd398ecef591eb1f7721d9b3b0abbbb653abe4e935ecf856b0d33435c3a','b3e86053f36888ef22cc62c0bc3303bc917298044040dce3c7f37331478d4231','86e0aaba6ef53525917aa6e459e8f56974163236e828966141d32c99ce0fd8e0',871,59568807,868,3),('E107-B2','5d4bf45944ca6907514cb12a81ccf69c0f31718db2763ba48ef2334e5f6d25bb','2a6176dcaf171f0800e7ef864f112d6b587b09119cb37b5225e39f1957e2f23f','016b4e42a3c5650619dd268694efd3ecbbf35b762f8c83e8d9c546d15636832c',3630,1123844607,3606,24),('E108-B3','6da09b07d40abcba58496bca9d9e3ef027a805320c2155f219ef2926c282a830','4887a2888732fb176ab2c028d1a86e4eb92f4178d461dc5776f0fc25468f9b65','0836b9dfc0da9fd77015263310ff11eb442766be7777b01e21fae7ed4916df82',4368,5369375955,1044,3324)]
canon=lambda x:json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=True,allow_nan=False).encode()+b'\n'
EXPECTED_BYTES=132272191;EXPECTED_METADATA_BYTES=80452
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
def parse(b):return json.loads(b,object_pairs_hook=pairs,parse_constant=bad)
def read(f,cap=2*2**20):
 need(f.is_file()and not f.is_symlink()and f.stat().st_size<=cap,'bounded actual regular input');b=f.read_bytes();return b,parse(b)
def rel(root,path):
 f=P(path);need(type(path)is str and not f.is_absolute()and '..'not in f.parts and f.as_posix()==path,'exact relative path')
 x=root
 for n in f.parts:x=x/n;need(not x.is_symlink(),'symlink '+path)
 need(x.is_file(),'regular path '+path);return x
def stamp(st):return(st.st_dev,st.st_ino,st.st_mode,st.st_size,st.st_mtime_ns,st.st_ctime_ns)
def prior_scope(folder):
 def load(name,h,cap=8*2**20):
  b,x=read(folder/name,cap);need(sha(b)==h and b==canon(x),'exact prior composition/hash receipt '+name);return x
 integ=load('OUTER-B1-B5-INTEGRATED-LEDGER.json',INTEGRATED_SHA);need(integ['schema']=='AG05_OUTER_B1_B5_INTEGRATED_HASH_ROLE_LEDGER_V1' and integ['all_scoped_b1_b5_byte_digests_independently_verified']is True and integ['files_sha256']==INTEGRATED_FILES_SHA==sha(canon(integ['files'])) and integ['actual_independent_byte_verified_count']==11514,'exact B1-B5 bytes')
 known={}
 for name,ph,ih,fh,n,b,old,new in BATCH_PINS:
  a=load(name+'-ACTUAL.json',ph);i=load(name+'-AG07-ACTUAL.json',ih);need(i['producer_receipt_sha256']==ph and i['independent_exact_file_digest_equality']is True and i['files_sha256']==a['files_sha256']==fh==sha(canon(a['files'])) and (i['file_count'],i['actual_bytes_hashed'],i['actual_previous_pins_matched'],i['new_actual_hashes'])==(n,b,old,new),'prior actual independent equality')
  for x in a['files']:name=x['path'];need(name not in known,'prior batches overlap');known[name]={k:x[k]for k in ('path','sha256','bytes')}
 for batch,ph,ih,fh,n,b,old,new in [('E109-B4',B4_PROD_SHA,B4_IND_SHA,B4_FILES_SHA,261,380134854,13,248),('E110-B5',B5_PROD_SHA,B5_IND_SHA,B5_FILES_SHA,2384,20143653,2096,288),('E111-B6',B6_PROD_SHA,B6_IND_SHA,B6_FILES_SHA,11,13009340,11,0)]:
  a=load(batch+'-ACTUAL.json',ph);i=load(batch+'-AG07-ACTUAL.json',ih);need(i['producer_receipt_sha256']==ph and i['independent_exact_file_digest_equality']is True and i['files_sha256']==a['files_sha256']==fh==sha(canon(a['files']))and(i['file_count'],i['actual_bytes_hashed'],i['actual_previous_pins_matched'],i['new_actual_hashes'])==(n,b,old,new),'actual B4/B5/B6 independent equality')
  if batch=='E111-B6':need(len(known)==11514 and {x['path']:{k:x[k]for k in ('path','sha256','bytes')}for x in integ['files']}==known,'exact integrated B1-B5 file ledger')
  for x in a['files']:name=x['path'];need(name not in known,'prior batches overlap');known[name]={k:x[k]for k in ('path','sha256','bytes')}
 need(len(known)==11525,'exact prior B1-B6 file ledger');role=load('B4-REVIEW-97-ROLE-DRAFT.json',B4_ROLE_SHA)
 return known,set(role['cohort_explicit_ref_gaps'])

def discover(root,plan,known):
 # Independently enumerate every declared direct metadata path, not just supplied B7 row refs.
 metadata={};selected={};aliases=0
 for x in plan['files']:
  name=x['path'];need(name not in known,'B7 overlap')
  if x['original_verified_expected_alias']is not None:
   a=x['original_verified_expected_alias'];need(a['path']in known and known[a['path']]['sha256']==a['sha256']==x['expected_sha256'] and known[a['path']]['bytes']==a['bytes']==x['bytes'],'exact expected existing identity copy');aliases+=1
  for e in x['cohort_metadata_refs']:
   need(e['path']in known and known[e['path']]['sha256']==e['sha256']and known[e['path']]['bytes']==e['bytes'],'actual independently hashed cohort metadata reference');metadata[e['path']]=e
 need(len(metadata)==37 and sum(e['bytes']for e in metadata.values())==EXPECTED_METADATA_BYTES and aliases==36,'exact cohort metadata and identity-copy counts')
 for name,e in metadata.items():
  f=rel(root,name);b=f.read_bytes();need(len(b)==e['bytes']and sha(b)==e['sha256'],'exact cohort metadata bytes');m=parse(b);rr=m['raw']+[m['games'],m['producer_report'],m['rows']]
  for k in rr:
   p=str(P(name).parent/k['file']);need(not P(k['file']).is_absolute()and '..'not in P(k['file']).parts and issha(k['sha256']),'exact typed cohort direct path')
   if p in known:need(known[p]['sha256']==k['sha256'],'prior cohort cited SHA mismatch')
   else:need(selected.setdefault(p,k['sha256'])==k['sha256'],'conflicting cohort direct ref')
 need(len(selected)==37 and selected=={x['path']:x['expected_sha256']for x in plan['files']},'exact independent all direct cohort gaps')
 return set(selected)
def time_gate(doc,current):
 lo=dt.datetime.fromisoformat(doc['issued_utc']);hi=dt.datetime.fromisoformat(doc['expires_utc']);need(lo.utcoffset()==hi.utcoffset()==dt.timedelta(0)and 0<(hi-lo).total_seconds()<=300 and (not current or lo<=now()<hi),'five minute hash-only lease');return lo,hi
def lease_gate(doc,bindings,source_lease_sha,receipt_sha,current=True):
 lo,hi=time_gate(doc,current)
 expected=dict(schema='AG07_QUARANTINE_HASH_BATCH_TERMINAL_VERIFICATION_LEASE_V1',source_run=RUN,batch_id=BATCH,coordinator='Ram Dotman',exclusive_verify_lease=doc.get('exclusive_verify_lease'),issued_utc=lo.isoformat(),expires_utc=hi.isoformat(),producer_exit=0,no_active_hash_process=True,producer_receipt_sha256=receipt_sha,producer_root_lease_sha256=source_lease_sha,bindings=bindings,exclusive_hash_only=True,no_other_heavy_jobs=True,maximum_cpu_threads=1,actual_replay_authorized=False,source_generation_authorized=False,labels_authorized=False,training_authorized=False,global_historical_clearance=False,pc_off=True,budget_eur=0)
 need(doc==expected and type(doc['exclusive_verify_lease'])is str and doc['exclusive_verify_lease'].startswith('DOT-') and all(type(doc[k])is int for k in ('producer_exit','maximum_cpu_threads','budget_eur'))and all(doc[k]is True for k in ('no_active_hash_process','exclusive_hash_only','no_other_heavy_jobs','pc_off'))and all(doc[k]is False for k in ('actual_replay_authorized','source_generation_authorized','labels_authorized','training_authorized','global_historical_clearance')),'actual independent B7 terminal hash-only lease')
 return hi
def source_lease_gate(doc,bindings):
 lo,hi=time_gate(doc,False);expected=dict(schema='AG05_QUARANTINE_ROOT_HASH_ONLY_LEASE_V1',source_run=RUN,batch_id=BATCH,coordinator='Ram Dotman',lease_id=doc.get('lease_id'),issued_utc=lo.isoformat(),expires_utc=hi.isoformat(),bindings=bindings,exclusive_hash_only=True,no_other_heavy_jobs=True,maximum_cpu_threads=1,maximum_receipt_bytes=2**20,actual_replay_authorized=False,source_generation_authorized=False,labels_authorized=False,training_authorized=False,global_historical_clearance=False,pc_off=True,budget_eur=0)
 need(doc==expected and type(doc['lease_id'])is str and doc['lease_id'].startswith('DOT-')and all(type(doc[k])is int for k in ('maximum_cpu_threads','maximum_receipt_bytes','budget_eur'))and all(doc[k]is True for k in ('exclusive_hash_only','no_other_heavy_jobs','pc_off'))and all(doc[k]is False for k in ('actual_replay_authorized','source_generation_authorized','labels_authorized','training_authorized','global_historical_clearance')),'historical exact producer B7 hash-only lease');return lo,hi
def hash_one(root,ref,expires,initial):
 p=rel(root,ref['path']);need(now()<expires and stamp(p.stat())==initial,'B7 stat or lease drift');fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW)
 with os.fdopen(fd,'rb')as f:
  need(stamp(os.fstat(f.fileno()))==initial,'B7 fd identity drift');h=hashlib.file_digest(f,'sha256').hexdigest();need(stamp(os.fstat(f.fileno()))==initial,'B7 fd changed')
 need(stamp(p.stat())==initial and now()<expires and (ref['expected_sha256']is None or ref['expected_sha256']==h),'B7 independent SHA/identity/lease mismatch');return dict(path=ref['path'],bytes=ref['bytes'],sha256=h,matched_previous_pin=ref['expected_sha256']is not None)
def actual(root,plan,producer_runner,producer_lease,producer_receipt,verification_lease,out):
 raw,pl=read(plan);need(sha(raw)==PLAN_SHA and raw==canon(pl),'exact pinned B7 plan');refs=pl['files'];names=[x['path']for x in refs];done,expected=prior_scope(plan.parent)
 need(pl['schema']=='AG05_QUARANTINE_HASH_BATCH_PLAN_V1'and pl['source_run']==RUN and pl['batch_id']==BATCH and pl['b1_b5_integrated_ledger_sha256']==INTEGRATED_SHA and pl['b1_b5_files_sha256']==INTEGRATED_FILES_SHA and pl['b4_role_97_draft_sha256']==B4_ROLE_SHA and pl['b6_plan_sha256']==B6_PLAN_SHA and names==sorted(set(names))and set(names)==discover(root,pl,done)==expected and not(set(names)&set(done))and len(names)==37 and sum(x['bytes']for x in refs)==EXPECTED_BYTES and sha(canon(names))==PATHS_SHA==pl['ordered_path_list_sha256'] and sum(x['expected_sha256']is not None for x in refs)==37,'exact B7 scope and37 prior pins')
 roles={}
 for x in refs:
  need(all(type(x[k])is int for k in ('dev','inode','mode','bytes','mtime_ns','ctime_ns'))and x['bytes']>=0 and issha(x['expected_sha256'])and x['proposed_role']in ('PREFIX_PROOF_REQUIRED','SUPPORT_METADATA'),'typed B7 planned linkage refs');roles[x['proposed_role']]=roles.get(x['proposed_role'],0)+1
 need(roles=={'PREFIX_PROOF_REQUIRED':36,'SUPPORT_METADATA':1},'exact B7 proposed role counts')
 need(producer_runner.is_file()and not producer_runner.is_symlink()and sha(producer_runner.read_bytes())==RUNNER_SHA,'exact independently reviewed B7 runner')
 bindings=dict(hash_batch_plan_sha256=PLAN_SHA,hash_runner_sha256=RUNNER_SHA,b1_b5_integrated_ledger_sha256=INTEGRATED_SHA,b1_b5_files_sha256=INTEGRATED_FILES_SHA,b4_role_97_draft_sha256=B4_ROLE_SHA,b6_plan_sha256=B6_PLAN_SHA,b6_producer_receipt_sha256=B6_PROD_SHA,b6_independent_receipt_sha256=B6_IND_SHA)
 lb,l=read(producer_lease);lo,hi=source_lease_gate(l,bindings);rb,r=read(producer_receipt);vb,v=read(verification_lease);expires=lease_gate(v,bindings,sha(lb),sha(rb));need(v['exclusive_verify_lease']!=l['lease_id'],'separate actual exclusive hash verification lease')
 need(set(r)=={'schema','source_run','batch_id','status','bindings','root_lease_sha256','file_count','actual_bytes_hashed','actual_previous_pins_matched','new_actual_hashes','files','files_sha256','started_utc','ended_utc','wall_s','cpu_s','raw_workers_hashed','archive_members_decompressed','all_prior_coverage_complete','actual_retained_copy_digest_equality','no_alias_dedupe_authorized','actual_legal_paths_replayed','source_generation_authorized','labels_authorized','training_authorized','global_historical_clearance'} and rb==canon(r)and r['schema']=='AG05_QUARANTINE_HASH_BATCH_RECEIPT_V1'and r['source_run']==RUN and r['batch_id']==BATCH and r['status']=='HASH_ONLY_REVIEW_PENDING'and r['bindings']==bindings and r['root_lease_sha256']==sha(lb)and type(r['file_count'])is int and r['file_count']==37 and r['actual_bytes_hashed']==EXPECTED_BYTES and r['actual_previous_pins_matched']==37 and r['new_actual_hashes']==0 and all(type(r[k])is int for k in ('actual_bytes_hashed','actual_previous_pins_matched','new_actual_hashes'))and r['raw_workers_hashed']is False and r['archive_members_decompressed']is False and r['all_prior_coverage_complete']is False and r['actual_retained_copy_digest_equality']is True and r['no_alias_dedupe_authorized']is True and all(r[k]is False for k in ('actual_legal_paths_replayed','source_generation_authorized','labels_authorized','training_authorized','global_historical_clearance'))and lo<=dt.datetime.fromisoformat(r['started_utc'])<=dt.datetime.fromisoformat(r['ended_utc'])<=hi,'exact producer B7 terminal scope/time')
 need(not out.exists()and not out.is_symlink()and out.parent.resolve().is_relative_to(root),'new independent receipt')
 initial={x['path']:stamp(rel(root,x['path']).stat())for x in refs};need(all(stat.S_ISREG(s[2])and s==(x['dev'],x['inode'],x['mode'],x['bytes'],x['mtime_ns'],x['ctime_ns'])for x in refs for s in [initial[x['path']]]),'exact initial B7 metadata')
 start=time.monotonic();rows=[hash_one(root,x,expires,initial[x['path']])for x in refs]
 need(rows==r['files']and sha(canon(rows))==r['files_sha256'] and all(type(x['bytes'])is int and type(x['matched_previous_pin'])is bool for x in r['files'])and set(names)==discover(root,pl,done)and all(stamp(rel(root,p).stat())==s for p,s in initial.items())and read(producer_receipt)[0]==rb and read(producer_lease)[0]==lb and read(verification_lease)[0]==vb and now()<expires,'exact independent B7 file ledger closure')
 result=dict(schema='AG07_QUARANTINE_HASH_BATCH_INDEPENDENT_V1',agent='AG07',source_run=RUN,batch_id=BATCH,status='HASH_ONLY_INDEPENDENT_VERIFIED_REVIEW_PENDING',bindings=bindings,producer_receipt_sha256=sha(rb),producer_root_lease_sha256=sha(lb),coordinator_terminal_receipt_sha256=sha(vb),exclusive_verification_lease=v['exclusive_verify_lease'],verifier_sha256=sha(P(__file__).read_bytes()),file_count=37,actual_bytes_hashed=EXPECTED_BYTES,actual_previous_pins_matched=37,new_actual_hashes=0,files_sha256=sha(canon(rows)),independent_exact_file_digest_equality=True,raw_workers_hashed=False,archive_members_decompressed=False,all_prior_coverage_complete=False,actual_retained_copy_digest_equality=True,no_alias_dedupe_authorized=True,actual_legal_paths_replayed=False,source_generation_authorized=False,labels_authorized=False,training_authorized=False,global_historical_clearance=False,wall_s=time.monotonic()-start)
 b=canon(result);need(len(b)<2**20,'output cap')
 with out.open('xb')as f:f.write(b);f.flush();os.fsync(f.fileno())
 need(out.read_bytes()==b and now()<expires,'terminal receipt readback/current lease');print(sha(b),flush=True)
def main():
 p=argparse.ArgumentParser()
 for k in ('root','plan','producer-runner','producer-lease','producer-receipt','verification-lease','out'):p.add_argument('--'+k,type=P,required=True)
 a=p.parse_args();actual(a.root.resolve(strict=True),a.plan,a.producer_runner,a.producer_lease,a.producer_receipt,a.verification_lease,a.out)
if __name__=='__main__':main()
