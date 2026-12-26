import json,pathlib,hashlib,collections,re
D=pathlib.Path('day25-expansion/agent05-quarantine-outer-inventory');R=pathlib.Path('.').resolve()
def canon(x):return json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=True).encode()+b'\n'
def sha(b):return hashlib.sha256(b).hexdigest()
raw=(D/'ARCHIVE-CONTAINER-BYTE-ALIAS-GROUPS.json').read_bytes();assert sha(raw)=='f4abe8fa7c4ef9a32926d61d144be9e4da594094acbacadc0a2d16c218fd2d01';g=json.loads(raw)
m=json.loads((D/'OUTER-METADATA-DRAFT.json').read_bytes());zm=m['zip_central_directory_metadata']
old=json.loads((D/'OUTER-B1-B5-INTEGRATED-LEDGER.json').read_bytes());rows={z['path']:z for z in old['files']}
z1=(D/'E113-ZIP1-AG07-ACTUAL.json').read_bytes();z2=(D/'E114-ZIP-BATCH2-AG07-ACTUAL.json').read_bytes();assert sha(z1)=='ed6190baaf4c982c8d2dce5799fd648fb972bbc8d68062e66a115e3d52143ca8'and sha(z2)=='7472a9615059b4faa0003ab52eaa96d1b3583a5f4299105b3e77671a1e76005e'
batch2=json.loads((D/'ZIP-BATCH2-MEMBER-PROOF-PLAN.json').read_bytes());done={'gen17-night/GEN17-Independent-shard-244501000-480-20000.zip'}|{x['container_group']['representative']for x in batch2['groups']};assert len(done)==9
source={}
for f in sorted(list((R/'gen17-night').glob('produce*.py'))+list((R/'gen17-night').glob('selfplay*.cpp'))+[R/'gen17-recovery/selfplay_gen17.cpp']):
 if f.is_file():source[sha(f.read_bytes())]=(str(f.relative_to(R)),f.stat().st_size)
candidates=[];blocked=[];other=[]
for grp in g['groups']:
 name=grp['representative']
 if name in done:continue
 if not re.fullmatch(r'gen17-night/GEN17-Independent-shard-(\d+)-(\d+)-(\d+)\.zip',name):
  other.append(dict(representative=name,format=grp['format'],bytes=grp['bytes'],path_refs=len(grp['paths']),reason='not report-backed original shard representative; separate typed proof scope'))
  continue
 stem=pathlib.Path(name).stem.removeprefix('GEN17-Independent-');base='gen17-night/'+stem
 try:
  rpath=base+'/REPORT.json';rep=(R/rpath).read_bytes();rv=rows[rpath];assert sha(rep)==rv['sha256'];q=json.loads(rep)
  z=zm[name];members={x[0]:x[1]for x in z['candidate_members']};raw_names={'raw/'+n for n in q['files']}
  # Stored candidate central metadata only. REPORT/producer/driver/README/manif may be noncandidate; exact full central metadata preflight later.
  allowed=raw_names|{'raw/REPORT.json'};assert set(members)<=allowed and raw_names<=set(members)
  assert z['entries']==len(raw_names)+5
  for n,size in members.items():
   k=base+'/'+n[4:]
   if n.endswith('.stderr'):assert size==0 and q['files'][n[4:]]==sha(b'')
   else:assert rows[k]['bytes']==size and rows[k]['independent_exact_file_digest_equality']is True
  assert q['producer_sha256']in source and q['engine_source_sha256']in source
  candidate_bytes=sum(members.values());known_nonmember=0 if 'raw/REPORT.json'in members else rv['bytes']
  # Upper reservation for unknown exact manifest/doc names before central full preflight.
  upper=candidate_bytes+known_nonmember+source[q['producer_sha256']][1]+source[q['engine_source_sha256']][1]+479+65536
  assert upper<=32*2**20 and max(members.values(),default=0)<=16*2**20
  candidates.append(dict(representative=name,seed=int(re.search(r'shard-(\d+)',name).group(1)),container_path_refs=len(grp['paths']),compressed_bytes=grp['bytes'],stored_candidate_member_count=len(members),stored_candidate_declared_bytes=candidate_bytes,all_entry_count_metadata=z['entries'],provisional_decoded_upper_bytes=upper,report_source_sha256=rv['sha256'],producer_code=source[q['producer_sha256']][0],driver_code=source[q['engine_source_sha256']][0],full_central_all_member_preflight_required=True,actual_members_hashed=False))
 except (AssertionError,KeyError,OSError)as e:blocked.append(dict(representative=name,reason='stored central candidate/reference/manifest/source prerequisite not exact: '+(str(e)or type(e).__name__),compressed_bytes=grp['bytes']))
candidates.sort(key=lambda x:x['seed']);batches=[];current=[];total=0
for x in candidates:
 if current and (len(current)==16 or total+x['provisional_decoded_upper_bytes']>128*2**20):
  batches.append(current);current=[];total=0
 current.append(x);total+=x['provisional_decoded_upper_bytes']
if current:batches.append(current)
out=dict(schema='AG05_ZIP_REMAINING_REPORT_BACKED_SEQUENCE_DRAFT_V1',source_run=old['source_run'],status='STORED_CENTRAL_METADATA_CANDIDATE_SCHEDULE_ONLY_FULL_ALL_ENTRY_PREFLIGHT_REQUIRED',container_groups_sha256=sha(raw),zip1_independent_receipt_sha256=sha(z1),zip2_independent_receipt_sha256=sha(z2),already_proven_groups=len(done),remaining_unique_groups=542-len(done),provisional_report_backed_candidate_groups=len(candidates),report_backed_metadata_blocked_groups=blocked,other_remaining_groups=other,batch_count=len(batches),batches=[dict(batch_index=j+3,groups=v,group_count=len(v),stored_candidate_bytes=sum(z['stored_candidate_declared_bytes']for z in v),provisional_decoded_upper_bytes=sum(z['provisional_decoded_upper_bytes']for z in v),entry_count=sum(z['all_entry_count_metadata']for z in v),requires_exact_full_central_schema_plan_and_independent_static_review_before_lease=True)for j,v in enumerate(batches)],actual_additional_archive_file_reads=False,actual_additional_member_decode=False,all_prior_coverage_complete=False,global_historical_clearance=False,no_source=True,no_labels=True,no_training=True)
(D/'ZIP-REMAINING-CANDIDATE-SEQUENCE-DRAFT.json').write_bytes(canon(out));print(sha(canon(out)),len(canon(out)),len(candidates),len(blocked),len(other),len(batches),sum(x['stored_candidate_declared_bytes']for x in candidates))
print('first3',[(len(v),sum(x['provisional_decoded_upper_bytes']for x in v),v[0]['representative'],v[-1]['representative'])for v in batches[:3]])

