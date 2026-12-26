#!/usr/bin/env python3
"""Smallest independently parsed ZIP group only, exact static source byte aliases."""
import argparse,datetime as dt,hashlib,os,pathlib,re,resource,stat,time,zipfile,importlib.util
P=pathlib.Path
PLAN='79c0ebd4e079618637b8855f4901eccce4d191680acdacd266a8d9dc5a501e4d'
CENTRAL='eca7880db2e34d4bb9f0dd4b61335ef0c1b0ad624c743057a82e5c8ff17f2936'
IND='62e06e9554c97593a5693903bc642c597385590e0beaa7f8a66328dae5e92b96'
HELPER='32e66a47aa7a9f95780b8686fb0db239029068761193d1c948a6639ba981e54d'
GROUP='f4abe8fa7c4ef9a32926d61d144be9e4da594094acbacadc0a2d16c218fd2d01';B3='0e7c86bd67b609bb3af266a79c2cfeffd2362870ad0da418e7de1138e87390e1'
RUN='AG05-V3-DIFF-QUARANTINE-DEVREF-20261225';SCOPE='ZIP_OTHER_FIRST_ADAPTIVE_CODE_TYPED';CAP=16384
def need(x,msg):
 if not x:raise ValueError(msg)
def sha(b):return hashlib.sha256(b).hexdigest()
def helper():
 p=P(__file__).with_name('zip_other_central.py');need(sha(p.read_bytes())==HELPER,'exact reviewed central helper')
 sp=importlib.util.spec_from_file_location('othercentral',p);m=importlib.util.module_from_spec(sp);sp.loader.exec_module(m);return m
def review_doc(runner):
 return dict(schema='AG07_ZIP_OTHER_FIRST_MEMBER_STATIC_REVIEW_V1',agent='AG07',source_run=RUN,scope_id=SCOPE,runner_sha256=runner,plan_sha256=PLAN,central_receipt_sha256=CENTRAL,independent_central_receipt_sha256=IND,central_helper_sha256=HELPER,exact_smallest_group_2_copies_4_members_reviewed=True,code_documents_and_checksum_schema_reviewed=True,direct_historical_reference_gap_retained=True,no_archive_member_read_yet=True,no_legal_replay=True,no_source=True,no_labels=True,no_training=True,global_historical_clearance=False)
def lease_template(binding,cpu,lo,hi,lease_id):
 return dict(schema='AG05_ZIP_OTHER_FIRST_MEMBER_ROOT_LEASE_V1',coordinator='Ram Dotman',source_run=RUN,scope_id=SCOPE,lease_id=lease_id,issued_utc=lo.isoformat(),expires_utc=hi.isoformat(),bindings=binding,cpu=cpu,max_cpu_threads=1,max_receipt_bytes=CAP,max_rss_bytes=256*2**20,decoded_cap=14200,exclusive_member_hash_only=True,no_other_heavy_jobs=True,actual_legal_replay_authorized=False,source_generation_authorized=False,labels_authorized=False,training_authorized=False,global_historical_clearance=False,pc_off=True,budget_eur=0)
def hash_exact(f,n,h,ident,c,guard):
 guard();need(c.stamp(f.stat())==ident and ident[3]==n,'initial stat drift')
 fd=os.open(f,os.O_RDONLY|os.O_NOFOLLOW)
 with os.fdopen(fd,'rb',buffering=0)as q:
  need(c.stamp(os.fstat(q.fileno()))==ident,'fd drift');dg=hashlib.sha256();size=0
  while True:
   guard();b=q.read(65536)
   if not b:break
   size+=len(b);need(size<=n,'byte bound');dg.update(b)
  need(c.stamp(os.fstat(q.fileno()))==ident,'fd drift after read')
 need(size==n and dg.hexdigest()==h and c.stamp(f.stat())==ident,'exact ref digest/size/stat')
def parse_sums(b):
 text=b.decode('ascii','strict');need(text.endswith('\n'),'checksum LF')
 out={}
 for line in text.splitlines():
  m=re.fullmatch(r'([a-f0-9]{64})  (adaptive\.py|nnue_probe\.cpp|README\.md)',line);need(m is not None and m[2]not in out,'checksum format/name')
  out[m[2]]=m[1]
 need(set(out)=={'adaptive.py','nnue_probe.cpp','README.md'},'exact three checksum entries');return out
