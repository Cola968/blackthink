#!/usr/bin/env python3
"""Independent B9 one exact historical exclusions file digest, no row parsing."""
import argparse,datetime as dt,os,pathlib,resource,time
import verify_zip1 as v
P=pathlib.Path
RUN=v.RUN;SCOPE='B9_ONE_EXPLICIT_EXISTING_FILTER_EXCLUSIONS_LINK'
PINS={'plan':'7ea39e1a980ee76e6c78086878af1b4b43d5d85274f48ecd14501524897c0c89','e115_producer':'12ecb9d81ffacf3f2ec108270d16a8acbcb1dfc308cb487ec868623578281266','e115_independent':'adbc5e8d1356919c6d31e6a42b9372220641dbe5c41a5640df95214105e9316f','b8_producer':'06b61b7049b0951a21d92a3c3c993553901338d6f75bc8a1e62f7e3ba6856d83','b8_independent':'a51e918be6859784e04a1f344f56ffbc2456bf7740a05432437d40c36b05fa6c','prior':'369da42574df712f3f0106a1a01dfb87f7460c8840e6d6fccf6374a4c8c44b09','additive':'83f8bc1b9486f91ff3c1e34bbeff9aa15ab1a4f0b34aa64fb9d67005bcfc5eac','runner':'5250f874465c1f5acbabe166bbb57915ace1631eb9a7d512762c7603b1b987f0','review':'8660e3860f3a1b32bef3bf064c5e6c3f232446bd9b3ff37ad6a3dd96acdcbbfe'}
HELPER='b033ec4fb56478566ef0cb4a1569c1e7081fb3a17e01f976ce402497ea5a3b8f'
req=v.req;sha=v.digest;canon=v.canon
def validate(plan,s,r,ep,ei,bp,bi,prior,add):
 req(plan['schema']=='AG05_B9_EXPLICIT_FILTER_EXCLUSIONS_HASH_PLAN_V1' and len(plan['files'])==plan['file_count']==1 and plan['total_bytes']==14132 and plan['actual_exclusions_file_opened']is False,'fixed scope')
 f=plan['files'][0];req(s['exclusions_sha256']==r['exclusions_sha256']==f['expected_sha256'] and s['candidate_rows_sha256']==r['candidate_rows_sha256']==plan['source_filtered_candidate_sha256'] and s['source_candidate_sha256']==r['source_candidate_sha256']==plan['source_original_candidate_sha256'],'exact source links')
 req(r['input_rows']==14176 and r['removed_rows']==50 and r['rows']==s['rows']=={'train':12883,'validation':1243}and r['removed_by_split_reason']=={"('train', 'partial_holdout_A_or_B')":44,"('validation', 'partial_holdout_A_or_B')":6} and r['known_local_missing_categories']==8 and s['historical_holdout']==r['historical_holdout']=='PARTIAL_COMMITTED_ONLY_LOCAL_MISSING' and s['train_authorization']is r['train_authorization']is False,'old partial only')
 req(ei['producer_receipt_sha256']==PINS['e115_producer'] and ei['exact_independent_raw_ledger_equality']is True and ei['exact_archived_label_linkage']is True and ep['retained_label_rows_linked']==ei['retained_label_rows_linked']==14176 and ep['all_early_scoped_full_histories_legal']is True,'actual E115')
 old={x['path']:x['sha256']for x in ep['linked_file_refs']};prefix='bt-feature-audit/dot-40k-candidate-01/'
 req(old[prefix+'uniform40k-candidate.jsonl']==s['source_candidate_sha256'] and old[prefix+'FINAL-AUDIT.json']==s['source_audit_sha256'] and old[prefix+'REPORT.json']==s['source_report_sha256'],'E115 original source identity')
 req(bi['producer_receipt_sha256']==PINS['b8_producer'] and bi['independent_exact_file_digest_equality']is True and bp['files']==bi['files'] and bp['files_sha256']==bi['files_sha256']==sha(canon(bp['files'])) and len(bp['files'])==1 and bp['files'][0]['sha256']==s['candidate_rows_sha256'] and bp['actual_row_parsing']is bi['actual_row_parsing']is False,'actual B8 byte-only proof')
 a={x['path']:(x['sha256'],x['bytes'])for x in prior['files']};b={x['path']:(x['sha256'],x['bytes'])for x in add['files']};over=set(a)&set(b)
 req(len(a)==11514 and len(b)==5077 and len(over)==2645 and all(a[k]==b[k]for k in over)and len(set(a)|set(b))==13946 and f['path']not in a and f['path']not in b and f['path']!=bp['files'][0]['path'],'exact distinct new historical ref')
 return f
