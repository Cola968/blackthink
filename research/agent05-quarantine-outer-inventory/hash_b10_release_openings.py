#!/usr/bin/env python3
"""Three explicitly named release-check opening file hashes only; no row parsing."""
import argparse,ast,datetime as dt,hashlib,importlib.util,os,pathlib,re,resource,stat,time
P=pathlib.Path
RUN='AG05-V3-DIFF-QUARANTINE-DEVREF-20261225';SCOPE='B10_RELEASE_CHECK_THREE_EXPLICIT_OPENING_FILES'
PLAN='a70a13e0afd37da84fab8419078e01670001c98cef94b7f20ed11d3350874a7b';HELPER='eab20ad36cb11fd74c68ff07e1e26328c9f02a798e8d1fb7f11bdaca8a39f282'
PRIOR='369da42574df712f3f0106a1a01dfb87f7460c8840e6d6fccf6374a4c8c44b09';ADD='83f8bc1b9486f91ff3c1e34bbeff9aa15ab1a4f0b34aa64fb9d67005bcfc5eac';CAP=16384
def need(x,msg):
 if not x:raise ValueError(msg)
def sha(b):return hashlib.sha256(b).hexdigest()
def helper():
 p=P(__file__).with_name('hash_b8.py');need(sha(p.read_bytes())==HELPER,'exact B8 helper pin')
 sp=importlib.util.spec_from_file_location('hash_b8_helper',p);m=importlib.util.module_from_spec(sp);sp.loader.exec_module(m);return m
b=helper();h=b.helper();canon=b.canon;utc=b.utc;read_json=b.read_json
def validate_source(plan,report,source):
 need(report['pinned_source_commit']==plan['source_commit']and report['remaining']==386 and report['excluded']==14 and report['source_git_blobs']=={x['path'].split('/')[-1][:-4]:x['expected_git_blob_sha1']for x in plan['files']if x['expected_git_blob_sha1']is not None},'exact archived opening source metadata')
 codes=[]
 for node in ast.parse(source.decode('utf-8','strict')).body:
  if isinstance(node,ast.Assign)and any(isinstance(t,ast.Name)and t.id=='REVIEWED'for t in node.targets):codes.append(ast.literal_eval(node.value))
 need(codes==[report['source_git_blobs']],'exact source code pinned Git blob literals')
 f=[x for x in plan['files']if x['expected_sha256']is not None];need(len(f)==1 and f[0]['expected_sha256']==report['filtered_sha256'],'exact filtered report SHA')
def hash_file(path,ref,guard):
 ident=tuple(ref[k]for k in ('dev','inode','mode','bytes','mtime_ns','ctime_ns'));guard();need(h.identity(path.stat())==ident and stat.S_ISREG(ident[2]),'exact initial file stat')
 dg=hashlib.sha256();git=hashlib.sha1(f'blob {ref["bytes"]}\0'.encode('ascii'));total=0
 fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
 with os.fdopen(fd,'rb',buffering=0)as q:
  need(h.identity(os.fstat(q.fileno()))==ident,'fd identity')
  while True:
   guard();raw=q.read(65536)
   if not raw:break
   total+=len(raw);need(total<=ref['bytes'],'file grew');dg.update(raw);git.update(raw)
  need(h.identity(os.fstat(q.fileno()))==ident,'fd drift')
 s=dg.hexdigest();g=git.hexdigest()
 need(h.identity(path.stat())==ident and total==ref['bytes']and (ref['expected_sha256']is None or s==ref['expected_sha256'])and (ref['expected_git_blob_sha1']is None or g==ref['expected_git_blob_sha1']),'exact expected hash mismatch')
 return dict(path=ref['path'],bytes=total,sha256=s,git_blob_sha1=g,expected_sha256=ref['expected_sha256'],expected_git_blob_sha1=ref['expected_git_blob_sha1'],expected_sha256_matched=ref['expected_sha256']is not None,expected_git_blob_matched=ref['expected_git_blob_sha1']is not None,proposed_role=ref['proposed_role']),ident
def review_doc(runner):
 return dict(schema='AG07_B10_RELEASE_OPENINGS_HASH_STATIC_REVIEW_V1',agent='AG07',source_run=RUN,scope_id=SCOPE,runner_sha256=runner,plan_sha256=PLAN,b8_helper_sha256=HELPER,exact_three_explicit_source_refs_reviewed=True,exact_git_blob_header_sha1_reviewed=True,filtered_report_sha256_reviewed=True,excluded_csv_outside_scope=True,hash_only_no_row_parsing=True,no_actual_hash_yet=True,no_legal_replay=True,no_source=True,no_labels=True,no_training=True,global_historical_clearance=False)
def lease_template(bind,cpu,lo,hi,lease_id):
 return dict(schema='AG05_B10_RELEASE_OPENINGS_ROOT_HASH_ONLY_LEASE_V1',coordinator='Ram Dotman',source_run=RUN,scope_id=SCOPE,lease_id=lease_id,issued_utc=lo.isoformat(),expires_utc=hi.isoformat(),bindings=bind,cpu=cpu,max_cpu_threads=1,max_receipt_bytes=CAP,max_rss_bytes=256*2**20,exact_raw_file_count=3,max_raw_bytes=47763,exclusive_hash_only=True,no_other_heavy_jobs=True,actual_row_parsing_authorized=False,actual_legal_replay_authorized=False,source_generation_authorized=False,labels_authorized=False,training_authorized=False,global_historical_clearance=False,pc_off=True,budget_eur=0)