def stream(z,central,refs,guard):
 infos=z.infolist();need(len(infos)==len(central)==len(refs)==4,'exact member count')
 result=[];sums=None;total=0
 for i,row,ref in zip(infos,central,refs):
  need(i.filename==row['name']==ref['name'] and i.file_size==row['decoded']==ref['bytes']and i.compress_size==row['compressed']and i.CRC==row['crc']and i.compress_type==row['method']==8 and i.flag_bits==row['flags']==0 and i.external_attr==row['external_attr']and i.header_offset==row['local_header_offset']and not row['issues'] and not i.is_dir(),'exact prior central tuple')
  dg=hashlib.sha256();n=0;buf=bytearray()
  with z.open(i,'r')as f:
   while True:
    guard();b=f.read(4096)
    if not b:break
    n+=len(b);total+=len(b);need(n<=ref['bytes']and total<=14200,'exact decoded cap');dg.update(b)
    if i.filename=='SHA256SUMS':buf.extend(b)
  h=dg.hexdigest();need(n==ref['bytes']and h==ref['sha256'],'exact local alias mismatch')
  if i.filename=='SHA256SUMS':sums=parse_sums(bytes(buf))
  result.append(dict(name=i.filename,bytes=n,sha256=h,local_static_ref=ref,role=ref['proposed_role']))
 need(total==14200 and sums=={r['name']:r['sha256']for r in result if r['name']!='SHA256SUMS'},'typed checksum exact actual member ledger')
 return result,total
