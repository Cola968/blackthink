#!/usr/bin/env python3
"""Synthetic only; exact producer/AG07/lease schemas, no actual raw data or authority."""
import copy,datetime,gzip,json,pathlib,tempfile,time
from pathjoin_stream import (ag05_canon,sha,validate_upstream,strict_batch,source_cmd,SOURCE_BINARY_SHA,source_nodes,final_lease_current,scope_preflight)
P=pathlib.Path
RUN='SYNTHETIC'
seed=9000;n=2
ms=['e2e4','e7e5','g1f3','b8c6','f1b5','a7a6','b5a4','g8f6','e1g1','f8e7','f1e1','b7b5']
jobs=[dict(index=seed+i,moves_uci=ms)for i in range(n)]
stats=dict(nodes_sampled=0,searches_sampled=0,nodes_are_real=True,nodes_fast=0,nodes_scout=100,searches_fast=0,scout_accepted=False)
rows=[dict(engine='synthetic',index=seed+i,moves=ms,samples=[],over='opening_rejected',stats=stats)for i in range(n)]
def jl(q):return b''.join(ag05_canon(x)+b'\n'for x in q)
def b(q):return ag05_canon(q)+b'\n'
def setup(root):
 d=root/'cand';d.mkdir()
 def put(name,bs):
  p=d/name;p.write_bytes(bs);return dict(path=str(p.relative_to(root)),sha256=sha(bs),bytes=len(bs))
 prior=dict(schema='AG05_DIFF_QUARANTINE_KNOWN_PLAN_V1',run=RUN,seed_start=seed,seed_end_exclusive=seed+n,attempts=n,unindexed_historic_membership_not_prechecked=True,global_historical_clearance=False,source_generation_authorized=False,labels_authorized=False,training_authorized=False)
 fprior=put('PRIOR-KNOWN-MANIFEST.json',b(prior));fj=put('JOBS.jsonl',jl(jobs))
 bind={'fixture_sha256':'5'*64}
 con=dict(schema='AG05_DIFF_QUARANTINE_RAW_CONTRACT_V1',run=RUN,scope='RAW_QUARANTINE_ONLY',bindings=bind,seed_start=seed,seed_end_exclusive=seed+n,attempts=n,jobs_sha256=fj['sha256'],prior_known_manifest_sha256=fprior['sha256'],unindexed_historic_membership_not_prechecked=True,no_selection=True,no_labels=True,source_gate_approved=False,global_historical_clearance=False,training_authorized=False)
 fc=put('CONTRACT.json',b(con))
 lease=dict(schema='AG05_DIFF_QUARANTINE_ROOT_LEASE_V1',run=RUN,stage='raw_generate',lease_id='DOT-synthetic',issued_utc='2026-01-01T00:00:00+00:00',expires_utc='2026-01-01T01:00:00+00:00',coordinator='Ram Dotman',exclusive_heavy=True,no_other_heavy_jobs=True,bindings=bind,raw_quarantine_only=True,labels_authorized=False,training_authorized=False,global_historical_clearance=False,pc_off=True,budget_eur=0)
 fl=put('LEASE-'+sha(b(lease))+'.json',b(lease))
 raw=dict(batch=0,cmd=source_cmd(root),input_sha256=sha(b''.join((str(j['index'])+' '+' '.join(j['moves_uci'])+'\n').encode()for j in jobs)),raw_stdout_sha256=sha(jl(rows)),stderr_sha256=sha(b''),stdout_utf8=jl(rows).decode(),stderr_utf8='',source_binary_sha256=SOURCE_BINARY_SHA,exit=0,lease_sha256=fl['sha256'])
 fr=put('RAW-000000.json.gz',gzip.compress(b(raw),compresslevel=1,mtime=0))
 rep=dict(schema='AG05_DIFF_QUARANTINE_RAW_REPORT_V1',run=RUN,status='QUARANTINE_RAW_REVIEW_PENDING',attempts=n,actual_nodes=200,actual_legal_plies=24,game_counts={'opening_rejected':2},contract_sha256=fc['sha256'],jobs_sha256=fj['sha256'],prior_known_manifest_sha256=fprior['sha256'],raw_paths_all_attempted_including_rejected_censored=True,no_selection=True,no_labels=True,source_gate_approved=False,full_history_join_completed=False,global_historical_clearance=False,training_authorized=False)
 fp=put('RAW-REPORT.json',b(rep));fs=sorted([fprior,fj,fc,fl,fr,fp],key=lambda x:x['path'])
 producer=dict(rep,files=fs,producer_reconstruction=False,independent_replay=False)
 coord=dict(schema='AG07_QUARANTINE_RAW_TERMINAL_VERIFICATION_LEASE_V1',source_run=RUN,raw_report_sha256=fp['sha256'],producer_terminal_receipt_sha256=sha(b(producer)),producer_exit=0,no_active_source_process=True,exclusive_verify_lease='DOT-synthetic-verify')
 ind=dict(schema='AG07_QUARANTINE_RAW_TERMINAL_V1',agent='AG07',source_run=RUN,status='QUARANTINE_RAW_REVIEW_PENDING',raw_contract_sha256=fc['sha256'],raw_report_sha256=fp['sha256'],jobs_sha256=fj['sha256'],prior_known_manifest_sha256=fprior['sha256'],files=fs,producer_terminal_receipt_sha256=sha(b(producer)),coordinator_terminal_receipt_sha256=sha(b(coord)),attempts=n,seed_start=seed,seed_end_exclusive=seed+n,actual_nodes=rep['actual_nodes'],actual_legal_plies=rep['actual_legal_plies'],game_counts=rep['game_counts'],independent_replay=True,full_legal_history_replay=True,known_prior_path_gate_replay=True,raw_paths_all_attempted_including_rejected_censored=True,no_selection=True,no_labels=True,source_gate_approved=False,full_history_join_completed=False,global_historical_clearance=False,training_authorized=False,verifier_sha256='6'*64,exclusive_verification_lease='DOT-synthetic-verify')
 manifest=dict(schema='AG05_DIFF_QUARANTINE_RAW_TERMINAL_MANIFEST_V1',run=RUN,source_scope='RAW_QUARANTINE_ONLY',seed_start=seed,seed_end_exclusive=seed+n,attempts=n,raw_batch_size=32,raw_batch_count=1,files=fs,raw_paths_all_attempted_including_rejected_censored=True,no_selection=True,no_labels=True,source_gate_approved=False,global_historical_clearance=False,training_authorized=False,producer_terminal_receipt_sha256=sha(b(producer)),independently_verified_terminal_receipt_sha256=sha(b(ind)))
 return manifest,producer,ind,coord,raw