def lease_doc(l,b):
 lo=dt.datetime.fromisoformat(l['issued_utc']);hi=dt.datetime.fromisoformat(l['expires_utc'])
 req(lo.utcoffset()==hi.utcoffset()==dt.timedelta(0)and lo<=v.now()<hi and 0<(hi-lo).total_seconds()<=300,'current independent lease')
 expected=dict(schema='AG07_B9_HASH_ONLY_TERMINAL_VERIFICATION_LEASE_V1',coordinator='Ram Dotman',source_run=RUN,scope_id=SCOPE,lease_id=l['lease_id'],issued_utc=l['issued_utc'],expires_utc=l['expires_utc'],bindings=b,producer_exit=0,no_active_hash_process=True,no_other_heavy_jobs=True,max_cpu_threads=1,max_receipt_bytes=16384,max_rss_bytes=256*2**20,exact_raw_file_count=1,max_raw_bytes=14132,exclusive_hash_only=True,actual_row_parsing_authorized=False,actual_legal_replay_authorized=False,source_generation_authorized=False,labels_authorized=False,training_authorized=False,global_historical_clearance=False,pc_off=True,budget_eur=0)
 req(canon(l)==canon(expected) and type(l['lease_id'])is str and l['lease_id'].startswith('DOT-'),'exact root lease');return hi
