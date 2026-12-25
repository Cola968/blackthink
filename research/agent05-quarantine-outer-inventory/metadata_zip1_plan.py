import json,pathlib,hashlib,collections,zipfile,stat
D=pathlib.Path('day25-expansion/agent05-quarantine-outer-inventory');R=pathlib.Path('.').resolve()
def canon(x):return json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=True).encode()+b'\n'
def sha(b):return hashlib.sha256(b).hexdigest()
raw=(D/'OUTER-B1-B5-INTEGRATED-LEDGER.json').read_bytes();assert sha(raw)=='369da42574df712f3f0106a1a01dfb87f7460c8840e6d6fccf6374a4c8c44b09';old=json.loads(raw);rows={z['path']:z for z in old['files']}
b6=(D/'E111-B6-AG07-ACTUAL.json').read_bytes();assert sha(b6)=='d8493695c7089282edd386aa1ed86bad614e07d41415796eebb16799c9ab54ab';i=json.loads(b6);assert i['independent_exact_file_digest_equality']is True and i['file_count']==11 and i['actual_legal_paths_replayed']is False
m=json.loads((D/'OUTER-METADATA-DRAFT.json').read_bytes());zm=m['zip_central_directory_metadata'];g=collections.defaultdict(list)
for z in old['files']:
 if z['scope']=='ARCHIVES':
  assert z['independent_exact_file_digest_equality']is True
  g[z['sha256'],z['bytes']].append(z['path'])
groups=[]
for (h,n),paths in sorted(g.items()):
 paths=sorted(paths);iszip=paths[0]in zm
 if iszip:assert all(k in zm for k in paths)and len({zm[k]['candidate_member_metadata_sha256']for k in paths})==1
 groups.append(dict(sha256=h,bytes=n,paths=paths,representative=paths[0],format='ZIP'if iszip else'NON_ZIP_ARCHIVE',all_container_byte_digests_independently_verified=True,exact_container_sha_size_group=True,member_alias_proof_complete=False,no_global_dedupe_authorized=True))
assert len(groups)==542 and sum(len(g['paths'])for g in groups)==1019 and sum(g['bytes']for g in groups)==2144846073
out=dict(schema='AG05_ARCHIVE_CONTAINER_BYTE_ALIAS_GROUPS_V1',source_run=old['source_run'],status='EXACT_INDEPENDENT_CONTAINER_BYTE_GROUPS_ONLY_MEMBER_PROOF_PENDING',b1_b5_integrated_ledger_sha256=sha(raw),b6_independent_receipt_sha256=sha(b6),group_count=542,archive_ref_count=1019,duplicate_path_refs=477,total_archive_bytes=sum(g['bytes']*len(g['paths'])for g in groups),unique_container_bytes=sum(g['bytes']for g in groups),all_original_path_refs_retained=True,no_global_dedupe_authorized=True,all_member_paths_reviewed=False,all_prior_coverage_complete=False,global_historical_clearance=False,no_source=True,no_labels=True,no_training=True,groups=groups,groups_sha256=sha(canon(groups)))
(D/'ARCHIVE-CONTAINER-BYTE-ALIAS-GROUPS.json').write_bytes(canon(out));groups_sha=sha(canon(out));print('groups',groups_sha,len(canon(out)))
# Fixed earliest report-backed 480-attempt own-source archive, selected before member contents.
audit=next(x for x in groups if x['representative']=='gen17-night/GEN17-Independent-shard-244501000-480-20000.zip')
assert len(audit['paths'])==3 and audit['bytes']==1165138
def central(k):
 f=R/k;st=f.lstat();assert f.resolve()==f and stat.S_ISREG(st.st_mode)and st.st_size==audit['bytes']
 with zipfile.ZipFile(f)as z:
  return [dict(name=x.filename,size=x.file_size,compressed=x.compress_size,crc=x.CRC,method=x.compress_type,flag_bits=x.flag_bits,external_attr=x.external_attr,create_system=x.create_system,is_dir=x.is_dir())for x in z.infolist()]
