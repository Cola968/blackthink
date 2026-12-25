import json,pathlib,hashlib,stat
D=pathlib.Path('day25-expansion/agent05-quarantine-outer-inventory');R=pathlib.Path('.').resolve()
def canon(x):return json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=True).encode()+b'\n'
def sha(b):return hashlib.sha256(b).hexdigest()
raw=(D/'HASH-B5-PLAN.json').read_bytes();assert sha(raw)=='1bc897f02f3bb30b1c16445794a1636288f2e6875cce1c94f04be2053f41d8fe';p=json.loads(raw)
bp=(D/'E110-B5-ACTUAL.json').read_bytes();bi=(D/'E110-B5-AG07-ACTUAL.json').read_bytes();assert sha(bp)=='1b6bc6e4b7c778f90050691c80f5df01891976e06a73b234c271fd06b9844e10' and sha(bi)=='339cd764d45a6f1efc14f1acd73756c7b981cda80e9c2e4331eeca86134c0ac2'
x=json.loads(bp);i=json.loads(bi);assert i['independent_exact_file_digest_equality']is True and i['producer_receipt_sha256']==sha(bp)and i['files_sha256']==x['files_sha256']==sha(canon(x['files']))and i['actual_legal_paths_replayed']is False and i['global_historical_clearance']is False
base='bt-feature-audit/dot-40k-candidate-01'
checks={}
for line in (R/base/'SHA256SUMS').read_text().splitlines():
 h,n=line.split(None,1);n=n.strip()
 if n.startswith('./'):checks[base+'/'+n[2:]]=h
files=[]
for z in sorted(p['further_known_linkage_candidates'],key=lambda x:x['path']):
 k=z['path'];f=R/k;st=f.lstat();assert f.resolve()==f and stat.S_ISREG(st.st_mode)and st.st_size==z['bytes']and k in checks
 role='SUPPORT_METADATA'if f.name in ('selection.json','REPORT.json','FINAL-AUDIT.json')else'PREFIX_PROOF_REQUIRED'
 files.append(dict(path=k,bytes=st.st_size,mtime_ns=st.st_mtime_ns,dev=st.st_dev,inode=st.st_ino,mode=st.st_mode,ctime_ns=st.st_ctime_ns,expected_sha256=checks[k],sha_origin='existing exact candidate SHA256SUMS',proposed_role=role,reason='same producer raw game sources already byte-verified B5; exact chosen sample/label identities and typed selection/audit support independently needed; no legal identity coverage until replay/link proof'))
assert len(files)==11 and sum(z['bytes']for z in files)==13009340 and sum(z['proposed_role']=='PREFIX_PROOF_REQUIRED'for z in files)==8
def ref(k):
 f=R/k;raw=f.read_bytes();return dict(path=k,sha256=sha(raw),bytes=len(raw))
out=dict(schema='AG05_QUARANTINE_HASH_BATCH_PLAN_V1',source_run=p['source_run'],status='DRAFT_ROOT_LEASE_REQUIRED',batch_id='E104_HASH_B6_EARLY_SAMPLE_LINKAGE',scope='exact eleven early candidate source sampled position rows, six label worker outputs, three selection/report/audit support docs; no other raw scope expansion',b5_plan_sha256=sha(raw),b5_producer_receipt_sha256=sha(bp),b5_independent_receipt_sha256=sha(bi),original_8869_composition_sha256=p['original_8869_composition_sha256'],b4_plan_sha256=p['b4_plan_sha256'],static_producer_evidence=[ref(base+'/'+n)for n in ('prepare.py','label.py','final-audit.py','SHA256SUMS')],files=files,file_count=11,bytes=13009340,previous_pin_count=11,ordered_path_list_sha256=sha(canon([z['path']for z in files])),actual_content_hashes_computed=False,actual_legal_paths_replayed=False,archive_members_decompressed=False,source_generation_authorized=False,labels_authorized=False,training_authorized=False,global_historical_clearance=False,all_prior_coverage_complete=False)
(D/'HASH-B6-PLAN.json').write_bytes(canon(out));print(sha(canon(out)),len(canon(out)),out['ordered_path_list_sha256'])

