#!/usr/bin/env python3
"""Smallest fixed TAR.GZ group, bounded single gzip/ustar streaming member bytes only."""
import argparse,datetime as dt,hashlib,importlib.util,os,pathlib,re,resource,time,zlib
P=pathlib.Path
RUN='AG05-V3-DIFF-QUARANTINE-DEVREF-20261225';SCOPE='TAR_ATTRIBUTION_SMALLEST_TYPED'
PLAN='7f83c6934e236ee64b735c1ad4b413373480231d71db24ceb384d0f23aafebc1';HELPER='ca5960cc291ebac4373def89cc23f217acf89ed5f98bb979b0e950f70877ccb2'
GROUP='f4abe8fa7c4ef9a32926d61d144be9e4da594094acbacadc0a2d16c218fd2d01';PRIOR='369da42574df712f3f0106a1a01dfb87f7460c8840e6d6fccf6374a4c8c44b09';ADD='83f8bc1b9486f91ff3c1e34bbeff9aa15ab1a4f0b34aa64fb9d67005bcfc5eac'
CAP=65536;DECODE_CAP=2**20;MEMBER_CAP=2**20;ENTRY_CAP=64
def need(x,msg):
 if not x:raise ValueError(msg)
def sha(b):return hashlib.sha256(b).hexdigest()
def helper():
 p=P(__file__).with_name('zip_other_first_member.py');need(sha(p.read_bytes())==HELPER,'exact reviewed first member helper')
 sp=importlib.util.spec_from_file_location('first_member_helper',p);m=importlib.util.module_from_spec(sp);sp.loader.exec_module(m);return m
class GzipBounded:
 """Only one gzip member. Bounded input/output chunks, exact trailer and no extra data."""
 def __init__(self,f,cap,guard):
  self.f=f;self.cap=cap;self.guard=guard;self.z=zlib.decompressobj(31);self.pending=b'';self.total=0;self.terminal=False
 def read(self,n):
  need(type(n)is int and 0<n<=65536,'bounded gzip read')
  out=bytearray()
  while len(out)<n and not self.terminal:
   self.guard()
   data=self.pending
   if not data:data=self.f.read(16384)
   b=self.z.decompress(data,n-len(out));self.pending=self.z.unconsumed_tail;out.extend(b)
   need(self.total+len(out)<=self.cap,'decoded tar cap')
   if self.z.eof:
    need(not self.z.unused_data and not self.pending and self.f.read(1)==b'','trailing or concatenated gzip member')
    self.terminal=True
   elif not data and not b:raise ValueError('truncated gzip trailer')
  self.total+=len(out);return bytes(out)
def exact(z,n):
 b=z.read(n);need(len(b)==n,'truncated tar stream');return b
def octal(b):
 q=b.strip(b'\x00 ');need(bool(q)and re.fullmatch(b'[0-7]+',q)is not None,'unsupported tar numeric field');return int(q,8)
def tar_name(header):
 n=header[:100].split(b'\0',1)[0];magic=header[257:263];need(magic in (b'ustar\x00',b'ustar '),'unsupported tar header magic')
 if magic==b'ustar\x00':
  p=header[345:500].split(b'\0',1)[0]
  if p:n=p+b'/'+n
 try:s=n.decode('ascii','strict')
 except UnicodeError:return None,n.hex(),'UNSAFE_FILENAME_ENCODING'
 name=s[2:]if s.startswith('./')else s
 if not name or name.startswith(('/','\\'))or '\\'in name or any(ord(c)<32 or ord(c)==127 for c in name)or any(x in ('','.','..')for x in name.rstrip('/').split('/')):return None,n.hex(),'UNSAFE_FILENAME'
 if any(x.lower().endswith(('.zip','.tar','.tgz','.gz','.7z','.xz','.zst'))for x in name.split('/')):return name,n.hex(),'NESTED_CONTAINER_UNRESOLVED'
 return name,n.hex(),None
