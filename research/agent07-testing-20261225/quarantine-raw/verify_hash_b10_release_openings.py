#!/usr/bin/env python3
"""Independent B10 three explicit historical opening byte hashes. Never parse opening rows."""
import argparse,ast,datetime as dt,hashlib,os,pathlib,resource,time
import verify_zip1 as v
P=pathlib.Path;sha=v.digest;canon=v.canon;req=v.req
RUN=v.RUN;SCOPE='B10_RELEASE_CHECK_THREE_EXPLICIT_OPENING_FILES';FOLDER='day25-expansion/agent05-quarantine-outer-inventory/'
PINS={'plan':'a70a13e0afd37da84fab8419078e01670001c98cef94b7f20ed11d3350874a7b','runner':'daeaabb15c0d5f839b1273ae09b44c0c7e0e951ca9adaaae1d7eb4e082ac65ba','prior_ledger':'369da42574df712f3f0106a1a01dfb87f7460c8840e6d6fccf6374a4c8c44b09','additive_ledger':'83f8bc1b9486f91ff3c1e34bbeff9aa15ab1a4f0b34aa64fb9d67005bcfc5eac'}
FILES={'plan':'HASH-B10-RELEASE-CHECK-OPENINGS-PLAN.json','runner':'hash_b10_release_openings.py','prior_ledger':'OUTER-B1-B5-INTEGRATED-LEDGER.json','additive_ledger':'OUTER-ADDITIVE-MANDATORY-LEDGER.json'}
HELPER='b033ec4fb56478566ef0cb4a1569c1e7081fb3a17e01f976ce402497ea5a3b8f';PROD_HELPER='eab20ad36cb11fd74c68ff07e1e26328c9f02a798e8d1fb7f11bdaca8a39f282'
def review_doc():
 return dict(schema='AG07_B10_RELEASE_OPENINGS_HASH_STATIC_REVIEW_V1',agent='AG07',source_run=RUN,scope_id=SCOPE,runner_sha256=PINS['runner'],plan_sha256=PINS['plan'],b8_helper_sha256=PROD_HELPER,exact_three_explicit_source_refs_reviewed=True,exact_git_blob_header_sha1_reviewed=True,filtered_report_sha256_reviewed=True,excluded_csv_outside_scope=True,hash_only_no_row_parsing=True,no_actual_hash_yet=True,no_legal_replay=True,no_source=True,no_labels=True,no_training=True,global_historical_clearance=False)
def validate(plan,report,source,prior,add):
 old={x['path']:x for x in prior['files']+add['files']};refs=plan['files'];req(len(old)==13946 and len(refs)==plan['file_count']==3 and sum(x['bytes']for x in refs)==plan['total_bytes']==47763 and len({r['path']for r in refs})==3 and all(r['path']not in old for r in refs),'exact separate 3 historical refs')
 r=plan['source_report_ref'];o=old[r['path']];req(o['sha256']==r['sha256']and o['bytes']==r['bytes']and o['independent_exact_file_digest_equality']is True,'old report pin')
 code=ast.parse(source.decode('utf-8'));values=[ast.literal_eval(node.value)for node in code.body if isinstance(node,ast.Assign)and any(isinstance(t,ast.Name)and t.id=='REVIEWED'for t in node.targets)]
 expected={P(r['path']).stem:r['expected_git_blob_sha1']for r in refs if r['expected_git_blob_sha1']is not None};req(len(expected)==2 and values==[expected]and report['source_git_blobs']==expected and report['pinned_source_commit']==plan['source_commit']and report['remaining']==386 and report['excluded']==14,'exact code/report Git pins')
 fs=[r for r in refs if r['expected_sha256']is not None];req(len(fs)==1 and fs[0]['expected_sha256']==report['filtered_sha256']and all((r['expected_sha256']is None)!=(r['expected_git_blob_sha1']is None)for r in refs),'one SHA256 and two Git blobs')
 req(plan['excluded_opening_rows_csv_archive_member_gap']['path']not in {r['path']for r in refs},'CSV excluded')
 return refs
