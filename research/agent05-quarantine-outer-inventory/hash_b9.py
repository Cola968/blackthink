#!/usr/bin/env python3
"""Exact one-file archive-exclusions SHA only; no row parsing."""
import argparse,datetime as dt,importlib.util,os,pathlib,re,resource,time
P=pathlib.Path
BASE='eab20ad36cb11fd74c68ff07e1e26328c9f02a798e8d1fb7f11bdaca8a39f282'
PLAN='7ea39e1a980ee76e6c78086878af1b4b43d5d85274f48ecd14501524897c0c89'
E115P='12ecb9d81ffacf3f2ec108270d16a8acbcb1dfc308cb487ec868623578281266';E115I='adbc5e8d1356919c6d31e6a42b9372220641dbe5c41a5640df95214105e9316f'
B8P='06b61b7049b0951a21d92a3c3c993553901338d6f75bc8a1e62f7e3ba6856d83';B8I='a51e918be6859784e04a1f344f56ffbc2456bf7740a05432437d40c36b05fa6c'
RUN='AG05-V3-DIFF-QUARANTINE-DEVREF-20261225';SCOPE='B9_ONE_EXPLICIT_EXISTING_FILTER_EXCLUSIONS_LINK';CAP=16384
def base():
 import hashlib
 f=P(__file__).with_name('hash_b8.py')
 if hashlib.sha256(f.read_bytes()).hexdigest()!=BASE:raise ValueError('exact B8 helper pin')
 sp=importlib.util.spec_from_file_location('hash_b8_base',f);m=importlib.util.module_from_spec(sp);sp.loader.exec_module(m);return m
b=base();h=b.helper();need=b.need;canon=b.canon;sha=b.sha;read_json=b.read_json;utc=b.utc
def review_doc(runner):
 return dict(schema='AG07_B9_HASH_ONLY_STATIC_REVIEW_V1',agent='AG07',source_run=RUN,scope_id=SCOPE,runner_sha256=runner,plan_sha256=PLAN,b8_helper_sha256=BASE,hash_helper_sha256=b.HELPER,e115_producer_sha256=E115P,e115_independent_sha256=E115I,b8_producer_sha256=B8P,b8_independent_sha256=B8I,exact_single_exclusions_link_reviewed=True,source_filter_metadata_reviewed=True,hash_only_no_row_parsing=True,no_actual_hash_yet=True,no_legal_replay=True,no_source=True,no_labels=True,no_training=True,global_historical_clearance=False)
def lease_template(bind,cpu,lo,hi,lease_id):
 return dict(schema='AG05_B9_ROOT_HASH_ONLY_LEASE_V1',coordinator='Ram Dotman',source_run=RUN,scope_id=SCOPE,lease_id=lease_id,issued_utc=lo.isoformat(),expires_utc=hi.isoformat(),bindings=bind,cpu=cpu,max_cpu_threads=1,max_receipt_bytes=CAP,max_rss_bytes=256*2**20,exact_raw_file_count=1,max_raw_bytes=14132,exclusive_hash_only=True,no_other_heavy_jobs=True,actual_row_parsing_authorized=False,actual_legal_replay_authorized=False,source_generation_authorized=False,labels_authorized=False,training_authorized=False,global_historical_clearance=False,pc_off=True,budget_eur=0)
