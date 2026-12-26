#!/usr/bin/env python3
"""Independent B8 one exact historical reference hash only; never parse historical rows."""
import argparse,datetime as dt,os,pathlib,resource,time
import verify_zip1 as v
P=pathlib.Path
RUN=v.RUN;SCOPE='B8_ONE_EXPLICIT_EXISTING_HISTORICAL_SOURCE_LINK'
PINS={'plan':'a9455599c02e9fbf849e729e2df9e970a7f4602cf1e388ca5754dcd8363123b1','member_plan':'79c0ebd4e079618637b8855f4901eccce4d191680acdacd266a8d9dc5a501e4d','e121_producer':'92fb32b1744c3819ebd3cc1c51a7e932e3068ab4fb36bcd3d6a36f66ba9e4c35','e121_independent':'4782be62797890d151d14fdcf2d54732026b2a98e9b929a80d7b46ae585fe5b5','prior':'369da42574df712f3f0106a1a01dfb87f7460c8840e6d6fccf6374a4c8c44b09','additive':'83f8bc1b9486f91ff3c1e34bbeff9aa15ab1a4f0b34aa64fb9d67005bcfc5eac','runner':'eab20ad36cb11fd74c68ff07e1e26328c9f02a798e8d1fb7f11bdaca8a39f282','review':'835ca215cc706c9f941d56b1cc787849894b85d1362e620f68bfbe843bf99ea9'}
HELPER='b033ec4fb56478566ef0cb4a1569c1e7081fb3a17e01f976ce402497ea5a3b8f'
req=v.req;sha=v.digest;canon=v.canon
def ref_check(plan,m,p,i,prior,add):
 req(plan['schema']=='AG05_B8_EXPLICIT_ADAPTIVE_README_DIRECT_REFERENCE_PLAN_V1' and plan['file_count']==len(plan['files'])==1 and plan['total_bytes']==6930416 and plan['actual_raw_file_opened']is False,'fixed one-file scope')
 f=plan['files'][0];r=plan['source_readme_ref'];g=m['direct_historical_reference_gap']
 req(g==p['direct_historical_reference_gap']==i['direct_historical_reference_gap'] and f['path']==g['path'] and f['expected_sha256']==g['expected_sha256'] and all(f[k]==g['stat'][k] for k in ('dev','inode','mode','bytes','mtime_ns','ctime_ns')),'exact gap stat')
 req(p['member_rows_sha256']==i['member_rows_sha256']==sha(canon(p['member_rows'])) and i['producer_receipt_sha256']==PINS['e121_producer'] and i['exact_member_row_equality']is True and i['external_direct_reference_content_hashed']is False and i['typed_checksum_manifest_exact']is True and p['actual_legal_replay']is i['actual_legal_replay']is False,'prior exact typed member proof')
 rr=[x for x in p['member_rows']if x['name']=='README.md'];req(len(rr)==1 and rr[0]['sha256']==r['sha256']==i['readme_sha256'] and rr[0]['local_static_ref']==r and r in m['local_static_refs'],'actual README SHA source pin')
 a={x['path']:(x['sha256'],x['bytes'])for x in prior['files']};b={x['path']:(x['sha256'],x['bytes'])for x in add['files']};over=set(a)&set(b)
 req(len(a)==11514 and len(b)==5077 and len(over)==2645 and all(a[k]==b[k]for k in over)and len(set(a)|set(b))==13946 and f['path']not in a and f['path']not in b,'exact immutable old ledger union, new reference distinct')
 return f,r
def check_readme(raw,f,r):
 req(len(raw)==r['bytes']and sha(raw)==r['sha256'],'exact README identity')
 req(raw.decode('utf-8','strict').count(f['path']+' SHA '+f['expected_sha256'])==1,'one exact explicit README path/digest')
def lease_doc(l,b):
 lo=dt.datetime.fromisoformat(l['issued_utc']);hi=dt.datetime.fromisoformat(l['expires_utc'])
 req(lo.utcoffset()==hi.utcoffset()==dt.timedelta(0)and lo<=v.now()<hi and 0<(hi-lo).total_seconds()<=300,'current independent lease')
 expected=dict(schema='AG07_B8_HASH_ONLY_TERMINAL_VERIFICATION_LEASE_V1',coordinator='Ram Dotman',source_run=RUN,scope_id=SCOPE,lease_id=l['lease_id'],issued_utc=l['issued_utc'],expires_utc=l['expires_utc'],bindings=b,producer_exit=0,no_active_hash_process=True,no_other_heavy_jobs=True,max_cpu_threads=1,max_receipt_bytes=16384,max_rss_bytes=256*2**20,exact_raw_file_count=1,max_raw_bytes=6930416,exclusive_hash_only=True,actual_row_parsing_authorized=False,actual_legal_replay_authorized=False,source_generation_authorized=False,labels_authorized=False,training_authorized=False,global_historical_clearance=False,pc_off=True,budget_eur=0)
 req(canon(l)==canon(expected) and type(l['lease_id'])is str and l['lease_id'].startswith('DOT-'),'exact root lease');return hi
