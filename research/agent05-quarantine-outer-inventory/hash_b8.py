#!/usr/bin/env python3
"""One explicitly named existing historical reference; bytes only, no row parsing."""
import argparse,datetime as dt,hashlib,importlib.util,json,os,pathlib,re,resource,time
P=pathlib.Path
RUN='AG05-V3-DIFF-QUARANTINE-DEVREF-20261225';SCOPE='B8_ONE_EXPLICIT_EXISTING_HISTORICAL_SOURCE_LINK'
PLAN='a9455599c02e9fbf849e729e2df9e970a7f4602cf1e388ca5754dcd8363123b1'
MEMBER_PLAN='79c0ebd4e079618637b8855f4901eccce4d191680acdacd266a8d9dc5a501e4d'
PRODUCER='92fb32b1744c3819ebd3cc1c51a7e932e3068ab4fb36bcd3d6a36f66ba9e4c35'
INDEPENDENT='4782be62797890d151d14fdcf2d54732026b2a98e9b929a80d7b46ae585fe5b5'
PRIOR='369da42574df712f3f0106a1a01dfb87f7460c8840e6d6fccf6374a4c8c44b09'
ADD='83f8bc1b9486f91ff3c1e34bbeff9aa15ab1a4f0b34aa64fb9d67005bcfc5eac'
HELPER='fae0ce4c9a02e67a23c2c7a12ef186f4425162c2abfdf85140c8f1569c43818e'
CAP=16384
def need(x,msg):
 if not x:raise ValueError(msg)
def canon(x):return json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=True).encode()+b'\n'
def sha(b):return hashlib.sha256(b).hexdigest()
def utc():return dt.datetime.now(dt.timezone.utc)
def read_json(raw):
 def unique(pairs):
  d={}
  for k,v in pairs:need(k not in d,'duplicate JSON field');d[k]=v
  return d
 def reject(k):raise ValueError('nonfinite JSON')
 return json.loads(raw,object_pairs_hook=unique,parse_constant=reject)
def helper():
 p=P(__file__).with_name('hash_b7.py');need(sha(p.read_bytes())==HELPER,'exact B7 reviewed hash-only helper')
 spec=importlib.util.spec_from_file_location('hash_b7_helper',p);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m
def review_doc(runner):
 return dict(schema='AG07_B8_HASH_ONLY_STATIC_REVIEW_V1',agent='AG07',source_run=RUN,scope_id=SCOPE,runner_sha256=runner,plan_sha256=PLAN,member_plan_sha256=MEMBER_PLAN,e121_producer_receipt_sha256=PRODUCER,e121_independent_receipt_sha256=INDEPENDENT,prior_ledger_sha256=PRIOR,additive_ledger_sha256=ADD,hash_helper_sha256=HELPER,exact_single_explicit_readme_link_reviewed=True,original_frozen_ledgers_unchanged=True,hash_only_no_row_parsing=True,no_actual_hash_yet=True,no_legal_replay=True,no_source=True,no_labels=True,no_training=True,global_historical_clearance=False)
def lease_template(bind,cpu,lo,hi,lease_id):
 return dict(schema='AG05_B8_ROOT_HASH_ONLY_LEASE_V1',coordinator='Ram Dotman',source_run=RUN,scope_id=SCOPE,lease_id=lease_id,issued_utc=lo.isoformat(),expires_utc=hi.isoformat(),bindings=bind,cpu=cpu,max_cpu_threads=1,max_receipt_bytes=CAP,max_rss_bytes=256*2**20,exact_raw_file_count=1,max_raw_bytes=6930416,exclusive_hash_only=True,no_other_heavy_jobs=True,actual_row_parsing_authorized=False,actual_legal_replay_authorized=False,source_generation_authorized=False,labels_authorized=False,training_authorized=False,global_historical_clearance=False,pc_off=True,budget_eur=0)
def validate(plan,m,p,i,prior,add):
 need(plan['schema']=='AG05_B8_EXPLICIT_ADAPTIVE_README_DIRECT_REFERENCE_PLAN_V1' and len(plan['files'])==plan['file_count']==1 and plan['total_bytes']==6930416 and plan['actual_raw_file_opened']is False,'fixed one-file plan')
 f=plan['files'][0];r=plan['source_readme_ref'];g=m['direct_historical_reference_gap']
 need(g==p['direct_historical_reference_gap']==i['direct_historical_reference_gap'] and f['path']==g['path']and f['expected_sha256']==g['expected_sha256'] and all(f[k]==g['stat'][k] for k in ('dev','inode','mode','bytes','mtime_ns','ctime_ns')),'exact explicit external link')
 need(i['producer_receipt_sha256']==PRODUCER and i['exact_member_row_equality']is True and p['member_rows_sha256']==i['member_rows_sha256']==sha(canon(p['member_rows'])) and i['external_direct_reference_content_hashed']is False and p['all_members_exact_local_byte_alias']is True and i['typed_checksum_manifest_exact']is True and p['actual_legal_replay']is i['actual_legal_replay']is False,'actual E121 exact independent byte proof')
 rr=[x for x in p['member_rows']if x['name']=='README.md'];need(len(rr)==1 and rr[0]['sha256']==r['sha256']==i['readme_sha256'] and rr[0]['local_static_ref']==r and r in m['local_static_refs'],'actual README SHA source pin')
 old={x['path']:(x['sha256'],x['bytes'])for x in prior['files']};new={x['path']:(x['sha256'],x['bytes'])for x in add['files']};over=set(old)&set(new)
 need(len(old)==len(prior['files'])==11514 and len(new)==len(add['files'])==5077 and len(over)==2645 and all(old[k]==new[k]for k in over)and len(set(old)|set(new))==13946 and f['path']not in old and f['path']not in new,'exact addition outside frozen scopes')
 return f,r
