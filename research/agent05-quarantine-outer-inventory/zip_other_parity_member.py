#!/usr/bin/env python3
"""Separate fixed scout OR realized parity byte-member proof. No replay or extraction."""
import argparse,datetime as dt,hashlib,importlib.util,os,pathlib,re,resource,time,zipfile
P=pathlib.Path
RUN='AG05-V3-DIFF-QUARANTINE-DEVREF-20261225'
CASES={'SCOUT':('1817240e112665acc32599919cfbeb0c0d33f47b52ae3878e3f4c9b67b9db10a',9,70526),'REALIZED':('ea440d5c95459a0f6c0c84eaffba75303b63c9b2a744f0f58a934462f5d7f365',8,351874)}
CENTRAL='eca7880db2e34d4bb9f0dd4b61335ef0c1b0ad624c743057a82e5c8ff17f2936';IND='62e06e9554c97593a5693903bc642c597385590e0beaa7f8a66328dae5e92b96'
HELPER='ca5960cc291ebac4373def89cc23f217acf89ed5f98bb979b0e950f70877ccb2'
GROUP='f4abe8fa7c4ef9a32926d61d144be9e4da594094acbacadc0a2d16c218fd2d01';B3='0e7c86bd67b609bb3af266a79c2cfeffd2362870ad0da418e7de1138e87390e1'
PRIOR='369da42574df712f3f0106a1a01dfb87f7460c8840e6d6fccf6374a4c8c44b09';ADD='83f8bc1b9486f91ff3c1e34bbeff9aa15ab1a4f0b34aa64fb9d67005bcfc5eac'
CAP=65536
def need(x,msg):
 if not x:raise ValueError(msg)
def sha(b):return hashlib.sha256(b).hexdigest()
def helper():
 p=P(__file__).with_name('zip_other_first_member.py');need(sha(p.read_bytes())==HELPER,'exact reviewed first member helper')
 sp=importlib.util.spec_from_file_location('first_member_helper',p);m=importlib.util.module_from_spec(sp);sp.loader.exec_module(m);return m
def scope(case):return 'ZIP_OTHER_'+case+'_PARITY_TYPED'
def review_doc(case,runner):
 plan,count,total=CASES[case]
 return dict(schema='AG07_ZIP_OTHER_PARITY_TYPED_MEMBER_STATIC_REVIEW_V1',agent='AG07',source_run=RUN,scope_id=scope(case),runner_sha256=runner,plan_sha256=plan,central_receipt_sha256=CENTRAL,independent_central_receipt_sha256=IND,first_member_helper_sha256=HELPER,exact_group_2_copies_member_count=count,exact_group_decoded_bytes=total,local_prior_and_source_metadata_refs_reviewed=True,typed_report_sha_relationships_reviewed=True,typed_member_manifest_schema_reviewed=True,all_source_code_and_raw_prefix_semantic_obligations_retained=True,no_actual_member_read_yet=True,no_legal_replay=True,no_source=True,no_labels=True,no_training=True,global_historical_clearance=False)
def lease_template(case,bind,cpu,lo,hi,lease_id):
 _,count,total=CASES[case]
 return dict(schema='AG05_ZIP_OTHER_PARITY_TYPED_MEMBER_ROOT_LEASE_V1',coordinator='Ram Dotman',source_run=RUN,scope_id=scope(case),lease_id=lease_id,issued_utc=lo.isoformat(),expires_utc=hi.isoformat(),bindings=bind,cpu=cpu,max_cpu_threads=1,max_receipt_bytes=CAP,max_rss_bytes=256*2**20,decoded_cap=total,exact_member_count=count,exclusive_member_hash_only=True,no_other_heavy_jobs=True,actual_legal_replay_authorized=False,source_generation_authorized=False,labels_authorized=False,training_authorized=False,global_historical_clearance=False,pc_off=True,budget_eur=0)