members=central(audit['representative']);assert all(central(k)==members for k in audit['paths'])
assert len(members)==17 and len({x['name']for x in members})==17
base='gen17-night/shard-244501000-480-20000'
report=R/base/'REPORT.json';q=json.loads(report.read_bytes());assert sha(report.read_bytes())==rows[str(report.relative_to(R))]['sha256']
def sref(rel,role):
 f=R/rel;data=f.read_bytes();return dict(path=rel,sha256=sha(data),bytes=len(data),metadata_role=role)
static={'produce.py':sref('gen17-night/produce.py','SOURCE_PRODUCER_CODE'), 'driver.cpp':sref('gen17-recovery/selfplay_gen17.cpp','SOURCE_GAME_DRIVER_CODE'),'README.txt':sref('gen17-night/README.txt','SOURCE_PACKAGE_DOCUMENTATION')}
assert static['produce.py']['sha256']==q['producer_sha256'] and static['driver.cpp']['sha256']==q['engine_source_sha256']
source_refs=[sref('gen17-night/package.py','PACKAGE_SOURCE_CODE'),sref('gen17-night/restore_source_archives_v1.py','ARCHIVE_VERIFY_SOURCE_CODE')]
for member in members:
 n=member['name']
 if n.startswith('raw/') and n[len('raw/'):]in q['files']|{'REPORT.json':None}:
  k=base+'/'+n[len('raw/'):]
  if n.endswith('.stderr'):
   assert member['size']==0 and q['files'][n[len('raw/'):]]==sha(b'')
   member.update(proposed_role='EMPTY_TELEMETRY_SUPPORT',expected_sha256=sha(b''),verified_local_ref=None,reason='exact zero byte contents and independently verified report expected empty SHA; no local stderr alias assumed')
  else:
   v=rows[k];assert v['independent_exact_file_digest_equality']is True and v['bytes']==member['size']
   member.update(proposed_role='EXACT_LOCAL_BYTE_ALIAS_PENDING_MEMBER_HASH',expected_sha256=v['sha256'],verified_local_ref={j:v[j]for j in ('path','sha256','bytes')},underlying_role=v['proposed_role'])
 elif n in static:
  v=static[n];assert v['bytes']==member['size']
  member.update(proposed_role='STATIC_NONPATH_METADATA_PENDING_INDEPENDENT_ROLE_REVIEW',expected_sha256=v['sha256'],static_metadata_ref=v)
 elif n=='MANIFEST-SHA256.json':member.update(proposed_role='TYPED_MEMBER_MANIFEST_PENDING_PARSE',expected_sha256=None)
 else:raise ValueError(n)
total=sum(x['size']for x in members);assert total<8*2**20 and max(x['size']for x in members)<4*2**20
plan=dict(schema='AG05_ZIP_MEMBER_PROOF_PLAN_V1',source_run=old['source_run'],status='DRAFT_ROOT_AND_INDEPENDENT_REVIEW_REQUIRED',scope_id='ZIP1_GEN17_244501000_480_20000',selection_rule='lowest-seed report-backed 480-attempt own-source archive group; fixed before member content inspection, same full SHA+size exact container group',container_groups_sha256=groups_sha,container_group=audit,central_metadata_sha256=sha(canon([{k:v for k,v in x.items()if k in ('name','size','compressed','crc','method','flag_bits','external_attr','create_system','is_dir')}for x in members])),member_count=len(members),declared_uncompressed_bytes=total,member_size_cap=4*2**20,decoded_total_cap=8*2**20,maximum_cpu_threads=1,maximum_receipt_bytes=65536,maximum_wall_seconds=300,static_source_refs=source_refs,static_member_refs=static,report_ref={k:rows[str(report.relative_to(R))][k]for k in ('path','sha256','bytes')},members=members,actual_member_hashes_computed=False,archive_members_decompressed=False,all_prior_coverage_complete=False,global_historical_clearance=False,no_source=True,no_labels=True,no_training=True)
(D/'ZIP1-MEMBER-PROOF-PLAN.json').write_bytes(canon(plan));print('zip1 plan',sha(canon(plan)),len(canon(plan)),total,collections.Counter(x['proposed_role']for x in members))