def main():
 a=argparse.ArgumentParser()
 for k in ('root','review','lease','out'):a.add_argument('--'+k,required=True)
 x=a.parse_args();root=P(x.root).resolve();folder=P(__file__).resolve().parent;pins=[]
 def load(n,pin):
  f=h.path(root,str((folder/n).relative_to(root)));raw=f.read_bytes();need(sha(raw)==pin,'exact pin '+n);pins.append((f,raw));return read_json(raw)
 plan=load('HASH-B10-RELEASE-CHECK-OPENINGS-PLAN.json',PLAN);prior=load('OUTER-B1-B5-INTEGRATED-LEDGER.json',PRIOR);add=load('OUTER-ADDITIVE-MANDATORY-LEDGER.json',ADD)
 old={r['path']:r for r in prior['files']+add['files']};need(len(old)==13946 and plan['file_count']==len(plan['files'])==3 and plan['total_bytes']==47763 and all(r['path']not in old for r in plan['files']),'exact separate known three-file scope')
 rr=plan['source_report_ref'];o=old[rr['path']];need(o['sha256']==rr['sha256']and o['bytes']==rr['bytes']and o['independent_exact_file_digest_equality']is True,'exact prior report byte ref')
 docs=[];stats={}
 for r in (rr,plan['source_filter_code_ref']):
  f=h.path(root,r['path']);ident=tuple(r[k]for k in ('dev','inode','mode','bytes','mtime_ns','ctime_ns'));need(h.identity(f.stat())==ident,'source doc stat')
  raw=f.read_bytes();need(len(raw)==r['bytes']and sha(raw)==r['sha256'],'exact source doc bytes');pins.append((f,raw));docs.append(raw);stats[r['path']]=ident
 validate_source(plan,read_json(docs[0]),docs[1])
 runner=sha(P(__file__).read_bytes());rv=h.path(root,x.review);rb=rv.read_bytes();need(canon(read_json(rb))==canon(review_doc(runner)),'exact independent static review')
 lf=h.path(root,x.lease);lb=lf.read_bytes();l=read_json(lb);lo=dt.datetime.fromisoformat(l['issued_utc']);hi=dt.datetime.fromisoformat(l['expires_utc'])
 bind=dict(runner_sha256=runner,plan_sha256=PLAN,b8_helper_sha256=HELPER,prior_ledger_sha256=PRIOR,additive_ledger_sha256=ADD,source_report_sha256=rr['sha256'],source_filter_code_sha256=plan['source_filter_code_ref']['sha256'],static_review_sha256=sha(rb))
 need(lo.utcoffset()==hi.utcoffset()==dt.timedelta(0)and lo<=utc()<hi and 0<(hi-lo).total_seconds()<=300 and type(l['cpu'])is int and l['cpu']in os.sched_getaffinity(0)and re.fullmatch('DOT-[A-Za-z0-9-]+',l['lease_id'])and canon(l)==canon(lease_template(bind,l['cpu'],lo,hi,l['lease_id'])),'exact current root lease')
 os.sched_setaffinity(0,{l['cpu']});resource.setrlimit(resource.RLIMIT_AS,(256*2**20,256*2**20));resource.setrlimit(resource.RLIMIT_CPU,(300,301));deadline=time.monotonic()+(hi-utc()).total_seconds()
 def guard():
  need(utc()<hi and time.monotonic()<deadline,'absolute deadline')
  sv=os.statvfs(root);need(sv.f_bavail*sv.f_frsize>=3017867264+64*2**20+2**20,'storage floor')
 out=root/x.out;need(out.parent==folder and out.parent.resolve()==out.parent and not out.exists()and not out.is_symlink(),'fresh output')
 rows=[]
 for r in plan['files']:
  q,ident=hash_file(h.path(root,r['path']),r,guard);rows.append(q);stats[r['path']]=ident
 need(sum(r['bytes']for r in rows)==47763 and sum(r['expected_sha256_matched']for r in rows)==1 and sum(r['expected_git_blob_matched']for r in rows)==2,'exact three hash proof')
 rec=dict(schema='AG05_B10_RELEASE_OPENINGS_HASH_ONLY_RECEIPT_V1',status='EXACT_SOURCE_BYTE_IDENTITIES_REVIEW_PENDING_OPENING_PREFIX_BLOCK',source_run=RUN,scope_id=SCOPE,bindings=bind,root_lease_sha256=sha(lb),file_count=3,actual_bytes_hashed=47763,actual_expected_sha256_matches=1,actual_expected_git_blob_sha1_matches=2,files=rows,files_sha256=sha(canon(rows)),excluded_opening_rows_csv_archive_member_gap=plan['excluded_opening_rows_csv_archive_member_gap'],original_frozen_ledgers_unchanged=True,actual_row_parsing=False,actual_legal_paths_replayed=False,old_opening_filter_recomputed=False,all_prior_coverage_complete=False,global_historical_clearance=False,no_source=True,no_labels=True,no_training=True)
 raw=canon(rec);need(len(raw)<=CAP,'receipt cap')
 guard()
 with out.open('xb')as q:q.write(raw);q.flush();os.fsync(q.fileno())
 need(out.read_bytes()==raw,'receipt readback')
 for p,v in stats.items():need(h.identity(h.path(root,p).stat())==v,'terminal full stat drift')
 for q,oldraw in pins+[(lf,lb),(rv,rb)]:need(q.read_bytes()==oldraw,'terminal exact control pin drift')
 guard();print(sha(raw),47763)
if __name__=='__main__':main()