def main():
 c=helper();a=argparse.ArgumentParser()
 for k in ('root','review','lease','out'):a.add_argument('--'+k,required=True)
 x=a.parse_args();root=P(x.root).resolve();folder=P(__file__).resolve().parent
 pins=[]
 def load(name,h):
  f=c.pth(root,str((folder/name).relative_to(root)));b=f.read_bytes();need(sha(b)==h,'exact pin '+name);pins.append((f,b));return c.read_json(b)
 plan=load('ZIP-OTHER-FIRST-TYPED-MEMBER-PLAN.json',PLAN);cent=load('E119-CENTRAL-ACTUAL.json',CENTRAL);ind=load('E119-AG07-ACTUAL.json',IND);groups=load('ARCHIVE-CONTAINER-BYTE-ALIAS-GROUPS.json',GROUP);b3=load('HASH-B3-PLAN.json',B3)
 need(ind['producer_receipt_sha256']==CENTRAL and ind['groups_sha256']==cent['groups_sha256']==sha(c.canon(cent['groups']))and ind['exact_all_copy_metadata_and_blocked_disposition_equality']is True and ind['member_payload_bytes_read']==0 and ind['all_member_roles_unresolved']is True,'exact independent E119 metadata')
 for n in ('E119-CENTRAL-EXIT.txt','E119-AG07-EXIT.txt'):
  f=folder/n;b=f.read_bytes();need(b==b'0\n','actual E119 exits');pins.append((f,b))
 g=min((g for g in cent['groups']if g['status']=='CENTRAL_TUPLES_EXACT_MEMBER_PROOF_PENDING'),key=lambda g:(g['representative_central']['declared_decoded_bytes'],g['container_sha256']))
 need(g==plan['group']and plan['member_count']==4 and plan['decoded_bytes']==14200 and len(g['paths'])==2,'fixed deterministic first group')
 orig=next(o for o in groups['groups']if o['sha256']==g['container_sha256']);need(orig['paths']==g['paths']and orig['format']=='ZIP','exact container pair')
 rv=c.pth(root,x.review);rb=rv.read_bytes();runner=sha(P(__file__).read_bytes());need(c.canon(c.read_json(rb))==c.canon(review_doc(runner)),'exact independent static review')
 lf=c.pth(root,x.lease);lb=lf.read_bytes();l=c.read_json(lb);lo=dt.datetime.fromisoformat(l['issued_utc']);hi=dt.datetime.fromisoformat(l['expires_utc'])
 bind=dict(runner_sha256=runner,plan_sha256=PLAN,central_receipt_sha256=CENTRAL,independent_central_receipt_sha256=IND,central_helper_sha256=HELPER,static_review_sha256=sha(rb))
 need(lo.utcoffset()==hi.utcoffset()==dt.timedelta(0)and lo<=c.utc()<hi and 0<(hi-lo).total_seconds()<=300 and type(l['cpu'])is int and l['cpu']in os.sched_getaffinity(0)and re.fullmatch('DOT-[A-Za-z0-9-]+',l['lease_id'])and c.canon(l)==c.canon(lease_template(bind,l['cpu'],lo,hi,l['lease_id'])),'exact current root lease')
 os.sched_setaffinity(0,{l['cpu']});resource.setrlimit(resource.RLIMIT_AS,(256*2**20,256*2**20));resource.setrlimit(resource.RLIMIT_CPU,(300,301));deadline=time.monotonic()+(hi-c.utc()).total_seconds()
 def guard():
  need(c.utc()<hi and time.monotonic()<deadline,'absolute deadline')
  sv=os.statvfs(root);need(sv.f_bavail*sv.f_frsize>=3017867264+64*2**20+2**20,'storage floor')
 out=root/x.out;need(out.parent==folder and out.parent.resolve()==out.parent and not out.exists()and not out.is_symlink(),'fresh output')
 stats={r['path']:r for r in b3['files']};checks={};meter=[0]
 for p in g['paths']:
  f=c.pth(root,p);ident=c.expected(stats[p]);hash_exact(f,orig['bytes'],orig['sha256'],ident,c,guard);checks[p]=ident
  need(c.read_meta(f,ident,guard,meter)==g['representative_central'],'exact renewed central')
 refs=plan['local_static_refs']
 for r in refs:
  f=c.pth(root,r['path']);ident=c.expected(r['stat']);hash_exact(f,r['bytes'],r['sha256'],ident,c,guard);checks[r['path']]=ident
 f=c.pth(root,g['paths'][0]);fd=os.open(f,os.O_RDONLY|os.O_NOFOLLOW)
 with os.fdopen(fd,'rb')as q:
  need(c.stamp(os.fstat(q.fileno()))==checks[g['paths'][0]],'representative fd identity')
  with zipfile.ZipFile(q)as z:rows,total=stream(z,g['representative_central']['rows'],refs,guard)
  need(c.stamp(os.fstat(q.fileno()))==checks[g['paths'][0]],'representative fd drift')
 # Direct external reference is metadata-only stat, never opened/hashed.
 gap=plan['direct_historical_reference_gap'];need(c.stamp(c.pth(root,gap['path']).stat())==c.expected(gap['stat']),'external direct ref stat drift')
 rec=dict(schema='AG05_ZIP_OTHER_FIRST_TYPED_MEMBER_RECEIPT_V1',source_run=RUN,scope_id=SCOPE,status='SCOPED_EXACT_MEMBER_BYTES_REVIEW_PENDING_DIRECT_REFERENCE_BLOCK',bindings=bind,root_lease_sha256=sha(lb),container_sha256=g['container_sha256'],all_container_path_refs_retained=g['paths'],actual_member_count=4,actual_decoded_bytes=total,member_rows=rows,member_rows_sha256=sha(c.canon(rows)),all_members_exact_local_byte_alias=True,typed_checksum_manifest_exact=True,direct_historical_reference_gap=gap,all_other_63_groups_unresolved=True,all_prior_coverage_complete=False,global_historical_clearance=False,no_extraction=True,no_alias_dedupe_authorized=True,actual_legal_replay=False,no_source=True,no_labels=True,no_training=True)
 b=c.canon(rec);need(len(b)<=CAP,'receipt cap')
 guard()
 with out.open('xb')as q:q.write(b);q.flush();os.fsync(q.fileno())
 need(out.read_bytes()==b,'receipt readback')
 for p,ident in checks.items():guard();need(c.stamp(c.pth(root,p).stat())==ident,'terminal ref stat drift')
 need(c.stamp(c.pth(root,gap['path']).stat())==c.expected(gap['stat']),'terminal external direct ref stat drift')
 for f,old in pins+[(rv,rb),(lf,lb)]:need(f.read_bytes()==old,'terminal control pin drift')
 guard();print(sha(b),total,len(b))
if __name__=='__main__':main()