def main():
 a=argparse.ArgumentParser()
 for k in ('root','plan','member-plan','e121-producer','e121-independent','prior','additive','runner','review','producer-lease','producer-receipt','verification-lease','out'):a.add_argument('--'+k,required=True)
 q=a.parse_args();root=P(q.root).resolve()
 names=[*PINS,'producer_lease','producer_receipt','verification_lease'];raw={k:v.path(root,getattr(q,k)).read_bytes()for k in names}
 for k,h in PINS.items():req(sha(raw[k])==h,'exact pin '+k)
 req(sha(P(v.__file__).read_bytes())==HELPER,'own exact digest helper')
 b={k+'_sha256':sha(raw[k])for k in names if k!='verification_lease'};b['verifier_sha256']=sha(P(__file__).read_bytes());b['independent_hash_helper_sha256']=HELPER
 l=v.decode(raw['verification_lease']);expiry=lease_doc(l,b);req(len(os.sched_getaffinity(0))==1,'one CPU');resource.setrlimit(resource.RLIMIT_AS,(256*2**20,256*2**20));resource.setrlimit(resource.RLIMIT_CPU,(300,301));start=time.monotonic();deadline=start+(expiry-v.now()).total_seconds()
 def guard():
  req(v.now()<expiry and time.monotonic()<deadline,'absolute deadline');sv=os.statvfs(root);req(sv.f_bavail*sv.f_frsize>=3017867264+64*2**20+2**20,'storage floor')
 plan,m,p,i,prior,add=(v.decode(raw[k])for k in ('plan','member_plan','e121_producer','e121_independent','prior','additive'));prod=v.decode(raw['producer_receipt']);pl=v.decode(raw['producer_lease'])
 f,r=ref_check(plan,m,p,i,prior,add);folder=v.path(root,q.plan).parent
 for n in ('E121-FIRST-MEMBER-EXIT.txt','E121-AG07-EXIT.txt'):req((folder/n).read_bytes()==b'0\n','actual prior external exit')
 pb=dict(runner_sha256=PINS['runner'],plan_sha256=PINS['plan'],member_plan_sha256=PINS['member_plan'],e121_producer_receipt_sha256=PINS['e121_producer'],e121_independent_receipt_sha256=PINS['e121_independent'],prior_ledger_sha256=PINS['prior'],additive_ledger_sha256=PINS['additive'],hash_helper_sha256='fae0ce4c9a02e67a23c2c7a12ef186f4425162c2abfdf85140c8f1569c43818e',static_review_sha256=PINS['review'])
 req(prod['schema']=='AG05_B8_HASH_ONLY_RECEIPT_V1' and prod['source_run']==RUN and prod['scope_id']==SCOPE and prod['status']=='EXACT_BYTE_DIGEST_REVIEW_PENDING_PREFIX_GAME_ROLE_BLOCK' and prod['bindings']==pb==pl['bindings'] and prod['root_lease_sha256']==b['producer_lease_sha256'],'exact producer receipt')
 for k in ('actual_row_parsing','actual_prefix_identity_verified','actual_legal_paths_replayed','all_prior_coverage_complete','global_historical_clearance'):req(prod[k]is False,'producer scope '+k)
 for k in ('original_frozen_ledgers_unchanged','no_alias_dedupe_authorized','no_source','no_labels','no_training'):req(prod[k]is True,'producer scope '+k)
 req(prod['actual_bytes_hashed']==6930416 and prod['file_count']==prod['actual_expected_readme_pins_matched']==1 and prod['source_readme_sha256']==r['sha256'] and prod['proposed_role']==f['proposed_role'],'one exact prior promise')
 stamp=lambda a:tuple(a[k]for k in ('dev','inode','mode','bytes','mtime_ns','ctime_ns'))
 rp=v.path(root,r['path']);req(v.ident(rp.stat())==stamp(r['stat']),'exact README stat');check_readme(rp.read_bytes(),f,r);req(v.ident(rp.stat())==stamp(r['stat']),'README stat drift')
 # Hash the historical bytes only, no row parsing.
 t=v.path(root,f['path']);req(v.ident(t.stat())==stamp(f),'exact historical stat');seen={};v.read_hash(root,dict(path=f['path'],sha256=f['expected_sha256'],bytes=f['bytes']),expiry,seen)
 row=dict(path=f['path'],sha256=f['expected_sha256'],bytes=f['bytes'],matched_previous_pin=True)
 req(prod['files']==[row]and prod['files_sha256']==sha(canon([row])),'independent exact one-file ledger')
 def terminal():
  guard();req(v.ident(rp.stat())==stamp(r['stat']) and v.ident(t.stat())==seen[f['path']]==stamp(f),'terminal input identity drift')
  for k in names:req(v.path(root,getattr(q,k)).read_bytes()==raw[k],'terminal control drift')
  guard()
 terminal();out=root/q.out;req(out.parent==folder and not out.exists(),'fresh receipt')
 receipt=dict(schema='AG07_B8_HASH_ONLY_TERMINAL_INDEPENDENT_V1',agent='AG07',source_run=RUN,scope_id=SCOPE,status='EXACT_BYTE_DIGEST_INDEPENDENT_PREFIX_GAME_ROLE_BLOCK',bindings=b,producer_receipt_sha256=b['producer_receipt_sha256'],verification_lease_sha256=sha(raw['verification_lease']),exclusive_verification_lease=l['lease_id'],file_count=1,actual_bytes_hashed=6930416,actual_expected_readme_pins_matched=1,files=[row],files_sha256=sha(canon([row])),source_readme_sha256=r['sha256'],independent_exact_file_digest_equality=True,original_frozen_ledgers_unchanged=True,actual_row_parsing=False,actual_prefix_identity_verified=False,actual_legal_paths_replayed=False,proposed_role=f['proposed_role'],no_alias_dedupe_authorized=True,all_prior_coverage_complete=False,global_historical_clearance=False,source_generation_authorized=False,labels_authorized=False,training_authorized=False,wall_s=time.monotonic()-start)
 bb=canon(receipt);req(len(bb)<=16384,'receipt cap')
 with out.open('xb')as o:o.write(bb);o.flush();os.fsync(o.fileno())
 req(out.read_bytes()==bb,'readback');terminal();print(sha(bb))
if __name__=='__main__':main()
