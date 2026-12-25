import json,pathlib,hashlib,collections,zipfile,stat,re
D=pathlib.Path('day25-expansion/agent05-quarantine-outer-inventory');R=pathlib.Path('.').resolve()
def canon(x):return json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=True).encode()+b'\n'
def sha(b):return hashlib.sha256(b).hexdigest()
raw=(D/'ARCHIVE-CONTAINER-BYTE-ALIAS-GROUPS.json').read_bytes();assert sha(raw)=='f4abe8fa7c4ef9a32926d61d144be9e4da594094acbacadc0a2d16c218fd2d01';g=json.loads(raw)
oldraw=(D/'OUTER-B1-B5-INTEGRATED-LEDGER.json').read_bytes();assert sha(oldraw)=='369da42574df712f3f0106a1a01dfb87f7460c8840e6d6fccf6374a4c8c44b09';old=json.loads(oldraw);rows={z['path']:z for z in old['files']}
z1p=(D/'E113-ZIP1-ACTUAL.json').read_bytes();z1i=(D/'E113-ZIP1-AG07-ACTUAL.json').read_bytes();assert sha(z1p)=='00f3b8a71d78ff475767b2395cbc8eaf5512055f0a801b73362dce4eb868160b'and sha(z1i)=='ed6190baaf4c982c8d2dce5799fd648fb972bbc8d68062e66a115e3d52143ca8';a=json.loads(z1p);i=json.loads(z1i);assert i['exact_member_row_equality']is True and i['member_rows_sha256']==a['member_rows_sha256'] and i['actual_member_count']==17 and i['actual_decoded_bytes']==5600395 and i['actual_legal_replay']is False and i['no_alias_dedupe_authorized']is True
def sref(rel,role):
 f=R/rel;data=f.read_bytes();return dict(path=rel,sha256=sha(data),bytes=len(data),metadata_role=role)
code_refs=[sref('gen17-night/package.py','PACKAGE_SOURCE_CODE'),sref('gen17-night/package_v2.py','PACKAGE_SOURCE_CODE'),sref('gen17-night/restore_source_archives_v1.py','ARCHIVE_VERIFY_SOURCE_CODE')]
source_candidates={}
for f in sorted((R/'gen17-night').glob('produce*.py')):
 h=sha(f.read_bytes());source_candidates[h]=str(f.relative_to(R))
driver_candidates={}
for f in sorted(list((R/'gen17-night').glob('selfplay*.cpp'))+[R/'gen17-recovery/selfplay_gen17.cpp']):
 if f.is_file():driver_candidates[sha(f.read_bytes())]=str(f.relative_to(R))
def central(k,grp):
 f=R/k;st=f.lstat();assert f.resolve()==f and stat.S_ISREG(st.st_mode)and st.st_size==grp['bytes']
 with zipfile.ZipFile(f)as z:return [dict(name=x.filename,size=x.file_size,compressed=x.compress_size,crc=x.CRC,method=x.compress_type,flag_bits=x.flag_bits,external_attr=x.external_attr,create_system=x.create_system,is_dir=x.is_dir())for x in z.infolist()]
