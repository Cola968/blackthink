"""Finite exact central metadata route draft only, no archive payload or raw body reads."""
import collections,hashlib,json,pathlib
P=pathlib.Path
def sha(x):return hashlib.sha256(x).hexdigest()
def canon(x):return json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=True).encode()+b'\n'
def load(n,h):
 b=P(n).read_bytes();assert sha(b)==h;return json.loads(b)
def main():
 root=P('.').resolve().parents[1]
 c=load('E119-CENTRAL-ACTUAL.json','eca7880db2e34d4bb9f0dd4b61335ef0c1b0ad624c743057a82e5c8ff17f2936')
 i=load('E119-AG07-ACTUAL.json','62e06e9554c97593a5693903bc642c597385590e0beaa7f8a66328dae5e92b96');assert i['producer_receipt_sha256']=='eca7880db2e34d4bb9f0dd4b61335ef0c1b0ad624c743057a82e5c8ff17f2936'and i['exact_all_copy_metadata_and_blocked_disposition_equality']is True and i['groups_sha256']==c['groups_sha256']==sha(canon(c['groups']))
 a=load('OUTER-B1-B5-INTEGRATED-LEDGER.json','369da42574df712f3f0106a1a01dfb87f7460c8840e6d6fccf6374a4c8c44b09')
 b=load('OUTER-ADDITIVE-MANDATORY-LEDGER.json','83f8bc1b9486f91ff3c1e34bbeff9aa15ab1a4f0b34aa64fb9d67005bcfc5eac')
 old={x['path']:x for x in a['files']+b['files']};assert len(old)==13946
 idx=collections.defaultdict(list)
 for p,x in old.items():idx[(P(p).name,x['bytes'])].append(x)
 known=load('REMAINING-110-CONTAINER-SCOPE-PLAN.json','b1dacf66b1965f32c4c974b7d14164947cf7b814630ca1cc67ffaa18d802824b')
 e121=load('E121-AG07-ACTUAL.json','4782be62797890d151d14fdcf2d54732026b2a98e9b929a80d7b46ae585fe5b5')
 assert e121['exact_member_row_equality']is True and e121['actual_member_count']==4
 def stat_candidate(p,n):
  f=root/p
  try:return f.resolve()==f and f.is_file()and not f.is_symlink()and f.stat().st_size==n
  except OSError:return False
 groups=[]
 for g in sorted(c['groups'],key=lambda x:((x['representative_central'] or {}).get('declared_decoded_bytes',10**30),x['container_sha256'])):
  if g['container_sha256']==e121['container_sha256']:continue
  if g['status']!='CENTRAL_TUPLES_EXACT_MEMBER_PROOF_PENDING':
   groups.append(dict(container_sha256=g['container_sha256'],paths=g['paths'],route='CENTRAL_UNSUPPORTED_GROUP_BLOCK_RETAINED',central_group_sha256=sha(canon(g)),issue_count=sum(bool(r['issues']) for r in (g['representative_central']or{}).get('rows',[])),all_member_roles_unresolved=True));continue
  z=g['representative_central'];archive=P(g['paths'][0]);parent=archive.parent;prefix=parent/archive.stem
  candidates=[];counts=collections.Counter();nbytes=collections.Counter()
  for r in z['rows']:
   n=r['name'];size=r['decoded'];name=P(n)
   # Exact finite locations only; no recursive corpus discovery.
   paths=sorted({str(parent/name),str(prefix/name),str(name)})
   direct=[p for p in paths if stat_candidate(p,size)]
   prior=[p for p in direct if p in old and old[p]['bytes']==size]
   suffix=[x['path']for x in idx[(name.name,size)]if x['path']==n or x['path'].endswith('/'+n)]
   if prior:route='DIRECT_LOCAL_PRIOR_BYTE_REF_CANDIDATE'
   elif suffix:route='PRIOR_NAME_SIZE_SUFFIX_CANDIDATE_UNCONFIRMED'
   elif direct:route='DIRECT_LOCAL_STAT_ONLY_REQUIRES_PROVENANCE'
   elif name.name in ('MANIFEST-SHA256.json','manifest-sha256.json','MANIFEST.json','SOURCE_MANIFEST.json','SHA256SUMS'):route='TYPED_MANIFEST_SCHEMA_CANDIDATE_UNCONFIRMED'
   else:route='UNRESOLVED_NO_FINITE_LOCAL_MATCH'
   counts[route]+=1;nbytes[route]+=size
   candidates.append(dict(name=n,bytes=size,route=route,direct_local_stat_paths=direct,prior_exact_name_size_suffix_count=len(suffix),prior_exact_name_size_suffix_sha256=sha(canon(sorted(suffix))),prior_direct_refs=[dict(path=p,sha256=old[p]['sha256'],bytes=size,role=old[p].get('proposed_role'))for p in prior]))
  groups.append(dict(container_sha256=g['container_sha256'],paths=g['paths'],route='PARSED_STANDARD_ALL_MEMBER_ROLES_UNRESOLVED',central_group_sha256=sha(canon(g)),member_count=z['row_count'],decoded_bytes=z['declared_decoded_bytes'],route_counts=dict(counts),route_bytes=dict(nbytes),member_candidates_sha256=sha(canon(candidates)),candidate_members=candidates,all_member_roles_unresolved=True))
 tar=[]
 for g in known['groups']:
  if g['format']!='NON_ZIP_ARCHIVE':continue
  p=P(g['representative']);d=root/p.parent
  route='CHECKPOINT_PROVENANCE_FIRST'if 'MODEL-CHECKPOINT-BACKUP' in p.name else 'TRUE20K_BACKUP_SCOPE'if '/true20k-scale/'in str(p)else'OTHER_RESEARCH_BUNDLE_SCOPE'
  hints=[]
  for n in ('REPORT.json','MANIFEST.json','manifest.json','SHA256SUMS','README.md','RESULT.json','BACKUP-MANIFEST.json'):
   f=d/n
   if f.is_file()and not f.is_symlink()and f.resolve()==f:
    rel=str(f.relative_to(root));hints.append(dict(path=rel,bytes=f.stat().st_size,prior_sha256=old.get(rel,{}).get('sha256')))
  tar.append(dict(container_sha256=g['container_sha256'],paths=g['paths'],compressed_bytes=g['bytes'],route=route,finite_sibling_metadata_stat_candidates=hints,all_member_roles_unresolved=True,actual_archive_listing=False))
 assert len(groups)==63 and sum(g['route']=='PARSED_STANDARD_ALL_MEMBER_ROLES_UNRESOLVED'for g in groups)==61 and len(tar)==46
 result=dict(schema='AG05_REMAINING_ARCHIVE_METADATA_ROUTING_DRAFT_V1',source_run=c['source_run'],status='ALL_MEMBER_ROLES_UNRESOLVED_NO_ARCHIVE_READ',source_central_receipt_sha256=i['producer_receipt_sha256'],source_independent_central_sha256='62e06e9554c97593a5693903bc642c597385590e0beaa7f8a66328dae5e92b96',already_scoped_e121_group_sha256=e121['container_sha256'],standard_zip_groups=61,nested_or_unsupported_zip_groups=2,nonzip_groups=46,zip_groups=groups,nonzip_groups_detail=tar,all_original_path_refs_retained=True,no_archive_body_read=True,no_archive_decode=True,no_legal_replay=True,all_prior_coverage_complete=False,global_historical_clearance=False,no_source=True,no_labels=True,no_training=True)
 raw=canon(result);assert len(raw)<2**20
 with P('REMAINING-ARCHIVE-METADATA-ROUTING-DRAFT.json').open('xb')as f:f.write(raw)
 print(len(raw),sha(raw));print('routes',collections.Counter({k:sum(g.get('route_counts',{}).get(k,0)for g in groups)for k in {k for g in groups for k in g.get('route_counts',{})}}))
if __name__=='__main__':main()
