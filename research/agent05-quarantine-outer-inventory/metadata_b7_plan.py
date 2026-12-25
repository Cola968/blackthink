import json,pathlib,hashlib,stat,collections
D=pathlib.Path('day25-expansion/agent05-quarantine-outer-inventory');R=pathlib.Path('.').resolve()
def canon(x):return json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=True).encode()+b'\n'
def sha(b):return hashlib.sha256(b).hexdigest()
raw=(D/'B4-REVIEW-97-ROLE-DRAFT.json').read_bytes();assert sha(raw)=='d754be485c12a0a02bf1ba5a746d3db4bc674a65c72bcc582b4b64c7ac18a8f5';p=json.loads(raw)
integ=(D/'OUTER-B1-B5-INTEGRATED-LEDGER.json').read_bytes();assert sha(integ)=='369da42574df712f3f0106a1a01dfb87f7460c8840e6d6fccf6374a4c8c44b09';old=json.loads(integ);known={x['path']:x for x in old['files']}
b6=(D/'HASH-B6-PLAN.json').read_bytes();assert sha(b6)=='e9fb1836384aeab9a99ec58267a1bcad1c3ed8a4076794ddcb2f39af42a53f65';known_b6={z['path']for z in json.loads(b6)['files']}
files=[];metadata_refs={}
for k,g in sorted(p['cohort_explicit_ref_gaps'].items()):
 assert g['status']=='EXTANT_UNHASHED'and k not in known and k not in known_b6
 f=R/k;st=f.lstat();assert f.resolve()==f and stat.S_ISREG(st.st_mode)and st.st_size==g['bytes']
 supporting=[]
 for rel,proof in p['proofs'].items():
  if any(k in gap for gap in proof.get('unknown_path_gaps',[])):
   z=known[rel];supporting.append(dict(path=rel,sha256=z['sha256'],bytes=z['bytes']))
 assert supporting,'direct explicit cohort hash ref missing'
 alias=g.get('original_retained_digest_matches_expected');role='PREFIX_PROOF_REQUIRED'if alias else 'SUPPORT_METADATA'
 if alias:assert alias['sha256']==g['expected_sha256'] and known[alias['path']]['sha256']==alias['sha256']
 files.append(dict(path=k,bytes=st.st_size,mtime_ns=st.st_mtime_ns,dev=st.st_dev,inode=st.st_ino,mode=st.st_mode,ctime_ns=st.st_ctime_ns,expected_sha256=g['expected_sha256'],sha_origin='exact independently byte-verified cohort metadata explicit ref',proposed_role=role,cohort_metadata_refs=supporting,original_verified_expected_alias=alias,actual_copy_identity_verified=False))
assert len(files)==37 and sum(z['bytes']for z in files)==132272191 and sum(z['proposed_role']=='PREFIX_PROOF_REQUIRED'for z in files)==36
out=dict(schema='AG05_QUARANTINE_HASH_BATCH_PLAN_V1',source_run=old['source_run'],status='DRAFT_ROOT_LEASE_REQUIRED',batch_id='E104_HASH_B7_DIRECT_COHORT_REFS',scope='exact37 direct extant paths named by independently byte-verified 37 cohort metadata docs, no broad filename discovery; 36 retained sampled identity copies and 1 status metadata; original alias expected equality not actual copy proof',b1_b5_integrated_ledger_sha256=sha(integ),b1_b5_files_sha256=old['files_sha256'],b4_role_97_draft_sha256=sha(raw),b6_plan_sha256=sha(b6),files=files,file_count=37,bytes=132272191,previous_pin_count=37,ordered_path_list_sha256=sha(canon([z['path']for z in files])),actual_content_hashes_computed=False,actual_legal_paths_replayed=False,archive_members_decompressed=False,source_generation_authorized=False,labels_authorized=False,training_authorized=False,global_historical_clearance=False,all_prior_coverage_complete=False)
(D/'HASH-B7-PLAN.json').write_bytes(canon(out));print(sha(canon(out)),len(canon(out)),out['ordered_path_list_sha256'])