def check_readme(raw,ref,r):
 need(len(raw)==r['bytes']and sha(raw)==r['sha256'],'exact README bytes')
 text=raw.decode('utf-8','strict');token=ref['path']+' SHA '+ref['expected_sha256']
 need(text.count(token)==1,'exact direct path and SHA statement')
def main():
 h=helper();a=argparse.ArgumentParser()
 for k in ('root','review','lease','out'):a.add_argument('--'+k,required=True)
 x=a.parse_args();root=P(x.root).resolve();folder=P(__file__).resolve().parent;pins=[]
 def load(n,pin):
  f=h.path(root,str((folder/n).relative_to(root)));b=f.read_bytes();need(sha(b)==pin,'exact pin '+n);pins.append((f,b));return read_json(b)
 plan=load('HASH-B8-EXPLICIT-README-PLAN.json',PLAN);m=load('ZIP-OTHER-FIRST-TYPED-MEMBER-PLAN.json',MEMBER_PLAN);p=load('E121-FIRST-MEMBER-ACTUAL.json',PRODUCER);i=load('E121-AG07-ACTUAL.json',INDEPENDENT);prior=load('OUTER-B1-B5-INTEGRATED-LEDGER.json',PRIOR);add=load('OUTER-ADDITIVE-MANDATORY-LEDGER.json',ADD)
 for n in ('E121-FIRST-MEMBER-EXIT.txt','E121-AG07-EXIT.txt'):
  f=folder/n;b=f.read_bytes();need(b==b'0\n','actual E121 terminal');pins.append((f,b))
 f,r=validate(plan,m,p,i,prior,add);runner=sha(P(__file__).read_bytes())
 rv=h.path(root,x.review);rb=rv.read_bytes();need(canon(read_json(rb))==canon(review_doc(runner)),'exact independent static review')
 lf=h.path(root,x.lease);lb=lf.read_bytes();l=read_json(lb);lo=dt.datetime.fromisoformat(l['issued_utc']);hi=dt.datetime.fromisoformat(l['expires_utc'])
 bind=dict(runner_sha256=runner,plan_sha256=PLAN,member_plan_sha256=MEMBER_PLAN,e121_producer_receipt_sha256=PRODUCER,e121_independent_receipt_sha256=INDEPENDENT,prior_ledger_sha256=PRIOR,additive_ledger_sha256=ADD,hash_helper_sha256=HELPER,static_review_sha256=sha(rb))
 need(lo.utcoffset()==hi.utcoffset()==dt.timedelta(0)and lo<=utc()<hi and 0<(hi-lo).total_seconds()<=300 and type(l['cpu'])is int and l['cpu']in os.sched_getaffinity(0)and re.fullmatch('DOT-[A-Za-z0-9-]+',l['lease_id'])and canon(l)==canon(lease_template(bind,l['cpu'],lo,hi,l['lease_id'])),'exact current root lease')
 os.sched_setaffinity(0,{l['cpu']});resource.setrlimit(resource.RLIMIT_AS,(256*2**20,256*2**20));resource.setrlimit(resource.RLIMIT_CPU,(300,301));deadline=time.monotonic()+(hi-utc()).total_seconds()
 def guard():
  need(utc()<hi and time.monotonic()<deadline,'absolute deadline')
  sv=os.statvfs(root);need(sv.f_bavail*sv.f_frsize>=3017867264+64*2**20+2**20,'storage floor')
 out=root/x.out;need(out.parent==folder and out.parent.resolve()==out.parent and not out.exists()and not out.is_symlink(),'fresh output')
 rp=h.path(root,r['path']);rid=tuple(r['stat'][k]for k in ('dev','inode','mode','bytes','mtime_ns','ctime_ns'));need(h.identity(rp.stat())==rid,'README stat')
 raw=rp.read_bytes();check_readme(raw,f,r);need(h.identity(rp.stat())==rid,'README stat drift')
 guard();start=time.monotonic();rawpath=h.path(root,f['path']);row,identity=h.hash_file(rawpath,f,hi);guard()
 need(row==dict(path=f['path'],sha256=f['expected_sha256'],bytes=6930416,matched_previous_pin=True),'exact promised SHA match')
 rec=dict(schema='AG05_B8_HASH_ONLY_RECEIPT_V1',status='EXACT_BYTE_DIGEST_REVIEW_PENDING_PREFIX_GAME_ROLE_BLOCK',source_run=RUN,scope_id=SCOPE,bindings=bind,root_lease_sha256=sha(lb),file_count=1,actual_bytes_hashed=6930416,actual_expected_readme_pins_matched=1,files=[row],files_sha256=sha(canon([row])),source_readme_sha256=r['sha256'],original_frozen_ledgers_unchanged=True,actual_row_parsing=False,actual_prefix_identity_verified=False,actual_legal_paths_replayed=False,proposed_role=f['proposed_role'],no_alias_dedupe_authorized=True,all_prior_coverage_complete=False,global_historical_clearance=False,no_source=True,no_labels=True,no_training=True,wall_seconds=time.monotonic()-start)
 b=canon(rec);need(len(b)<=CAP,'receipt cap')
 with out.open('xb')as q:q.write(b);q.flush();os.fsync(q.fileno())
 need(out.read_bytes()==b,'receipt readback')
 need(h.identity(h.path(root,f['path']).stat())==identity and h.identity(h.path(root,r['path']).stat())==rid,'terminal file stat drift')
 for q,old in pins+[(lf,lb),(rv,rb)]:need(q.read_bytes()==old,'terminal control pin drift')
 guard();print(sha(b),rec['actual_bytes_hashed'])
if __name__=='__main__':main()