def stream_tar(f,refs,guard):
 z=GzipBounded(f,DECODE_CAP,guard);rows=[];seen=set();exact_names=set();expected={r['name']:r for r in refs};payload=0
 while True:
  header=exact(z,512)
  if header==b'\0'*512:
   need(exact(z,512)==b'\0'*512,'tar single zero block or truncated end')
   while True:
    tail=z.read(65536)
    if not tail:break
    need(not any(tail),'nonzero bytes after tar end')
   need(z.terminal,'gzip exact trailer');break
  need(len(rows)<ENTRY_CAP,'tar entry cap')
  need(octal(header[148:156])==sum(header[:148])+8*32+sum(header[156:]),'tar checksum mismatch')
  name,rawname,issue=tar_name(header);size=octal(header[124:136]);typ=header[156:157];need(0<=size<=MEMBER_CAP,'tar member cap')
  issues=[]
  if issue:issues.append(issue)
  if typ not in (b'0',b'\0'):issues.append('NONREGULAR_OR_EXTENSION_ENTRY_UNRESOLVED')
  if name in seen:issues.append('DUPLICATE_MEMBER_NAME')
  if name is not None:seen.add(name)
  if name not in expected:issues.append('UNEXPECTED_MEMBER')
  dg=hashlib.sha256();left=size
  while left:
   b=exact(z,min(left,65536));dg.update(b);left-=len(b);payload+=len(b)
  pad=(-size)%512
  if pad:need(not any(exact(z,pad)),'nonzero tar padding')
  dig=dg.hexdigest();ref=expected.get(name)
  if ref and (size!=ref['bytes']or dig!=ref['expected_sha256']):issues.append('EXPECTED_LOCAL_SHA_OR_SIZE_MISMATCH')
  role='UNRESOLVED_MEMBER_BLOCK'if issues else ref['role']
  if not issues:exact_names.add(name)
  rows.append(dict(name=name,raw_name_hex=rawname,typeflag_hex=typ.hex(),bytes=size,sha256=dig,role=role,issues=issues))
 missing=sorted(set(expected)-exact_names)
 return rows,missing,payload,z.total
def parse_checksums(raw):
 out={}
 for line in raw.decode('ascii','strict').splitlines():
  m=re.fullmatch(r'([a-f0-9]{64})  ([A-Za-z0-9._-]+)',line);need(m is not None and m[2]not in out,'checksum schema');out[m[2]]=m[1]
 return out
def review_doc(runner):
 return dict(schema='AG07_TAR_ATTRIBUTION_STATIC_REVIEW_V1',agent='AG07',source_run=RUN,scope_id=SCOPE,runner_sha256=runner,plan_sha256=PLAN,first_member_helper_sha256=HELPER,exact_single_archive_expected_10_refs_reviewed=True,single_gzip_bounded_tar_parser_reviewed=True,unknown_nested_nonregular_explicit_block=True,no_extraction_or_deserialization=True,all_prior_prefix_roles_retained=True,no_actual_archive_listing_yet=True,no_legal_replay=True,no_source=True,no_labels=True,no_training=True,global_historical_clearance=False)
def lease_template(bind,cpu,lo,hi,lease_id):
 return dict(schema='AG05_TAR_ATTRIBUTION_MEMBER_ROOT_LEASE_V1',coordinator='Ram Dotman',source_run=RUN,scope_id=SCOPE,lease_id=lease_id,issued_utc=lo.isoformat(),expires_utc=hi.isoformat(),bindings=bind,cpu=cpu,max_cpu_threads=1,max_receipt_bytes=CAP,max_rss_bytes=256*2**20,max_decoded_tar_bytes=DECODE_CAP,max_member_bytes=MEMBER_CAP,max_entries=ENTRY_CAP,exclusive_tar_member_hash_only=True,no_other_heavy_jobs=True,actual_legal_replay_authorized=False,source_generation_authorized=False,labels_authorized=False,training_authorized=False,global_historical_clearance=False,pc_off=True,budget_eur=0)