def rebind(m,p,i,c):
 # Even maliciously recomputed outer hashes cannot turn a wrong schema/receipt into pass.
 c['producer_terminal_receipt_sha256']=sha(b(p))
 i['producer_terminal_receipt_sha256']=sha(b(p));i['coordinator_terminal_receipt_sha256']=sha(b(c))
 m['producer_terminal_receipt_sha256']=sha(b(p));m['independently_verified_terminal_receipt_sha256']=sha(b(i))
with tempfile.TemporaryDirectory()as tmp:
 root=P(tmp);m,p,i,c,raw=setup(root);meta=validate_upstream(root,m,b(p),b(i),b(c),False)
 assert strict_batch(raw,'RAW-000000',gzip.compress(b(raw),compresslevel=1,mtime=0),b(raw),jobs,0,meta)==jl(rows)
 assert sum(source_nodes(g)for g in rows)==200
 print('PASS parsed producer/AG07/coordinator exact files, generation lease, strict batch/node telemetry')
 for field,value in [('input_sha256','0'*64),('source_binary_sha256','0'*64),('stderr_sha256','0'*64),('lease_sha256','0'*64),('exit',False),('cmd',[]),('batch',False)]:
  q=dict(raw);q[field]=value
  try:strict_batch(q,'raw',gzip.compress(b(q),compresslevel=1,mtime=0),b(q),jobs,0,meta)
  except ValueError:print('BLOCK raw',field)
  else:raise AssertionError(field)
 # Compression representation must be exact.
 try:strict_batch(raw,'raw',gzip.compress(b(raw),compresslevel=9,mtime=0),b(raw),jobs,0,meta)
 except ValueError:print('BLOCK noncanonical gzip')
 else:raise AssertionError('gzip')
 for which,key,val in [('producer','no_selection',False),('producer','files',[]),('ind','independent_replay',False),('ind','full_history_join_completed',True),('ind','files',[]),('coord','producer_exit',False),('coord','no_active_source_process',False)]:
  mm,pp,ii,cc=copy.deepcopy((m,p,i,c))
  {'producer':pp,'ind':ii,'coord':cc}[which][key]=val;rebind(mm,pp,ii,cc)
  try:validate_upstream(root,mm,b(pp),b(ii),b(cc),False)
  except ValueError:print('BLOCK parsed receipt',which,key)
  else:raise AssertionError((which,key))
 (root/'cand'/'UNTRACKED.txt').write_text('synthetic')
 try:validate_upstream(root,m,b(p),b(i),b(c),False)
 except ValueError:print('BLOCK extra nonraw candidate file')
 else:raise AssertionError('extra file')
 (root/'cand'/'UNTRACKED.txt').unlink()
 # Split artifact path into a second directory with exact same data.
 (root/'elsewhere').mkdir();src=root/m['files'][0]['path'];dst=root/'elsewhere'/src.name;dst.write_bytes(src.read_bytes())
 mm=copy.deepcopy(m);mm['files'][0]['path']=str(dst.relative_to(root));pp,ii,cc=copy.deepcopy((p,i,c));pp['files']=sorted(mm['files'],key=lambda x:x['path']);ii['files']=pp['files'];rebind(mm,pp,ii,cc)
 try:validate_upstream(root,mm,b(pp),b(ii),b(cc),False)
 except ValueError:print('BLOCK mixed candidate directory')
 else:raise AssertionError('different dir')
