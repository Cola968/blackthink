#!/usr/bin/env python3
"""Independent exact ZIP member proof, fixed SCOUT or REALIZED. No legal replay or extraction."""
import argparse,datetime as dt,hashlib,os,pathlib,resource,time,zipfile
import verify_zip1 as v
import verify_zip_other_central as oc
P=pathlib.Path;req=v.req;sha=v.digest;canon=v.canon
RUN=v.RUN;FOLDER='day25-expansion/agent05-quarantine-outer-inventory/'
CASES={'SCOUT':('1817240e112665acc32599919cfbeb0c0d33f47b52ae3878e3f4c9b67b9db10a',9,70526),'REALIZED':('ea440d5c95459a0f6c0c84eaffba75303b63c9b2a744f0f58a934462f5d7f365',8,351874)}
PINS={'central':'eca7880db2e34d4bb9f0dd4b61335ef0c1b0ad624c743057a82e5c8ff17f2936','independent_central':'62e06e9554c97593a5693903bc642c597385590e0beaa7f8a66328dae5e92b96','runner':'30931181212dc208ae2eeb685808e94f4ea39c44c6f31e8c8680d26b7f9b9eef','groups':'f4abe8fa7c4ef9a32926d61d144be9e4da594094acbacadc0a2d16c218fd2d01','b3_plan':'0e7c86bd67b609bb3af266a79c2cfeffd2362870ad0da418e7de1138e87390e1','prior_ledger':'369da42574df712f3f0106a1a01dfb87f7460c8840e6d6fccf6374a4c8c44b09','additive_ledger':'83f8bc1b9486f91ff3c1e34bbeff9aa15ab1a4f0b34aa64fb9d67005bcfc5eac'}
FILES={'central':'E119-CENTRAL-ACTUAL.json','independent_central':'E119-AG07-ACTUAL.json','runner':'zip_other_parity_member.py','groups':'ARCHIVE-CONTAINER-BYTE-ALIAS-GROUPS.json','b3_plan':'HASH-B3-PLAN.json','prior_ledger':'OUTER-B1-B5-INTEGRATED-LEDGER.json','additive_ledger':'OUTER-ADDITIVE-MANDATORY-LEDGER.json'}
CENTRAL_HELPER='b2e6a7da8fa4b644c33757489d89a98f9335fbd8e82591d5141f36aa72a6a826';ZIP_HELPER='b033ec4fb56478566ef0cb4a1569c1e7081fb3a17e01f976ce402497ea5a3b8f';PRODUCER_HELPER='ca5960cc291ebac4373def89cc23f217acf89ed5f98bb979b0e950f70877ccb2'
def scope(case):return 'ZIP_OTHER_'+case+'_PARITY_TYPED'
def review_doc(case):
 plan,count,total=CASES[case]
 return dict(schema='AG07_ZIP_OTHER_PARITY_TYPED_MEMBER_STATIC_REVIEW_V1',agent='AG07',source_run=RUN,scope_id=scope(case),runner_sha256=PINS['runner'],plan_sha256=plan,central_receipt_sha256=PINS['central'],independent_central_receipt_sha256=PINS['independent_central'],first_member_helper_sha256=PRODUCER_HELPER,exact_group_2_copies_member_count=count,exact_group_decoded_bytes=total,local_prior_and_source_metadata_refs_reviewed=True,typed_report_sha_relationships_reviewed=True,typed_member_manifest_schema_reviewed=True,all_source_code_and_raw_prefix_semantic_obligations_retained=True,no_actual_member_read_yet=True,no_legal_replay=True,no_source=True,no_labels=True,no_training=True,global_historical_clearance=False)
