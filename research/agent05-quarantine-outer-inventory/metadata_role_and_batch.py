#!/usr/bin/env python3
"""E104 metadata-only role correction and first small hash-batch plan; no hash batch execution."""
import hashlib,json,pathlib,sys
R=pathlib.Path('.').resolve();D=R/'day25-expansion/agent05-quarantine-outer-inventory'
def canon(x):return json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=True).encode()+b'\n'
def sha(b):return hashlib.sha256(b).hexdigest()
raw=(D/'OUTER-METADATA-DRAFT.json').read_bytes();assert sha(raw)=='bdcd10f2e25b0b31b7f299d0adaf3cc877d02e075cd672d599213821680752cd'
x=json.loads(raw);sys.path.insert(0,str(R/'day25-expansion/agent05-differential-quarantine-prereg'));import quarantine_common as q
part={k for k,v in x['paths'].items()if v['scope']in ('GEN17_COMPLETE','GEN17_PARTIAL')};r,m,e=q.required_historical_candidates(R,part)
assert len(r)==6412 and len(m)==6216 and sha(canon(sorted(r)))==x['required_candidate_paths_sha256']
correct={k:dict(previous='REVIEW_REQUIRED',proposed_role='REPLAY_REQUIRED',reason='actual mandatory explicit PGN, paired games/moves TSV, opening path JSONL/TSV; no filename-based claim of valid content') for k in m if x['paths'][k]['proposed_role']=='REVIEW_REQUIRED'}
assert len(correct)==227 and all(pathlib.Path(k).suffix in ('.pgn','.tsv','.jsonl')for k in correct)
support=['blackthink-audit/release-check/opening-audit.json','bt-feature-audit/strict-lmr-screen/opening-generation.json','compute-coordinator-20261225/BT-B-002/opening-receipt.json','day25-expansion/capture-safe/research/opening-receipt.json','day25-expansion/loss-tactical/opening-receipt.json','day25-expansion/search/opening-receipt.json']
for k in support:
 assert k in r and k not in m and x['paths'][k]['proposed_role']=='REVIEW_REQUIRED'
 correct[k]=dict(previous='REVIEW_REQUIRED',proposed_role='SUPPORT_METADATA',reason='AG07 independently inspected schema at metadata-only level; actual immutable underlying path files/unknowns linkage still required')
delta=dict(schema='AG05_OUTER_METADATA_ROLE_DELTA_V1',source_run=x['source_run'],base_metadata_sha256=sha(raw),candidate_paths_sha256=sha(canon(sorted(x['paths']))),candidate_count=8869,original_required_count=6412,mandatory_count=6216,changed_mandatory_path_roles=227,changed_report_metadata_proposed=6,remaining_review_required=157,changes=correct,all_roles_proposed_not_reviewed=True,coverage_complete=False,global_historical_clearance=False,no_source=True,no_labels=True,no_training=True)
(D/'OUTER-ROLE-DELTA.json').write_bytes(canon(delta))
files=[]
for k in sorted(part):
 if pathlib.Path(k).name in ('REPORT.json','jobs.json')or k in q.PARTIAL_STDERR:
  v=x['paths'][k];st=(R/k).stat();assert st.st_size==v['bytes']and st.st_mtime_ns==v['mtime_ns']
  files.append(dict(path=k,bytes=v['bytes'],mtime_ns=v['mtime_ns'],expected_sha256=v['existing_sha256'],sha_origin=v['sha_origin']))
assert len(files)==871 and sum(v['bytes']for v in files)==59568807
batch=dict(schema='AG05_QUARANTINE_HASH_BATCH_PLAN_V1',source_run=x['source_run'],status='DRAFT_ROOT_LEASE_REQUIRED',batch_id='E104_HASH_B1_GEN17_REPORT_JOBS_EMPTY_STDERR',base_metadata_sha256=sha(raw),role_delta_sha256=sha(canon(delta)),scope='GEN17 metadata and all planned-job prefixes ONLY',files=files,file_count=871,bytes=59568807,ordered_path_list_sha256=sha(canon([v['path']for v in files])),actual_content_hashes_computed=False,raw_workers_hashed=False,actual_legal_paths_replayed=False,source_generation_authorized=False,labels_authorized=False,training_authorized=False,global_historical_clearance=False)
(D/'HASH-B1-PLAN.json').write_bytes(canon(batch))
print('delta',sha(canon(delta)),len(canon(delta)),'broad path digest',delta['candidate_paths_sha256'])
print('batch',sha(canon(batch)),len(canon(batch)),'ordered paths digest',batch['ordered_path_list_sha256'],'known old pins',sum(v['expected_sha256']is not None for v in files))

