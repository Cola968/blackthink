import json,pathlib,hashlib
D=pathlib.Path('day25-expansion/agent05-quarantine-outer-inventory');R=pathlib.Path('.').resolve()
def canon(x):return json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=True).encode()+b'\n'
def sha(b):return hashlib.sha256(b).hexdigest()
raw=(D/'OUTER-METADATA-DRAFT.json').read_bytes();assert sha(raw)=='bdcd10f2e25b0b31b7f299d0adaf3cc877d02e075cd672d599213821680752cd';m=json.loads(raw)
pins=[('E105-B1','b095bdd398ecef591eb1f7721d9b3b0abbbb653abe4e935ecf856b0d33435c3a','b3e86053f36888ef22cc62c0bc3303bc917298044040dce3c7f37331478d4231',871,59568807,868,3),('E107-B2','5d4bf45944ca6907514cb12a81ccf69c0f31718db2763ba48ef2334e5f6d25bb','2a6176dcaf171f0800e7ef864f112d6b587b09119cb37b5225e39f1957e2f23f',3630,1123844607,3606,24)]
refs={};bind={}
for name,ps,is_,n,b,old,new in pins:
 pp=D/(name+'-ACTUAL.json');ip=D/(name+'-AG07-ACTUAL.json');pb=pp.read_bytes();ib=ip.read_bytes()
 assert sha(pb)==ps and sha(ib)==is_ and (D/(name+'-EXIT.txt')).read_text().strip()=='0' and (D/(name+'-AG07-EXIT.txt')).read_text().strip()=='0'
 p=json.loads(pb);i=json.loads(ib)
 assert p['schema']=='AG05_QUARANTINE_HASH_BATCH_RECEIPT_V1' and i['schema']=='AG07_QUARANTINE_HASH_BATCH_INDEPENDENT_V1' and i['producer_receipt_sha256']==ps and i['independent_exact_file_digest_equality']is True and i['files_sha256']==p['files_sha256']==sha(canon(p['files']))
 for q in (p,i):
  assert (q['file_count'],q['actual_bytes_hashed'],q['actual_previous_pins_matched'],q['new_actual_hashes'])==(n,b,old,new) and q['actual_legal_paths_replayed']is False and q['source_generation_authorized']is False and q['global_historical_clearance']is False and q['labels_authorized']is False and q['training_authorized']is False
 assert len(p['files'])==n and sum(z['bytes']for z in p['files'])==b
 for z in p['files']:
  rel=z['path'];assert rel not in refs and rel in m['paths'];v=m['paths'][rel];st=(R/rel).stat();assert z['bytes']==v['bytes']==st.st_size and st.st_mtime_ns==v['mtime_ns'] and (v['existing_sha256']is None or z['sha256']==v['existing_sha256'])
  refs[rel]={k:z[k]for k in ('path','sha256','bytes')}
 bind[name]=dict(producer_receipt_sha256=ps,independent_receipt_sha256=is_,actual_file_count=n,actual_bytes_hashed=b,files_sha256=p['files_sha256'],old_pins=old,new_pins=new)
complete={k:v for k,v in refs.items()if m['paths'][k]['scope']=='GEN17_COMPLETE'};partial={k:v for k,v in refs.items()if m['paths'][k]['scope']=='GEN17_PARTIAL'and not k.endswith('.stderr')};nonpath={k:v for k,v in refs.items()if m['paths'][k]['scope']=='GEN17_PARTIAL'and k.endswith('.stderr')}
assert len(complete)==4470 and len(partial)==27 and len(nonpath)==4 and len(refs)==4501 and sum(v['bytes']for v in refs.values())==1183413414
assert set(refs)=={k for k,v in m['paths'].items()if v['scope']in ('GEN17_COMPLETE','GEN17_PARTIAL')}
c=dict(schema='AG04_GEN17_WHOLEPATH_SCOPE_V1',scope='gen17-night/shard-*',historical_clearance=False,counts=dict(shards=432,worker_files=3174,attempts=528440,complete=184819),files=[complete[k]for k in sorted(complete)])
shards=[]
for name,lo in [('shard-244535600-2400-40000',244535600),('shard-244540400-2400-40000',244540400),('shard-244705280-2400-40000',244705280)]:
 d='gen17-night/'+name
 workers=sorted(pathlib.Path(k).name for k in partial if k.startswith(d+'/')and k.endswith('.jsonl'))
 assert workers==[f'worker{i}.jsonl' for i in range(8)] and d+'/jobs.json'in partial and not(R/(d+'/REPORT.json')).exists()and not(R/(d+'/games-complete.jsonl')).exists()
 shards.append(dict(directory=d,seed_start=lo,seed_end_exclusive=lo+2400,planned_jobs=2400,worker_names=workers,missing_report=True,missing_games_complete=True))
x=dict(schema='AG04_GEN17_PARTIAL_WHOLEPATH_SCOPE_V1',scope='gen17-night/reportless-3-available-raw',shards=shards,files=[partial[k]for k in sorted(partial)],nonpath_files=[nonpath[k]for k in sorted(nonpath)],planned_attempts_are_not_actual_attempts=True,unknown_historical_gaps_retained=True,global_historical_clearance=False)
for name,q in [('GEN17-COMPLETE-SCOPE.json',c),('GEN17-PARTIAL-SCOPE.json',x)]:
 (D/name).write_bytes(canon(q));print(name,sha(canon(q)),len(canon(q)))
receipt=dict(schema='AG05_GEN17_SCOPE_HASH_COMPOSITION_V1',source_run=m['source_run'],status='SCOPED_HASH_MANIFESTS_REVIEW_PENDING',bindings=bind,base_metadata_sha256=sha(raw),complete_manifest_sha256=sha(canon(c)),partial_manifest_sha256=sha(canon(x)),all_4501_scoped_hashes_independently_verified=True,complete_refs=4470,partial_path_refs=27,partial_nonpath_refs=4,total_bytes=sum(v['bytes']for v in refs.values()),actual_manifest_replay_executed=False,all_other_raw_paths_unverified=True,missing_partial_worker_suffixes_unknown=True,global_historical_clearance=False,all_prior_coverage_complete=False,source_generation_authorized=False,labels_authorized=False,training_authorized=False)
(D/'GEN17-SCOPE-HASH-COMPOSITION.json').write_bytes(canon(receipt));print('composition',sha(canon(receipt)))