def stream(z,central,refs,report_name,report_fields,total_cap,c,guard):
 infos=z.infolist();need(len(infos)==len(central)==len(refs),'exact member count')
 result=[];manifest=None;report=None;total=0
 for i,row,ref in zip(infos,central,refs):
  need(i.filename==row['name']==ref['name']and i.file_size==row['decoded']==ref['bytes']and i.compress_size==row['compressed']and i.CRC==row['crc']and i.compress_type==row['method']==8 and i.flag_bits==row['flags']==0 and i.external_attr==row['external_attr']and i.header_offset==row['local_header_offset']and not row['issues'] and not i.is_dir(),'exact prior central tuple')
  dg=hashlib.sha256();n=0;buf=bytearray()if i.filename in ('MANIFEST-SHA256.json',report_name)else None
  with z.open(i,'r')as f:
   while True:
    guard();b=f.read(65536)
    if not b:break
    n+=len(b);total+=len(b);need(n<=ref['bytes']and total<=total_cap,'exact decoded cap');dg.update(b)
    if buf is not None:need(len(buf)+len(b)<=65536,'typed metadata buffer cap');buf.extend(b)
  h=dg.hexdigest();need(n==ref['bytes'],'exact member size')
  expected=ref['expected_ref']
  if i.filename=='MANIFEST-SHA256.json':
   need(expected is None and ref['proposed_role']=='TYPED_EXACT_MEMBER_DIGEST_MANIFEST_PENDING','typed manifest plan');manifest=c.read_json(bytes(buf));role='TYPED_MEMBER_MANIFEST_EXACT'
  else:
   need(expected is not None and h==expected['sha256']and n==expected['bytes'],'exact member/local byte alias mismatch')
   role={'EXACT_PRIOR_BYTE_ALIAS_PENDING_MEMBER_HASH':'EXACT_PRIOR_BYTE_ALIAS_ROLE_RETAINED','LOCAL_TYPED_REPORT_BYTE_ALIAS_PENDING':'TYPED_REPORT_LOCAL_BYTE_ALIAS_ROLE_PENDING','LOCAL_SOURCE_CODE_BYTE_ALIAS_ONLY_PENDING':'SOURCE_CODE_EXACT_BYTE_ALIAS_SEMANTIC_SCOPE_PENDING'}[ref['proposed_role']]
   if i.filename==report_name:report=c.read_json(bytes(buf))
  result.append(dict(name=i.filename,bytes=n,sha256=h,role=role,expected_ref=expected))
 need(total==total_cap and manifest=={r['name']:r['sha256']for r in result if r['name']!='MANIFEST-SHA256.json'} and type(report)is dict and all(report[k]==v for k,v in report_fields.items()),'exact typed manifest/report member digest ledger')
 return result,total