def stream(z,central,refs,report_name,fields,cap,guard):
 infos=z.infolist();req(len(infos)==len(central)==len(refs)and len({i.filename for i in infos})==len(infos),'exact unique member count');result=[];total=0;manifest=None;report=None
 for i,m,r in zip(infos,central,refs):
  req(i.filename==i.orig_filename==m['name']==r['name']and i.file_size==m['decoded']==r['bytes']and i.compress_size==m['compressed']and i.CRC==m['crc']and i.compress_type==m['method']==8 and i.flag_bits==m['flags']==0 and i.external_attr==m['external_attr']and i.header_offset==m['local_header_offset']and m['issues']==[]and not i.is_dir(),'exact prior central tuple')
  h=hashlib.sha256();n=0;buf=bytearray()if i.filename in ('MANIFEST-SHA256.json',report_name)else None
  with z.open(i)as f:
   for b in iter(lambda:f.read(2048),b''):
    guard();n+=len(b);total+=len(b);req(n<=r['bytes']and total<=cap,'decoded byte cap');h.update(b)
    if buf is not None:buf.extend(b);req(len(buf)<=65536,'typed metadata cap')
  d=h.hexdigest();ref=r['expected_ref'];req(n==r['bytes'],'exact member bytes')
  if i.filename=='MANIFEST-SHA256.json':
   req(ref is None and r['proposed_role']=='TYPED_EXACT_MEMBER_DIGEST_MANIFEST_PENDING','typed manifest plan');manifest=v.decode(bytes(buf));role='TYPED_MEMBER_MANIFEST_EXACT'
  else:
   req(ref is not None and d==ref['sha256']and n==ref['bytes'],'exact local byte alias')
   role={'EXACT_PRIOR_BYTE_ALIAS_PENDING_MEMBER_HASH':'EXACT_PRIOR_BYTE_ALIAS_ROLE_RETAINED','LOCAL_TYPED_REPORT_BYTE_ALIAS_PENDING':'TYPED_REPORT_LOCAL_BYTE_ALIAS_ROLE_PENDING','LOCAL_SOURCE_CODE_BYTE_ALIAS_ONLY_PENDING':'SOURCE_CODE_EXACT_BYTE_ALIAS_SEMANTIC_SCOPE_PENDING'}[r['proposed_role']]
   if i.filename==report_name:report=v.decode(bytes(buf))
  result.append(dict(name=i.filename,bytes=n,sha256=d,role=role,expected_ref=ref))
 req(total==cap and manifest=={r['name']:r['sha256']for r in result if r['name']!='MANIFEST-SHA256.json'}and type(report)is dict and all(canon(report[k])==canon(x)for k,x in fields.items()),'exact typed manifest/report fields')
 return result,total