def main():
 h=helper();c=h.helper();a=argparse.ArgumentParser()
 for k in ('root','review','lease','out'):a.add_argument('--'+k,required=True)
 x=a.parse_args();root=P(x.root).resolve();folder=P(__file__).resolve().parent;pins=[]
 def load(n,pin):
  f=c.pth(root,str((folder/n).relative_to(root)));b=f.read_bytes();need(sha(b)==pin,'exact pin '+n);pins.append((f,b));return c.read_json(b)
 plan=load('TAR-ATTRIBUTION-MEMBER-PLAN.json',PLAN);groups=load('ARCHIVE-CONTAINER-BYTE-ALIAS-GROUPS.json',GROUP);prior=load('OUTER-B1-B5-INTEGRATED-LEDGER.json',PRIOR);add=load('OUTER-ADDITIVE-MANDATORY-LEDGER.json',ADD)
 old={r['path']:r for r in prior['files']+add['files']};need(len(old)==13946,'exact prior inventory')
 g=plan['archive_group'];need(g in groups['groups'] and g['format']=='NON_ZIP_ARCHIVE'and len(g['paths'])==1 and g['bytes']==119444 and plan['expected_member_count']==len(plan['expected_member_refs'])==10 and plan['expected_member_payload_bytes']==541341,'exact smallest fixed tar plan')
 for r in plan['expected_member_refs']:
  if r['prior_role']is not None:
   o=old[r['path']];need(o['sha256']==r['expected_sha256']and o['bytes']==r['bytes']and o['proposed_role']==r['prior_role']and o['independent_exact_file_digest_equality']is True,'exact prior alias refs/roles')
 rv=c.pth(root,x.review);rb=rv.read_bytes();runner=sha(P(__file__).read_bytes());need(c.canon(c.read_json(rb))==c.canon(review_doc(runner)),'exact independent static review')
 lf=c.pth(root,x.lease);lb=lf.read_bytes();l=c.read_json(lb);lo=dt.datetime.fromisoformat(l['issued_utc']);hi=dt.datetime.fromisoformat(l['expires_utc'])
 bind=dict(runner_sha256=runner,plan_sha256=PLAN,first_member_helper_sha256=HELPER,container_groups_sha256=GROUP,prior_ledger_sha256=PRIOR,additive_ledger_sha256=ADD,static_review_sha256=sha(rb))
 need(lo.utcoffset()==hi.utcoffset()==dt.timedelta(0)and lo<=c.utc()<hi and 0<(hi-lo).total_seconds()<=300 and type(l['cpu'])is int and l['cpu']in os.sched_getaffinity(0)and re.fullmatch('DOT-[A-Za-z0-9-]+',l['lease_id'])and c.canon(l)==c.canon(lease_template(bind,l['cpu'],lo,hi,l['lease_id'])),'exact current root lease')
 os.sched_setaffinity(0,{l['cpu']});resource.setrlimit(resource.RLIMIT_AS,(256*2**20,256*2**20));resource.setrlimit(resource.RLIMIT_CPU,(300,301));deadline=time.monotonic()+(hi-c.utc()).total_seconds()
 def guard():
  need(c.utc()<hi and time.monotonic()<deadline,'absolute deadline')
  sv=os.statvfs(root);need(sv.f_bavail*sv.f_frsize>=3017867264+64*2**20+2**20,'storage floor')
 out=root/x.out;need(out.parent==folder and out.parent.resolve()==out.parent and not out.exists()and not out.is_symlink(),'fresh output')
 checks={};sr=plan['checksum_metadata_ref'];f=c.pth(root,sr['path']);ident=c.expected(sr);h.hash_exact(f,sr['bytes'],sr['sha256'],ident,c,guard);checks[sr['path']]=ident
 raw=f.read_bytes();need(parse_checksums(raw)=={P(g['representative']).name:g['sha256'],**{r['name']:r['expected_sha256']for r in plan['expected_member_refs']}},'exact typed checksum metadata')
 pins.append((f,raw))
 for r in plan['expected_member_refs']:
  f=c.pth(root,r['path']);ident=c.expected(r);h.hash_exact(f,r['bytes'],r['expected_sha256'],ident,c,guard);checks[r['path']]=ident
 p=g['representative'];f=c.pth(root,p);ident=c.expected(plan['archive_stat']);h.hash_exact(f,g['bytes'],g['sha256'],ident,c,guard);checks[p]=ident
 fd=os.open(f,os.O_RDONLY|os.O_NOFOLLOW)
 with os.fdopen(fd,'rb',buffering=0)as q:
  need(c.stamp(os.fstat(q.fileno()))==ident,'archive fd identity')
  rows,missing,payload,decoded=stream_tar(q,plan['expected_member_refs'],guard)
  need(c.stamp(os.fstat(q.fileno()))==ident,'archive fd drift')
 ok=not missing and len(rows)==10 and not any(r['issues']for r in rows)and payload==541341
 rec=dict(schema='AG05_TAR_ATTRIBUTION_MEMBER_RECEIPT_V1',source_run=RUN,scope_id=SCOPE,status='SCOPED_EXACT_MEMBER_BYTES_REVIEW_PENDING_SEMANTIC_BLOCK'if ok else'TAR_MEMBER_IDENTITY_BLOCK',bindings=bind,root_lease_sha256=sha(lb),container_sha256=g['sha256'],all_container_path_refs_retained=g['paths'],actual_tar_entries=len(rows),actual_member_payload_bytes=payload,actual_decoded_tar_bytes=decoded,member_rows=rows,member_rows_sha256=sha(c.canon(rows)),missing_or_unverified_expected_names=missing,all_expected_members_exact=ok,checksum_manifest_exact=True,all_prior_prefix_roles_retained=True,no_report_semantic_parse=True,no_model_deserialization=True,no_extraction=True,actual_legal_replay=False,all_prior_coverage_complete=False,global_historical_clearance=False,no_source=True,no_labels=True,no_training=True)
 raw=c.canon(rec);need(len(raw)<=CAP,'receipt cap')
 guard()
 with out.open('xb')as q:q.write(raw);q.flush();os.fsync(q.fileno())
 need(out.read_bytes()==raw,'receipt readback')
 for p,v in checks.items():guard();need(c.stamp(c.pth(root,p).stat())==v,'terminal ref stat drift')
 for q,b in pins+[(lf,lb),(rv,rb)]:need(q.read_bytes()==b,'terminal exact control pin drift')
 guard();print(sha(raw),rec['status'],decoded)
if __name__=='__main__':main()