try:final_lease_current(time.monotonic()-1,datetime.datetime.now(datetime.timezone.utc)+datetime.timedelta(seconds=5))
except ValueError:print('BLOCK final monotonic expiry')
else:raise AssertionError('expired')
try:final_lease_current(time.monotonic()+5,datetime.datetime.now(datetime.timezone.utc)-datetime.timedelta(seconds=1))
except ValueError:print('BLOCK final UTC expiry')
else:raise AssertionError('UTC expired')
print('Synthetic hardening strict positive 1; negative 19/19')
def metadata_fixture(root,second=200,cap=300,second_attempts=1):
 refs=[]
 def put(d,name,bs):
  p=d/name;p.write_bytes(bs);x=dict(path=str(p.relative_to(root)),sha256=sha(bs),bytes=len(bs));refs.append(x);return x
 for k,lo in enumerate((100,second)):
  d=root/'gen17-night'/f'shard-fixture{k}';d.mkdir(parents=True)
  f=[put(d,'jobs.json',b([[lo,ms]])),put(d,'worker0.jsonl',b''),put(d,'games-complete.jsonl',b'')]
  put(d,'REPORT.json',b(dict(seeds=[lo,lo],games_attempted=1 if k==0 else second_attempts,valid_complete_games=0,workers=1,config=['--max-plies',str(cap)],files={P(x['path']).name:x['sha256']for x in f})))
 return dict(schema='AG04_GEN17_WHOLEPATH_SCOPE_V1',scope='gen17-night/shard-*',historical_clearance=False,files=refs,counts=dict(shards=2,worker_files=2,attempts=2,complete=0))
with tempfile.TemporaryDirectory()as tmp:
 root=P(tmp);m=metadata_fixture(root)
 assert scope_preflight(root,m,9000,2,False)==m['counts']
 print('PASS historic preflight metadata-only scope/counts')
for scenario,params in [('overlap',dict(second=100)),('candidate_overlap',dict(second=9000)),('cap',dict(cap=301)),('seed_count',dict(second_attempts=2))]:
 with tempfile.TemporaryDirectory()as tmp:
  root=P(tmp);m=metadata_fixture(root,**params)
  try:scope_preflight(root,m,9000,2,False)
  except ValueError:print('BLOCK historic preflight',scenario)
  else:raise AssertionError(scenario)
print('Synthetic hardening total strict positives 2; negatives 23/23')
