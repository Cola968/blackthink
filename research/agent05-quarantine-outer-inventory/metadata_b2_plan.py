import json,pathlib,hashlib
D=pathlib.Path('day25-expansion/agent05-quarantine-outer-inventory');R=pathlib.Path('.').resolve()
def canon(x):return json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=True).encode()+b'\n'
def sha(b):return hashlib.sha256(b).hexdigest()
raw=(D/'OUTER-METADATA-DRAFT.json').read_bytes();assert sha(raw)=='bdcd10f2e25b0b31b7f299d0adaf3cc877d02e075cd672d599213821680752cd';m=json.loads(raw)
b1raw=(D/'HASH-B1-PLAN.json').read_bytes();assert sha(b1raw)=='788987cc7c23be4f42c5d493b38c5d66b127fd5538cef98e8af3dd4a0783425a';b1=json.loads(b1raw);done={x['path']for x in b1['files']}
receipt_raw=(D/'E105-B1-ACTUAL.json').read_bytes();assert sha(receipt_raw)=='b095bdd398ecef591eb1f7721d9b3b0abbbb653abe4e935ecf856b0d33435c3a';receipt=json.loads(receipt_raw);assert receipt['file_count']==871 and receipt['actual_bytes_hashed']==59568807 and receipt['actual_previous_pins_matched']==868 and receipt['new_actual_hashes']==3 and {x['path']for x in receipt['files']}==done
files=[]
for k,v in sorted(m['paths'].items()):
 if v['scope']not in ('GEN17_COMPLETE','GEN17_PARTIAL')or k in done:continue
 st=(R/k).stat();assert st.st_size==v['bytes']and st.st_mtime_ns==v['mtime_ns']
 n=pathlib.Path(k).name;assert n=='games-complete.jsonl'or(n.startswith('worker')and n.endswith('.jsonl'))
 files.append(dict(path=k,bytes=v['bytes'],mtime_ns=v['mtime_ns'],expected_sha256=v['existing_sha256'],sha_origin=v['sha_origin']))
assert len(files)==3630 and sum(x['bytes']for x in files)==1123844607 and sum(x['expected_sha256']is not None for x in files)==3606
p=dict(schema='AG05_QUARANTINE_HASH_BATCH_PLAN_V1',source_run=m['source_run'],status='DRAFT_ROOT_LEASE_REQUIRED',batch_id='E104_HASH_B2_GEN17_WORKERS_COMPLETE_RAW',base_metadata_sha256=sha(raw),role_delta_sha256=sha((D/'OUTER-ROLE-DELTA.json').read_bytes()),b1_plan_sha256=sha(b1raw),b1_producer_receipt_sha256=sha(receipt_raw),b1_independent_receipt_required_before_b2=True,scope='GEN17 all 3174 report-backed and 24 extant reportless worker files plus 432 report-backed games-complete files ONLY',files=files,file_count=3630,bytes=1123844607,ordered_path_list_sha256=sha(canon([x['path']for x in files])),actual_content_hashes_computed=False,actual_legal_paths_replayed=False,source_generation_authorized=False,labels_authorized=False,training_authorized=False,global_historical_clearance=False,all_other_raw_paths_unverified=True)
independent=(D/'E105-B1-AG07-ACTUAL.json').read_bytes();assert sha(independent)=='b3e86053f36888ef22cc62c0bc3303bc917298044040dce3c7f37331478d4231'
i=json.loads(independent);assert i['schema']=='AG07_QUARANTINE_HASH_BATCH_INDEPENDENT_V1' and i['producer_receipt_sha256']==p['b1_producer_receipt_sha256'] and i['independent_exact_file_digest_equality']is True and i['file_count']==871 and i['actual_bytes_hashed']==59568807 and i['actual_previous_pins_matched']==868 and i['new_actual_hashes']==3 and i['actual_legal_paths_replayed']is False and i['global_historical_clearance']is False
p['b1_independent_receipt_sha256']=sha(independent)
(D/'HASH-B2-PLAN.json').write_bytes(canon(p));print(sha(canon(p)),len(canon(p)),p['ordered_path_list_sha256'])