def main():
 a=argparse.ArgumentParser()
 for k in ('root','plan','e115-producer','e115-independent','b8-producer','b8-independent','prior','additive','runner','review','producer-lease','producer-receipt','verification-lease','out'):a.add_argument('--'+k,required=True)
 q=a.parse_args();root=P(q.root).resolve()
 names=[*PINS,'producer_lease','producer_receipt','verification_lease'];raw={k:v.path(root,getattr(q,k)).read_bytes()for k in names}
 for k,h in PINS.items():req(sha(raw[k])==h,'exact pin '+k)
 req(sha(P(v.__file__).read_bytes())==HELPER,'own exact hash helper')
 b={k+'_sha256':sha(raw[k])for k in names if k!='verification_lease'};b['verifier_sha256']=sha(P(__file__).read_bytes());b['independent_hash_helper_sha256']=HELPER
 l=v.decode(raw['verification_lease']);expiry=lease_doc(l,b);req(len(os.sched_getaffinity(0))==1,'one CPU');resource.setrlimit(resource.RLIMIT_AS,(256*2**20,256*2**20));resource.setrlimit(resource.RLIMIT_CPU,(300,301));start=time.monotonic();deadline=start+(expiry-v.now()).total_seconds()
 def guard():
  req(v.now()<expiry and time.monotonic()<deadline,'absolute deadline');sv=os.statvfs(root);req(sv.f_bavail*sv.f_frsize>=3017867264+64*2**20+2**20,'storage floor')
 plan,ep,ei,bp,bi,prior,add=(v.decode(raw[k])for k in ('plan','e115_producer','e115_independent','b8_producer','b8_independent','prior','additive'));prod=v.decode(raw['producer_receipt']);pl=v.decode(raw['producer_lease'])
 folder=v.path(root,q.plan).parent
 for n in ('E122-B8-EXIT.txt','E122-AG07-EXIT.txt'):req((folder/n).read_bytes()==b'0\n','actual prior external exit')
 early=v.path(root,q.e115_producer).parent
 for n in ('E115-EARLY-PREFIX-EXIT.txt','E115-AG07-EXIT.txt'):req((early/n).read_bytes()==b'0\n','actual prior external exit')
 stamp=lambda a:tuple(a[k]for k in ('dev','inode','mode','bytes','mtime_ns','ctime_ns'))
 docs=[];control={}
 for r in plan['source_filter_metadata_refs']:
  f=v.path(root,r['path']);s=stamp(r);req(v.ident(f.stat())==s,'exact source doc stat');x=f.read_bytes();req(len(x)==r['bytes']and sha(x)==r['sha256']and v.ident(f.stat())==s,'exact source metadata SHA/stat');docs.append(v.decode(x));control[r['path']]=(s,x)
 f=validate(plan,*docs,ep,ei,bp,bi,prior,add)
 pbnd=dict(runner_sha256=PINS['runner'],plan_sha256=PINS['plan'],b8_helper_sha256='eab20ad36cb11fd74c68ff07e1e26328c9f02a798e8d1fb7f11bdaca8a39f282',hash_helper_sha256='fae0ce4c9a02e67a23c2c7a12ef186f4425162c2abfdf85140c8f1569c43818e',e115_producer_sha256=PINS['e115_producer'],e115_independent_sha256=PINS['e115_independent'],b8_producer_sha256=PINS['b8_producer'],b8_independent_sha256=PINS['b8_independent'],static_review_sha256=PINS['review'])
 req(prod['schema']=='AG05_B9_HASH_ONLY_RECEIPT_V1' and prod['source_run']==RUN and prod['scope_id']==SCOPE and prod['status']=='EXACT_BYTE_DIGEST_REVIEW_PENDING_COMPLEMENT_IDENTITY_BLOCK' and prod['bindings']==pbnd==pl['bindings'] and prod['root_lease_sha256']==b['producer_lease_sha256'],'exact actual producer receipt')
 for k in ('actual_row_parsing','actual_prefix_identity_verified','actual_legal_paths_replayed','all_prior_coverage_complete','global_historical_clearance'):req(prod[k]is False,'producer scope '+k)
 for k in ('original_frozen_ledgers_unchanged','no_alias_dedupe_authorized','no_source','no_labels','no_training'):req(prod[k]is True,'producer scope '+k)
 req(prod['actual_bytes_hashed']==14132 and prod['file_count']==prod['actual_expected_filter_pins_matched']==1 and prod['source_metadata_refs']==plan['source_filter_metadata_refs'] and prod['proposed_role']==f['proposed_role'] and prod['unknown_missing_holdout_categories']==8,'one exact historical exclusions reference')
 t=v.path(root,f['path']);req(v.ident(t.stat())==stamp(f),'exact historical stat');seen={};v.read_hash(root,dict(path=f['path'],sha256=f['expected_sha256'],bytes=f['bytes']),expiry,seen)
 row=dict(path=f['path'],sha256=f['expected_sha256'],bytes=f['bytes'],matched_previous_pin=True)
 req(prod['files']==[row]and prod['files_sha256']==sha(canon([row])),'independent exact one-file ledger')
 def terminal():
  guard();req(v.ident(t.stat())==seen[f['path']]==stamp(f),'terminal input identity drift')
  for n,(s,x) in control.items():p=v.path(root,n);req(v.ident(p.stat())==s and p.read_bytes()==x,'terminal source metadata drift')
  for k in names:req(v.path(root,getattr(q,k)).read_bytes()==raw[k],'terminal control drift')
  guard()
 terminal();out=root/q.out;req(out.parent==folder and not out.exists(),'fresh receipt')
 receipt=dict(schema='AG07_B9_HASH_ONLY_TERMINAL_INDEPENDENT_V1',agent='AG07',source_run=RUN,scope_id=SCOPE,status='EXACT_BYTE_DIGEST_INDEPENDENT_COMPLEMENT_IDENTITY_BLOCK',bindings=b,producer_receipt_sha256=b['producer_receipt_sha256'],verification_lease_sha256=sha(raw['verification_lease']),exclusive_verification_lease=l['lease_id'],file_count=1,actual_bytes_hashed=14132,actual_expected_filter_pins_matched=1,files=[row],files_sha256=sha(canon([row])),source_metadata_refs=plan['source_filter_metadata_refs'],independent_exact_file_digest_equality=True,original_frozen_ledgers_unchanged=True,actual_row_parsing=False,actual_prefix_identity_verified=False,actual_legal_paths_replayed=False,proposed_role=f['proposed_role'],unknown_missing_holdout_categories=8,no_alias_dedupe_authorized=True,all_prior_coverage_complete=False,global_historical_clearance=False,source_generation_authorized=False,labels_authorized=False,training_authorized=False,wall_s=time.monotonic()-start)
 bb=canon(receipt);req(len(bb)<=16384,'receipt cap')
 with out.open('xb')as o:o.write(bb);o.flush();os.fsync(o.fileno())
 req(out.read_bytes()==bb,'readback');terminal();print(sha(bb))
if __name__=='__main__':main()
