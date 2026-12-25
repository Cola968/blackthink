import json,pathlib,hashlib,collections
D=pathlib.Path('day25-expansion/agent05-quarantine-outer-inventory');R=pathlib.Path('.').resolve()
def canon(x):return json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=True).encode()+b'\n'
def sha(b):return hashlib.sha256(b).hexdigest()
raw=(D/'OUTER-METADATA-DRAFT.json').read_bytes();delta=(D/'OUTER-ROLE-DELTA.json').read_bytes();remaining=(D/'REMAINING-157-ROLE-DRAFT.json').read_bytes();compressed=(D/'COMPRESSED-40-B3-PRODUCER-COMPARISON.json').read_bytes()
assert sha(raw)=='bdcd10f2e25b0b31b7f299d0adaf3cc877d02e075cd672d599213821680752cd' and sha(delta)=='425d6976230f504dc320d595a564dcbd3a41d2899df06a0dccffa5b96d404d9b' and sha(remaining)=='7bcfbf1471d79911ebb1a5ca09f88e040d428b04bde22e2a1d88fc028127022b' and sha(compressed)=='17cc4b2297bb9e777807fda0ff6e32bc61a1baec8f4199f6179ebd988befc033'
m=json.loads(raw);d=json.loads(delta);r=json.loads(remaining);c=json.loads(compressed)
batches=[('E105-B1','b095bdd398ecef591eb1f7721d9b3b0abbbb653abe4e935ecf856b0d33435c3a','b3e86053f36888ef22cc62c0bc3303bc917298044040dce3c7f37331478d4231',871,59568807,868,3),('E107-B2','5d4bf45944ca6907514cb12a81ccf69c0f31718db2763ba48ef2334e5f6d25bb','2a6176dcaf171f0800e7ef864f112d6b587b09119cb37b5225e39f1957e2f23f',3630,1123844607,3606,24),('E108-B3','6da09b07d40abcba58496bca9d9e3ef027a805320c2155f219ef2926c282a830','4887a2888732fb176ab2c028d1a86e4eb92f4178d461dc5776f0fc25468f9b65',4368,5369375955,1044,3324)]
files={};bindings={}
for name,ps,is_,n,b,old,new in batches:
 pb=(D/(name+'-ACTUAL.json')).read_bytes();assert sha(pb)==ps and (D/(name+'-EXIT.txt')).read_text().strip()=='0';p=json.loads(pb)
 assert p['schema']=='AG05_QUARANTINE_HASH_BATCH_RECEIPT_V1' and (p['file_count'],p['actual_bytes_hashed'],p['actual_previous_pins_matched'],p['new_actual_hashes'])==(n,b,old,new) and p['actual_legal_paths_replayed']is False and p['global_historical_clearance']is False and p['source_generation_authorized']is False and p['files_sha256']==sha(canon(p['files']))
 if is_ is not None:
  ib=(D/(name+'-AG07-ACTUAL.json')).read_bytes();assert sha(ib)==is_ and (D/(name+'-AG07-EXIT.txt')).read_text().strip()=='0';i=json.loads(ib)
  assert i['schema']=='AG07_QUARANTINE_HASH_BATCH_INDEPENDENT_V1'and i['producer_receipt_sha256']==ps and i['independent_exact_file_digest_equality']is True and i['files_sha256']==p['files_sha256'] and (i['file_count'],i['actual_bytes_hashed'],i['actual_previous_pins_matched'],i['new_actual_hashes'])==(n,b,old,new) and i['actual_legal_paths_replayed']is False and i['global_historical_clearance']is False
 assert len(p['files'])==n and sum(x['bytes']for x in p['files'])==b
 for z in p['files']:
  rel=z['path'];assert rel not in files and rel in m['paths'];v=m['paths'][rel];st=(R/rel).stat();assert z['bytes']==v['bytes']==st.st_size and st.st_mtime_ns==v['mtime_ns'] and(v['existing_sha256']is None or z['sha256']==v['existing_sha256'])
  role=v['proposed_role'];source='V2_METADATA_DRAFT'
  if rel in d['changes']:role=d['changes'][rel]['proposed_role'];source='ROLE_DELTA_DRAFT'
  if rel in r['paths']:role=r['paths'][rel]['proposed_role'];source='REMAINING_ROLE_DRAFT'
  if rel in c['proofs']:role=c['proofs'][rel]['conditional_final_role'];source='COMPRESSED_PRODUCER_COMPARISON_DRAFT'
  files[rel]=dict(path=rel,sha256=z['sha256'],bytes=z['bytes'],batch=name,independent_exact_file_digest_equality=is_ is not None,proposed_role=role,role_draft_source=source,scope=v['scope'],actual_independent_role_reviewed=False)
 bindings[name]=dict(producer_receipt_sha256=ps,independent_receipt_sha256=is_,actual_file_count=n,actual_bytes_hashed=b,files_sha256=p['files_sha256'],old_pins=old,new_pins=new)
assert set(files)==set(m['paths']) and len(files)==8869 and sum(z['bytes']for z in files.values())==6552789369
ordered=[files[k]for k in sorted(files)];counts=dict(collections.Counter(z['proposed_role']for z in ordered))
doc=dict(schema='AG05_OUTER_HASH_COMPOSITION_DRAFT_V1',source_run=m['source_run'],status='ALL_FROZEN_8869_HASHES_INDEPENDENT_VERIFIED_ROLE_AND_NEW_LINK_ADDENDUM_PENDING',bindings=bindings,metadata_sha256=sha(raw),role_delta_sha256=sha(delta),remaining_role_draft_sha256=sha(remaining),compressed_producer_comparison_sha256=sha(compressed),candidate_paths_sha256=sha(canon(sorted(files))),actual_file_count=len(files),actual_bytes_hashed=sum(z['bytes']for z in ordered),all_8869_producer_hashes_complete=True,actual_independently_verified_file_count=sum(z['independent_exact_file_digest_equality']for z in ordered),all_8869_independent_hashes_verified=True,all_independent_roles_reviewed=False,role_proposal_counts=counts,files=ordered,files_sha256=sha(canon(ordered)),all_prior_coverage_complete=False,global_historical_clearance=False,no_source=True,no_labels=True,no_training=True)
(D/'OUTER-HASH-COMPOSITION-INDEPENDENT.json').write_bytes(canon(doc));print(sha(canon(doc)),len(canon(doc)),doc['files_sha256'],counts)