def main():
 a=argparse.ArgumentParser()
 for k in ('root','review','producer-lease','producer-receipt','producer-exit','verification-lease','verification-lease-sha256','out'):a.add_argument('--'+k,required=True)
 a.add_argument('--case',choices=tuple(CASES),required=True);q=a.parse_args();root=P(q.root).resolve();case=q.case;ps,count,total=CASES[case]
 names={k:FOLDER+n for k,n in FILES.items()};names.update(plan=FOLDER+'ZIP-OTHER-'+case+'-PARITY-MEMBER-PLAN.json',review=q.review,producer_lease=q.producer_lease,producer_receipt=q.producer_receipt,producer_exit=q.producer_exit,verification_lease=q.verification_lease)
 raw={k:v.path(root,n).read_bytes()for k,n in names.items()}
 for k,h in dict(PINS,plan=ps).items():req(sha(raw[k])==h,'exact static pin '+k)
 req(canon(v.decode(raw['review']))==canon(review_doc(case)) and raw['producer_exit']==b'0\n'and sha(raw['verification_lease'])==q.verification_lease_sha256,'exact review/producer actual terminal/root lease')
 req(sha(P(v.__file__).read_bytes())==ZIP_HELPER and sha(P(oc.__file__).read_bytes())==CENTRAL_HELPER,'own exact independent helper')
 pins={k+'_sha256':sha(raw[k])for k in names if k!='verification_lease'};pins.update(verifier_sha256=sha(P(__file__).read_bytes()),independent_central_helper_sha256=CENTRAL_HELPER,independent_zip_helper_sha256=ZIP_HELPER)
 l=v.decode(raw['verification_lease']);lo=dt.datetime.fromisoformat(l['issued_utc']);hi=dt.datetime.fromisoformat(l['expires_utc'])
 expected=dict(schema='AG07_ZIP_OTHER_PARITY_TYPED_MEMBER_TERMINAL_VERIFICATION_LEASE_V1',coordinator='Ram Dotman',source_run=RUN,scope_id=scope(case),lease_id=l['lease_id'],issued_utc=l['issued_utc'],expires_utc=l['expires_utc'],bindings=pins,producer_exit=0,no_active_member_hash_process=True,no_other_heavy_jobs=True,max_cpu_threads=1,max_receipt_bytes=16384,max_rss_bytes=256*2**20,decoded_cap=total,exact_member_count=count,exclusive_member_hash_only=True,actual_legal_replay_authorized=False,source_generation_authorized=False,labels_authorized=False,training_authorized=False,global_historical_clearance=False,pc_off=True,budget_eur=0)
 req(canon(l)==canon(expected) and lo.utcoffset()==hi.utcoffset()==dt.timedelta(0)and lo<=v.now()<hi and 0<(hi-lo).total_seconds()<=300 and type(l['lease_id'])is str and l['lease_id'].startswith('DOT-') and len(os.sched_getaffinity(0))==1,'exact current independent lease')
 resource.setrlimit(resource.RLIMIT_AS,(256*2**20,256*2**20));resource.setrlimit(resource.RLIMIT_CPU,(300,301));start=time.monotonic();deadline=start+(hi-v.now()).total_seconds()
 def guard():
  req(v.now()<hi and time.monotonic()<deadline,'absolute deadline');sv=os.statvfs(root);req(sv.f_bavail*sv.f_frsize>=3017867264+64*2**20+2**20,'storage floor')
 plan,cent,ind,gg,b3,prior,add,prod,pl=(v.decode(raw[k])for k in ('plan','central','independent_central','groups','b3_plan','prior_ledger','additive_ledger','producer_receipt','producer_lease'))
 req(ind['producer_receipt_sha256']==PINS['central']and ind['groups_sha256']==cent['groups_sha256']==sha(canon(cent['groups']))and ind['exact_all_copy_metadata_and_blocked_disposition_equality']is True and ind['member_payload_bytes_read']==0,'exact E119 pair')
 old={x['path']:x for x in prior['files']+add['files']};req(len(old)==13946,'exact prior inventory')
 for n in ('E119-CENTRAL-EXIT.txt','E119-AG07-EXIT.txt'):req(v.path(root,FOLDER+n).read_bytes()==b'0\n','actual prior exit')
 g=next(x for x in cent['groups']if x['container_sha256']==plan['group']['container_sha256']);req(g==plan['group']and g['status']=='CENTRAL_TUPLES_EXACT_MEMBER_PROOF_PENDING'and len(g['paths'])==2 and plan['member_count']==count and plan['decoded_bytes']==total and plan['scope_id']==scope(case),'exact fixed case')
 orig=next(x for x in gg['groups']if x['sha256']==g['container_sha256']);req(orig['paths']==g['paths']==prod['all_container_path_refs_retained']and orig['format']=='ZIP'and prod['container_sha256']==orig['sha256'],'exact container group')
 refs=plan['member_plan']
 for ref in [r['expected_ref']for r in refs if r['proposed_role']=='EXACT_PRIOR_BYTE_ALIAS_PENDING_MEMBER_HASH']+plan['external_prior_refs']:
  z=old[ref['path']];req((z['sha256'],z['bytes'],z['proposed_role'])==(ref['sha256'],ref['bytes'],ref['prior_role'])and z['independent_exact_file_digest_equality']is True,'exact prior role retained')
 pb=dict(runner_sha256=PINS['runner'],plan_sha256=ps,central_receipt_sha256=PINS['central'],independent_central_receipt_sha256=PINS['independent_central'],first_member_helper_sha256=PRODUCER_HELPER,prior_ledger_sha256=PINS['prior_ledger'],additive_ledger_sha256=PINS['additive_ledger'],static_review_sha256=pins['review_sha256'])
 req(prod['schema']=='AG05_ZIP_OTHER_PARITY_TYPED_MEMBER_RECEIPT_V1'and prod['source_run']==RUN and prod['scope_id']==scope(case)and prod['status']=='SCOPED_EXACT_MEMBER_BYTES_REVIEW_PENDING_SEMANTIC_BLOCK'and prod['bindings']==pl['bindings']==pb and prod['root_lease_sha256']==pins['producer_lease_sha256'],'exact producer receipt')
 for k in ('all_prior_coverage_complete','global_historical_clearance','actual_legal_replay','external_prior_refs_rehashed'):req(prod[k]is False,'producer scope '+k)
 for k in ('all_members_exact_byte_or_typed_manifest','typed_manifest_exact','typed_report_fields_exact','all_prior_raw_and_prefix_roles_retained','all_source_code_semantic_path_obligations_retained','report_claims_not_recomputed','no_extraction','no_alias_dedupe_authorized','no_source','no_labels','no_training'):req(prod[k]is True,'producer scope '+k)
 req(prod['external_prior_refs']==plan['external_prior_refs'] and prod['equalgame_package_py_size_mismatch_unresolved']==plan['equalgame_package_py_size_mismatch_unresolved']==dict(archive_member_bytes=1316,current_local_bytes=1349),'explicit unresolved obligations')
 stats={x['path']:x for x in b3['files']};ledger={};meter=[0]
 def stamp(x):return tuple(x[k]for k in ('dev','inode','mode','bytes','mtime_ns','ctime_ns'))
 for n in g['paths']:
  f=v.path(root,n);req(v.ident(f.stat())==stamp(stats[n]),'exact B3 stat');v.read_hash(root,dict(path=n,sha256=orig['sha256'],bytes=orig['bytes']),hi,ledger);req(oc.read_meta(f,stamp(stats[n]),guard,meter)==g['representative_central'],'renew independent central metadata')
 for r in refs:
  ref=r['expected_ref']
  if ref is None:continue
  f=v.path(root,ref['path']);req(v.ident(f.stat())==stamp(r['stat']),'exact local ref stat');v.read_hash(root,ref,hi,ledger)
 f=v.path(root,g['paths'][0]);fd,st=v.open_checked(f,orig['bytes'])
 with fd:
  req(st==ledger[g['paths'][0]],'representative fd')
  with zipfile.ZipFile(fd)as z:rows,n=stream(z,g['representative_central']['rows'],refs,plan['report_name'],plan['report_exact_fields'],total,guard)
  req(v.ident(os.fstat(fd.fileno()))==st,'representative drift')
 req(canon(rows)==canon(prod['member_rows'])and sha(canon(rows))==prod['member_rows_sha256']and n==prod['actual_decoded_bytes']==total and prod['actual_member_count']==count,'exact whole member ledger')
 def terminal():
  guard()
  for name,s in ledger.items():req(v.ident(v.path(root,name).stat())==s,'terminal identity drift')
  for k in names:req(v.path(root,names[k]).read_bytes()==raw[k],'terminal control drift')
  guard()
 terminal();out=root/q.out;req(out.parent==root/FOLDER and not out.exists()and not out.is_symlink(),'fresh scoped output')
 receipt=dict(schema='AG07_ZIP_OTHER_PARITY_TYPED_MEMBER_TERMINAL_INDEPENDENT_V1',agent='AG07',source_run=RUN,scope_id=scope(case),status='SCOPED_EXACT_MEMBER_BYTES_INDEPENDENT_SEMANTIC_BLOCK',bindings=pins,producer_receipt_sha256=pins['producer_receipt_sha256'],verification_lease_sha256=sha(raw['verification_lease']),exclusive_verification_lease=l['lease_id'],container_sha256=orig['sha256'],all_container_path_refs_retained=g['paths'],actual_member_count=count,actual_decoded_bytes=total,member_rows_sha256=sha(canon(rows)),exact_member_row_equality=True,typed_manifest_exact=True,typed_report_fields_exact=True,external_prior_refs=plan['external_prior_refs'],external_prior_refs_rehashed=False,all_prior_raw_and_prefix_roles_retained=True,all_source_code_semantic_path_obligations_retained=True,report_claims_not_recomputed=True,equalgame_package_py_size_mismatch_unresolved=plan['equalgame_package_py_size_mismatch_unresolved'],actual_legal_replay=False,no_extraction=True,no_alias_dedupe_authorized=True,all_prior_coverage_complete=False,global_historical_clearance=False,source_generation_authorized=False,labels_authorized=False,training_authorized=False,wall_s=time.monotonic()-start)
 bb=canon(receipt);req(len(bb)<=16384,'receipt cap')
 with out.open('xb')as f:f.write(bb);f.flush();os.fsync(f.fileno())
 req(out.read_bytes()==bb,'readback');terminal();print(sha(bb))
if __name__=='__main__':main()