def row(ref,b):
 d=sha(b);g=hashlib.sha1(b'blob '+str(len(b)).encode('ascii')+b'\0'+b).hexdigest()
 req(len(b)==ref['bytes']and (ref['expected_sha256']is None or d==ref['expected_sha256'])and (ref['expected_git_blob_sha1']is None or g==ref['expected_git_blob_sha1']),'exact expected hash')
 return dict(path=ref['path'],bytes=len(b),sha256=d,git_blob_sha1=g,expected_sha256=ref['expected_sha256'],expected_git_blob_sha1=ref['expected_git_blob_sha1'],expected_sha256_matched=ref['expected_sha256']is not None,expected_git_blob_matched=ref['expected_git_blob_sha1']is not None,proposed_role=ref['proposed_role'])
def main():
 a=argparse.ArgumentParser()
 for k in ('root','review','producer-lease','producer-receipt','producer-exit','verification-lease','verification-lease-sha256','out'):a.add_argument('--'+k,required=True)
 q=a.parse_args();root=P(q.root).resolve()
 names={k:FOLDER+n for k,n in FILES.items()};names.update(review=q.review,producer_lease=q.producer_lease,producer_receipt=q.producer_receipt,producer_exit=q.producer_exit,verification_lease=q.verification_lease)
 raw={k:v.path(root,n).read_bytes()for k,n in names.items()}
 for k,h in PINS.items():req(sha(raw[k])==h,'exact static pin '+k)
 req(canon(v.decode(raw['review']))==canon(review_doc()) and raw['producer_exit']==b'0\n'and sha(raw['verification_lease'])==q.verification_lease_sha256 and sha(P(v.__file__).read_bytes())==HELPER,'exact static review/actual producer exit/helper')
 pins={k+'_sha256':sha(raw[k])for k in names if k!='verification_lease'};pins.update(verifier_sha256=sha(P(__file__).read_bytes()),independent_hash_helper_sha256=HELPER)
 l=v.decode(raw['verification_lease']);lo=dt.datetime.fromisoformat(l['issued_utc']);hi=dt.datetime.fromisoformat(l['expires_utc'])
 expected=dict(schema='AG07_B10_RELEASE_OPENINGS_HASH_ONLY_TERMINAL_VERIFICATION_LEASE_V1',coordinator='Ram Dotman',source_run=RUN,scope_id=SCOPE,lease_id=l['lease_id'],issued_utc=l['issued_utc'],expires_utc=l['expires_utc'],bindings=pins,producer_exit=0,no_active_hash_process=True,no_other_heavy_jobs=True,max_cpu_threads=1,max_receipt_bytes=16384,max_rss_bytes=256*2**20,exact_raw_file_count=3,max_raw_bytes=47763,exclusive_hash_only=True,actual_row_parsing_authorized=False,actual_legal_replay_authorized=False,source_generation_authorized=False,labels_authorized=False,training_authorized=False,global_historical_clearance=False,pc_off=True,budget_eur=0)
 req(canon(l)==canon(expected) and lo.utcoffset()==hi.utcoffset()==dt.timedelta(0)and lo<=v.now()<hi and 0<(hi-lo).total_seconds()<=300 and type(l['lease_id'])is str and l['lease_id'].startswith('DOT-') and len(os.sched_getaffinity(0))==1,'exact current independent lease')
 resource.setrlimit(resource.RLIMIT_AS,(256*2**20,256*2**20));resource.setrlimit(resource.RLIMIT_CPU,(300,301));start=time.monotonic();deadline=start+(hi-v.now()).total_seconds()
 def guard():
  req(v.now()<hi and time.monotonic()<deadline,'absolute deadline');sv=os.statvfs(root);req(sv.f_bavail*sv.f_frsize>=3017867264+64*2**20+2**20,'storage floor')
 plan,prior,add,prod,pl=(v.decode(raw[k])for k in ('plan','prior_ledger','additive_ledger','producer_receipt','producer_lease'))
 ledger={}
 def read(r):
  guard();f=v.path(root,r['path']);s=tuple(r[k]for k in ('dev','inode','mode','bytes','mtime_ns','ctime_ns'));fd,st=v.open_checked(f,r['bytes'])
  with fd:req(st==s,'exact frozen identity');b=fd.read(r['bytes']+1);req(len(b)==r['bytes']and v.ident(os.fstat(fd.fileno()))==s,'bounded fd identity')
  req(v.ident(f.stat())==s,'file identity');ledger[r['path']]=s;return b
 rr=plan['source_report_ref'];cr=plan['source_filter_code_ref'];rb=read(rr);cb=read(cr);req(sha(rb)==rr['sha256']and sha(cb)==cr['sha256'],'exact source report/code')
 refs=validate(plan,v.decode(rb),cb,prior,add)
 pb=dict(runner_sha256=PINS['runner'],plan_sha256=PINS['plan'],b8_helper_sha256=PROD_HELPER,prior_ledger_sha256=PINS['prior_ledger'],additive_ledger_sha256=PINS['additive_ledger'],source_report_sha256=rr['sha256'],source_filter_code_sha256=cr['sha256'],static_review_sha256=pins['review_sha256'])
 req(prod['schema']=='AG05_B10_RELEASE_OPENINGS_HASH_ONLY_RECEIPT_V1'and prod['source_run']==RUN and prod['scope_id']==SCOPE and prod['status']=='EXACT_SOURCE_BYTE_IDENTITIES_REVIEW_PENDING_OPENING_PREFIX_BLOCK'and prod['bindings']==pl['bindings']==pb and prod['root_lease_sha256']==pins['producer_lease_sha256'],'exact actual producer receipt')
 for k in ('actual_row_parsing','actual_legal_paths_replayed','old_opening_filter_recomputed','all_prior_coverage_complete','global_historical_clearance'):req(prod[k]is False,'producer scope '+k)
 for k in ('original_frozen_ledgers_unchanged','no_source','no_labels','no_training'):req(prod[k]is True,'producer scope '+k)
 rows=[row(r,read(r))for r in refs]
 req(canon(rows)==canon(prod['files'])and sha(canon(rows))==prod['files_sha256']and sum(r['bytes']for r in rows)==prod['actual_bytes_hashed']==47763 and prod['file_count']==3 and prod['actual_expected_sha256_matches']==1 and prod['actual_expected_git_blob_sha1_matches']==2,'exact modern and historical digest equality')
 gap=plan['excluded_opening_rows_csv_archive_member_gap'];req(gap==prod['excluded_opening_rows_csv_archive_member_gap'],'exact excluded CSV gap')
 def terminal():
  guard()
  for name,s in ledger.items():req(v.ident(v.path(root,name).stat())==s,'terminal identity drift')
  for k in names:req(v.path(root,names[k]).read_bytes()==raw[k],'terminal control drift')
  guard()
 terminal();out=root/q.out;req(out.parent==root/FOLDER and not out.exists()and not out.is_symlink(),'fresh scoped output')
 receipt=dict(schema='AG07_B10_RELEASE_OPENINGS_HASH_ONLY_TERMINAL_INDEPENDENT_V1',agent='AG07',source_run=RUN,scope_id=SCOPE,status='EXACT_SOURCE_BYTE_IDENTITIES_INDEPENDENT_OPENING_PREFIX_BLOCK',bindings=pins,producer_receipt_sha256=pins['producer_receipt_sha256'],verification_lease_sha256=sha(raw['verification_lease']),exclusive_verification_lease=l['lease_id'],file_count=3,actual_bytes_hashed=47763,actual_expected_sha256_matches=1,actual_expected_git_blob_sha1_matches=2,files=rows,files_sha256=sha(canon(rows)),independent_exact_file_digest_equality=True,excluded_opening_rows_csv_archive_member_gap=gap,original_frozen_ledgers_unchanged=True,actual_row_parsing=False,actual_legal_paths_replayed=False,old_opening_filter_recomputed=False,all_prior_coverage_complete=False,global_historical_clearance=False,source_generation_authorized=False,labels_authorized=False,training_authorized=False,wall_s=time.monotonic()-start)
 bb=canon(receipt);req(len(bb)<=16384,'receipt cap')
 with out.open('xb')as f:f.write(bb);f.flush();os.fsync(f.fileno())
 req(out.read_bytes()==bb,'readback');terminal();print(sha(bb))
if __name__=='__main__':main()