def main():
 h=helper();c=h.helper();a=argparse.ArgumentParser()
 for k in ('root','review','lease','out'):a.add_argument('--'+k,required=True)
 a.add_argument('--case',choices=tuple(CASES),required=True);x=a.parse_args();root=P(x.root).resolve();folder=P(__file__).resolve().parent
 plan_sha,count,total=CASES[x.case];pins=[]
 def load(n,pin):
  f=c.pth(root,str((folder/n).relative_to(root)));b=f.read_bytes();need(sha(b)==pin,'exact pin '+n);pins.append((f,b));return c.read_json(b)
 plan=load('ZIP-OTHER-'+x.case+'-PARITY-MEMBER-PLAN.json',plan_sha);cent=load('E119-CENTRAL-ACTUAL.json',CENTRAL);ind=load('E119-AG07-ACTUAL.json',IND);groups=load('ARCHIVE-CONTAINER-BYTE-ALIAS-GROUPS.json',GROUP);b3=load('HASH-B3-PLAN.json',B3);p=load('OUTER-B1-B5-INTEGRATED-LEDGER.json',PRIOR);add=load('OUTER-ADDITIVE-MANDATORY-LEDGER.json',ADD)
 old={v['path']:v for v in p['files']+add['files']};need(len(old)==13946,'exact prior inventory union')
 need(ind['producer_receipt_sha256']==CENTRAL and ind['groups_sha256']==cent['groups_sha256']==sha(c.canon(cent['groups']))and ind['exact_all_copy_metadata_and_blocked_disposition_equality']is True and ind['member_payload_bytes_read']==0,'exact E119 pair')
 for n in ('E119-CENTRAL-EXIT.txt','E119-AG07-EXIT.txt'):
  f=folder/n;b=f.read_bytes();need(b==b'0\n','actual terminal exit');pins.append((f,b))
 g=next(z for z in cent['groups']if z['container_sha256']==plan['group']['container_sha256'])
 need(g==plan['group']and g['status']=='CENTRAL_TUPLES_EXACT_MEMBER_PROOF_PENDING'and len(g['paths'])==2 and plan['member_count']==count and plan['decoded_bytes']==total and plan['scope_id']==scope(x.case)and plan['all_prior_raw_and_prefix_roles_retained']is True and plan['all_source_code_semantic_path_obligations_retained']is True,'exact separate case scope')
 orig=next(o for o in groups['groups']if o['sha256']==g['container_sha256']);need(orig['paths']==g['paths']and orig['format']=='ZIP','exact container pair')
 for ref in [r['expected_ref']for r in plan['member_plan']if r['proposed_role']=='EXACT_PRIOR_BYTE_ALIAS_PENDING_MEMBER_HASH']+plan['external_prior_refs']:
  v=old[ref['path']];need(v['sha256']==ref['sha256']and v['bytes']==ref['bytes']and v['proposed_role']==ref['prior_role']and v['independent_exact_file_digest_equality']is True,'exact prior byte alias reference and role unchanged')
 rv=c.pth(root,x.review);rb=rv.read_bytes();runner=sha(P(__file__).read_bytes());need(c.canon(c.read_json(rb))==c.canon(review_doc(x.case,runner)),'exact independent static review')
 lf=c.pth(root,x.lease);lb=lf.read_bytes();l=c.read_json(lb);lo=dt.datetime.fromisoformat(l['issued_utc']);hi=dt.datetime.fromisoformat(l['expires_utc'])
 bind=dict(runner_sha256=runner,plan_sha256=plan_sha,central_receipt_sha256=CENTRAL,independent_central_receipt_sha256=IND,first_member_helper_sha256=HELPER,prior_ledger_sha256=PRIOR,additive_ledger_sha256=ADD,static_review_sha256=sha(rb))
 need(lo.utcoffset()==hi.utcoffset()==dt.timedelta(0)and lo<=c.utc()<hi and 0<(hi-lo).total_seconds()<=300 and type(l['cpu'])is int and l['cpu']in os.sched_getaffinity(0)and re.fullmatch('DOT-[A-Za-z0-9-]+',l['lease_id'])and c.canon(l)==c.canon(lease_template(x.case,bind,l['cpu'],lo,hi,l['lease_id'])),'exact current root lease')
 os.sched_setaffinity(0,{l['cpu']});resource.setrlimit(resource.RLIMIT_AS,(256*2**20,256*2**20));resource.setrlimit(resource.RLIMIT_CPU,(300,301));deadline=time.monotonic()+(hi-c.utc()).total_seconds()
 def guard():
  need(c.utc()<hi and time.monotonic()<deadline,'absolute deadline')
  sv=os.statvfs(root);need(sv.f_bavail*sv.f_frsize>=3017867264+64*2**20+2**20,'storage floor')
 out=root/x.out;need(out.parent==folder and out.parent.resolve()==out.parent and not out.exists()and not out.is_symlink(),'fresh output')
 stats={r['path']:r for r in b3['files']};checks={};meter=[0]
 for path in g['paths']:
  f=c.pth(root,path);ident=c.expected(stats[path]);h.hash_exact(f,orig['bytes'],orig['sha256'],ident,c,guard);checks[path]=ident
  need(c.read_meta(f,ident,guard,meter)==g['representative_central'],'exact renewed prior central')
 refs=plan['member_plan']
 for r in refs:
  ref=r['expected_ref']
  if ref is None:continue
  f=c.pth(root,ref['path']);ident=c.expected(r['stat']);h.hash_exact(f,ref['bytes'],ref['sha256'],ident,c,guard);checks[ref['path']]=ident
 f=c.pth(root,g['paths'][0]);fd=os.open(f,os.O_RDONLY|os.O_NOFOLLOW)
 with os.fdopen(fd,'rb')as q:
  need(c.stamp(os.fstat(q.fileno()))==checks[g['paths'][0]],'representative fd identity')
  with zipfile.ZipFile(q)as z:rows,n=stream(z,g['representative_central']['rows'],refs,plan['report_name'],plan['report_exact_fields'],total,c,guard)
  need(c.stamp(os.fstat(q.fileno()))==checks[g['paths'][0]],'representative fd drift')
 rec=dict(schema='AG05_ZIP_OTHER_PARITY_TYPED_MEMBER_RECEIPT_V1',source_run=RUN,scope_id=scope(x.case),status='SCOPED_EXACT_MEMBER_BYTES_REVIEW_PENDING_SEMANTIC_BLOCK',bindings=bind,root_lease_sha256=sha(lb),container_sha256=g['container_sha256'],all_container_path_refs_retained=g['paths'],actual_member_count=count,actual_decoded_bytes=n,member_rows=rows,member_rows_sha256=sha(c.canon(rows)),all_members_exact_byte_or_typed_manifest=True,typed_manifest_exact=True,typed_report_fields_exact=True,external_prior_refs=plan['external_prior_refs'],external_prior_refs_rehashed=False,all_prior_raw_and_prefix_roles_retained=True,all_source_code_semantic_path_obligations_retained=True,report_claims_not_recomputed=True,equalgame_package_py_size_mismatch_unresolved=plan['equalgame_package_py_size_mismatch_unresolved'],all_prior_coverage_complete=False,global_historical_clearance=False,no_alias_dedupe_authorized=True,no_extraction=True,actual_legal_replay=False,no_source=True,no_labels=True,no_training=True)
 raw=c.canon(rec);need(len(raw)<=CAP,'receipt cap')
 guard()
 with out.open('xb')as q:q.write(raw);q.flush();os.fsync(q.fileno())
 need(out.read_bytes()==raw,'receipt readback')
 for path,ident in checks.items():guard();need(c.stamp(c.pth(root,path).stat())==ident,'terminal ref stat drift')
 for q,oldraw in pins+[(rv,rb),(lf,lb)]:need(q.read_bytes()==oldraw,'terminal exact control pin drift')
 guard();print(sha(raw),n,len(raw))
if __name__=='__main__':main()