candidates=[x for x in g['groups']if re.fullmatch(r'gen17-night/GEN17-Independent-shard-(\d+)-(\d+)-(\d+)\.zip',x['representative'])and x['representative']!='gen17-night/GEN17-Independent-shard-244501000-480-20000.zip']
candidates.sort(key=lambda x:int(re.search(r'shard-(\d+)',x['representative']).group(1)))
groups=[];skipped=[]
for grp in candidates:
 name=grp['representative'];stem=pathlib.Path(name).stem.removeprefix('GEN17-Independent-');base='gen17-night/'+stem
 try:
  rpath=base+'/REPORT.json';rep=(R/rpath).read_bytes();q=json.loads(rep);rv=rows[rpath];assert rv['independent_exact_file_digest_equality']is True and sha(rep)==rv['sha256']
  members=central(name,grp);assert all(central(k,grp)==members for k in grp['paths'])
  assert len(members)==len({x['name']for x in members})and all(not x['is_dir'] and x['method']==8 and x['flag_bits']==0 for x in members)
  st=[x for x in members if not x['name'].startswith('raw/')];assert len(st)==4 and {x['name']for x in st if x['name']in ('README.txt','MANIFEST-SHA256.json')}=={'README.txt','MANIFEST-SHA256.json'}
  pn=[x['name']for x in st if x['name'].endswith('.py')];dn=[x['name']for x in st if x['name'].endswith('.cpp')];assert len(pn)==len(dn)==1
  static={pn[0]:sref(source_candidates[q['producer_sha256']],'SOURCE_PRODUCER_CODE'),dn[0]:sref(driver_candidates[q['engine_source_sha256']],'SOURCE_GAME_DRIVER_CODE'),'README.txt':sref('gen17-night/README.txt','SOURCE_PACKAGE_DOCUMENTATION')}
  expected_raw={'raw/'+n for n in q['files']}|{'raw/REPORT.json'};assert {x['name']for x in members if x['name'].startswith('raw/')}==expected_raw
  for x in members:
   n=x['name']
   if n.startswith('raw/'):
    k=base+'/'+n[4:]
    if n.endswith('.stderr'):
     assert x['size']==0 and q['files'][n[4:]]==sha(b'')
     x.update(proposed_role='EMPTY_TELEMETRY_SUPPORT',expected_sha256=sha(b''),verified_local_ref=None,reason='exact zero byte contents and actual verified report expected empty SHA')
    else:
     v=rows[k];assert v['independent_exact_file_digest_equality']is True and v['bytes']==x['size']
     x.update(proposed_role='EXACT_LOCAL_BYTE_ALIAS_PENDING_MEMBER_HASH',expected_sha256=v['sha256'],verified_local_ref={j:v[j]for j in ('path','sha256','bytes')},underlying_role=v['proposed_role'])
   elif n in static:
    v=static[n];assert v['bytes']==x['size'];x.update(proposed_role='STATIC_NONPATH_METADATA_PENDING_INDEPENDENT_ROLE_REVIEW',expected_sha256=v['sha256'],static_metadata_ref=v)
   elif n=='MANIFEST-SHA256.json':x.update(proposed_role='TYPED_MEMBER_MANIFEST_PENDING_PARSE',expected_sha256=None)
   else:raise ValueError(n)
  total=sum(x['size']for x in members);assert total<=32*2**20 and max(x['size']for x in members)<=16*2**20
  groups.append(dict(scope_id=stem,container_group=grp,central_metadata_sha256=sha(canon([{k:v for k,v in x.items()if k in ('name','size','compressed','crc','method','flag_bits','external_attr','create_system','is_dir')}for x in members])),member_count=len(members),declared_uncompressed_bytes=total,member_size_cap=16*2**20,decoded_group_cap=32*2**20,static_member_refs=static,report_ref={k:rv[k]for k in ('path','sha256','bytes')},members=members))
 except (AssertionError,KeyError,ValueError,OSError)as e:skipped.append(dict(representative=name,metadata_reason=str(e)or type(e).__name__))
 if len(groups)==8:break
assert len(groups)==8 and sum(x['declared_uncompressed_bytes']for x in groups)<=128*2**20
out=dict(schema='AG05_ZIP_MEMBER_BATCH2_PLAN_V1',source_run=old['source_run'],status='DRAFT_ROOT_AND_INDEPENDENT_REVIEW_REQUIRED',scope_id='ZIP_BATCH2_FIRST8_REPORT_BACKED_TYPED_GROUPS',selection_rule='ascending representative report-backed seed excluding exact already proven ZIP1; first eight with static central schema raw exact report files + empty stderr, exact independently byte-verified local source refs, producer/driver static source report hash pins, README and typed manifest, bounded sizes; no actual member contents inspected',container_groups_sha256=sha(raw),prior_integrated_ledger_sha256=sha(oldraw),zip1_producer_receipt_sha256=sha(z1p),zip1_independent_receipt_sha256=sha(z1i),metadata_skipped_before_fixed_eight=skipped,groups=groups,group_count=8,container_path_count=sum(len(x['container_group']['paths'])for x in groups),member_count=sum(x['member_count']for x in groups),declared_uncompressed_bytes=sum(x['declared_uncompressed_bytes']for x in groups),decoded_batch_cap=128*2**20,maximum_cpu_threads=1,maximum_receipt_bytes=262144,maximum_wall_seconds=300,static_source_refs=code_refs,actual_member_hashes_computed=False,archive_members_decompressed=False,all_prior_coverage_complete=False,global_historical_clearance=False,no_source=True,no_labels=True,no_training=True)
(D/'ZIP-BATCH2-MEMBER-PROOF-PLAN.json').write_bytes(canon(out));print(sha(canon(out)),len(canon(out)),out['group_count'],out['container_path_count'],out['member_count'],out['declared_uncompressed_bytes'],len(skipped))
print([x['scope_id']for x in groups]);print(collections.Counter(z['proposed_role']for x in groups for z in x['members']))

