import json,pathlib,hashlib,sys,stat
D=pathlib.Path('day25-expansion/agent05-quarantine-outer-inventory');R=pathlib.Path('.').resolve()
def canon(x):return json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=True).encode()+b'\n'
def sha(b):return hashlib.sha256(b).hexdigest()
raw=(D/'OUTER-METADATA-DRAFT.json').read_bytes();assert sha(raw)=='bdcd10f2e25b0b31b7f299d0adaf3cc877d02e075cd672d599213821680752cd';m=json.loads(raw)
composition=(D/'GEN17-SCOPE-HASH-COMPOSITION.json').read_bytes();assert sha(composition)=='6f8f09d3af97bcf493dc328df1e5279ff4cad6b24cff2530c169da94f9b49140';c=json.loads(composition)
cp=(D/'GEN17-COMPLETE-SCOPE.json').read_bytes();pp=(D/'GEN17-PARTIAL-SCOPE.json').read_bytes();assert sha(cp)==c['complete_manifest_sha256'] and sha(pp)==c['partial_manifest_sha256']
cv=json.loads(cp);pv=json.loads(pp);done={z['path']for z in cv['files']+pv['files']+pv['nonpath_files']};assert len(done)==4501
sys.path.insert(0,str(R/'day25-expansion/agent05-differential-quarantine-prereg'));import quarantine_common as q
qpath=R/'day25-expansion/agent05-differential-quarantine-prereg/quarantine_common.py';assert sha(qpath.read_bytes())=='4231c4ea1163b9890e287ecbba840a45697de3898967b7e8779a6173635efecc'
r,mand,expected=q.required_historical_candidates(R,done);fresh=q.discover_broad_candidates(R,r);assert fresh==set(m['paths'])
files=[]
for k,v in sorted(m['paths'].items()):
 if k in done:continue
 f=R/k;st=f.lstat();assert f.resolve()==f and stat.S_ISREG(st.st_mode)and not f.is_symlink()and st.st_size==v['bytes']and st.st_mtime_ns==v['mtime_ns']
 files.append(dict(path=k,bytes=v['bytes'],mtime_ns=v['mtime_ns'],dev=st.st_dev,inode=st.st_ino,mode=st.st_mode,ctime_ns=st.st_ctime_ns,expected_sha256=v['existing_sha256'],sha_origin=v['sha_origin']))
assert len(files)==4368 and sum(x['bytes']for x in files)==5369375955
pins=sum(x['expected_sha256']is not None for x in files)
p=dict(schema='AG05_QUARANTINE_HASH_BATCH_PLAN_V1',source_run=m['source_run'],status='DRAFT_ROOT_LEASE_REQUIRED',batch_id='E104_HASH_B3_OTHER_BROAD_CANDIDATES',base_metadata_sha256=sha(raw),role_delta_sha256=sha((D/'OUTER-ROLE-DELTA.json').read_bytes()),broad_candidate_paths_sha256=q.BROAD_PATHS_SHA,discovery_code_sha256=sha(qpath.read_bytes()),gen17_scope_hash_composition_sha256=sha(composition),complete_scope_manifest_sha256=sha(cp),partial_scope_manifest_sha256=sha(pp),b1_b2_actual_independent_verified=True,scope='Every remaining exact broad candidate path outside previously hashed 4501 GEN17 scope refs; no role or legal path coverage inferred',files=files,file_count=4368,bytes=5369375955,previous_pin_count=pins,ordered_path_list_sha256=sha(canon([x['path']for x in files])),actual_content_hashes_computed=False,actual_legal_paths_replayed=False,archive_members_decompressed=False,source_generation_authorized=False,labels_authorized=False,training_authorized=False,global_historical_clearance=False,all_prior_coverage_complete=False)
(D/'HASH-B3-PLAN.json').write_bytes(canon(p));print(sha(canon(p)),len(canon(p)),p['ordered_path_list_sha256'],'pins',pins,'new',len(files)-pins)