def validate(plan,source,report,ep,ei,bp,bi):
 need(plan['schema']=='AG05_B9_EXPLICIT_FILTER_EXCLUSIONS_HASH_PLAN_V1' and len(plan['files'])==plan['file_count']==1 and plan['total_bytes']==14132 and plan['actual_exclusions_file_opened']is False,'fixed one-file scope')
 f=plan['files'][0];need(source['exclusions_sha256']==report['exclusions_sha256']==f['expected_sha256'] and source['candidate_rows_sha256']==report['candidate_rows_sha256']==plan['source_filtered_candidate_sha256']and source['source_candidate_sha256']==report['source_candidate_sha256']==plan['source_original_candidate_sha256'],'exact archived source SHA links')
 need(report['input_rows']==14176 and report['removed_rows']==50 and report['rows']==source['rows']=={'train':12883,'validation':1243}and report['removed_by_split_reason']=={"('train', 'partial_holdout_A_or_B')":44,"('validation', 'partial_holdout_A_or_B')":6}and report['known_local_missing_categories']==8 and source['historical_holdout']==report['historical_holdout']=='PARTIAL_COMMITTED_ONLY_LOCAL_MISSING' and source['train_authorization']is report['train_authorization']is False,'recorded old partial filter only')
 need(ei['producer_receipt_sha256']==E115P and ei['exact_independent_raw_ledger_equality']is True and ei['exact_archived_label_linkage']is True and ep['retained_label_rows_linked']==ei['retained_label_rows_linked']==14176 and ep['all_early_scoped_full_histories_legal']is True,'exact E115 full history archived linkage')
 old={r['path']:r['sha256']for r in ep['linked_file_refs']};prefix='bt-feature-audit/dot-40k-candidate-01/'
 need(old[prefix+'uniform40k-candidate.jsonl']==source['source_candidate_sha256'] and old[prefix+'FINAL-AUDIT.json']==source['source_audit_sha256'] and old[prefix+'REPORT.json']==source['source_report_sha256'],'source docs anchored E115')
 need(bi['producer_receipt_sha256']==B8P and bi['independent_exact_file_digest_equality']is True and bp['files']==bi['files'] and bp['files_sha256']==bi['files_sha256']==sha(canon(bp['files'])) and len(bp['files'])==1 and bp['files'][0]['sha256']==source['candidate_rows_sha256'] and bp['actual_row_parsing']is bi['actual_row_parsing']is False,'actual B8 independent byte proof only')
 return f
def main():
 a=argparse.ArgumentParser()
 for k in ('root','review','lease','out'):a.add_argument('--'+k,required=True)
 x=a.parse_args();root=P(x.root).resolve();folder=P(__file__).resolve().parent;pins=[]
 def load(f,pin):
  q=h.path(root,str(f.relative_to(root)));raw=q.read_bytes();need(sha(raw)==pin,'exact pin '+q.name);pins.append((q,raw));return read_json(raw)
 plan=load(folder/'HASH-B9-EXPLICIT-EXCLUSIONS-PLAN.json',PLAN);ep=load(folder.parent/'agent04-early-prefix-proof/E115-EARLY-PREFIX-ACTUAL.json',E115P);ei=load(folder.parent/'agent04-early-prefix-proof/E115-AG07-ACTUAL.json',E115I)
 bp=load(folder/'E122-B8-ACTUAL.json',B8P);bi=load(folder/'E122-AG07-ACTUAL.json',B8I)
 for f in (folder/'E122-B8-EXIT.txt',folder/'E122-AG07-EXIT.txt',folder.parent/'agent04-early-prefix-proof/E115-EARLY-PREFIX-EXIT.txt',folder.parent/'agent04-early-prefix-proof/E115-AG07-EXIT.txt'):
  raw=f.read_bytes();need(raw==b'0\n','actual terminal exit');pins.append((f,raw))
 docs=[];stats={}
 for r in plan['source_filter_metadata_refs']:
  q=h.path(root,r['path']);ident=tuple(r[k]for k in ('dev','inode','mode','bytes','mtime_ns','ctime_ns'));need(h.identity(q.stat())==ident,'source doc stat')
  docs.append(load(q,r['sha256']));stats[r['path']]=ident
 f=validate(plan,*docs,ep,ei,bp,bi)
 prior=load(folder/'OUTER-B1-B5-INTEGRATED-LEDGER.json',b.PRIOR);add=load(folder/'OUTER-ADDITIVE-MANDATORY-LEDGER.json',b.ADD);allpaths={r['path']for r in prior['files']+add['files']};need(len(allpaths)==13946 and f['path']not in allpaths and f['path']!=bp['files'][0]['path'],'distinct new direct link')
 runner=sha(P(__file__).read_bytes());rv=h.path(root,x.review);rb=rv.read_bytes();need(canon(read_json(rb))==canon(review_doc(runner)),'exact independent static review')
 lf=h.path(root,x.lease);lb=lf.read_bytes();l=read_json(lb);lo=dt.datetime.fromisoformat(l['issued_utc']);hi=dt.datetime.fromisoformat(l['expires_utc'])
 bind=dict(runner_sha256=runner,plan_sha256=PLAN,b8_helper_sha256=BASE,hash_helper_sha256=b.HELPER,e115_producer_sha256=E115P,e115_independent_sha256=E115I,b8_producer_sha256=B8P,b8_independent_sha256=B8I,static_review_sha256=sha(rb))
 need(lo.utcoffset()==hi.utcoffset()==dt.timedelta(0)and lo<=utc()<hi and 0<(hi-lo).total_seconds()<=300 and type(l['cpu'])is int and l['cpu']in os.sched_getaffinity(0)and re.fullmatch('DOT-[A-Za-z0-9-]+',l['lease_id'])and canon(l)==canon(lease_template(bind,l['cpu'],lo,hi,l['lease_id'])),'exact current root lease')
 os.sched_setaffinity(0,{l['cpu']});resource.setrlimit(resource.RLIMIT_AS,(256*2**20,256*2**20));resource.setrlimit(resource.RLIMIT_CPU,(300,301));deadline=time.monotonic()+(hi-utc()).total_seconds()
 def guard():
  need(utc()<hi and time.monotonic()<deadline,'absolute deadline')
  sv=os.statvfs(root);need(sv.f_bavail*sv.f_frsize>=3017867264+64*2**20+2**20,'storage floor')
 out=root/x.out;need(out.parent==folder and out.parent.resolve()==out.parent and not out.exists()and not out.is_symlink(),'fresh output')
 guard();start=time.monotonic();row,ident=h.hash_file(h.path(root,f['path']),f,hi);stats[f['path']]=ident;guard()
 need(row==dict(path=f['path'],sha256=f['expected_sha256'],bytes=14132,matched_previous_pin=True),'exact promised SHA match')
 rec=dict(schema='AG05_B9_HASH_ONLY_RECEIPT_V1',status='EXACT_BYTE_DIGEST_REVIEW_PENDING_COMPLEMENT_IDENTITY_BLOCK',source_run=RUN,scope_id=SCOPE,bindings=bind,root_lease_sha256=sha(lb),file_count=1,actual_bytes_hashed=14132,actual_expected_filter_pins_matched=1,files=[row],files_sha256=sha(canon([row])),source_metadata_refs=plan['source_filter_metadata_refs'],original_frozen_ledgers_unchanged=True,actual_row_parsing=False,actual_prefix_identity_verified=False,actual_legal_paths_replayed=False,proposed_role=f['proposed_role'],unknown_missing_holdout_categories=8,no_alias_dedupe_authorized=True,all_prior_coverage_complete=False,global_historical_clearance=False,no_source=True,no_labels=True,no_training=True,wall_seconds=time.monotonic()-start)
 raw=canon(rec);need(len(raw)<=CAP,'receipt cap')
 with out.open('xb')as q:q.write(raw);q.flush();os.fsync(q.fileno())
 need(out.read_bytes()==raw,'receipt readback')
 for p,v in stats.items():need(h.identity(h.path(root,p).stat())==v,'terminal full stat drift')
 for q,old in pins+[(lf,lb),(rv,rb)]:need(q.read_bytes()==old,'terminal control pin drift')
 guard();print(sha(raw),14132)
if __name__=='__main__':main()
