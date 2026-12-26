#!/usr/bin/env python3
"""Independent central-only metadata proof for remaining 64 ZIP groups; all member roles unresolved."""
import argparse,datetime as dt,os,pathlib,resource,stat,time
import verify_zip_sequence_central as c
P=pathlib.Path
RUN=c.RUN;SCOPE='ZIP_OTHER_64_CENTRAL_ONLY'
PINS={'plan':'b1dacf66b1965f32c4c974b7d14164947cf7b814630ca1cc67ffaa18d802824b','groups':c.PINS['groups'],'role':'53c476692c6a94f1a7f7d1e94f63cf5c150ab5933f43f7b02c2beae22982a5b6','b3_plan':c.PINS['b3_plan'],'runner':'32e66a47aa7a9f95780b8686fb0db239029068761193d1c948a6639ba981e54d','review':'ec642a2ed29d3e8d5912f1652010199e75870774662eb0dac49a20796515ef6a'}
HELPER='625ee3cad1877d47408c3c34351872348b643e31913b3e97767e447e5da9d095'
req=c.req;sha=c.sha;canon=c.canon;u=c.u
def read_meta(f,ident,guard,meter):
 guard();req(c.stamp(f.stat())==ident and stat.S_ISREG(ident[2])and ident[3]>=22,'archive identity/size drift')
 fd=os.open(f,os.O_RDONLY|os.O_NOFOLLOW)
 try:
  req(c.stamp(os.fstat(fd))==ident,'fd identity drift')
  def read(n,off):
   guard();req(n>=0 and off>=0 and meter[0]+n<=16*2**20,'total central byte cap');b=os.pread(fd,n,off);meter[0]+=len(b);req(len(b)==n,'central metadata truncated');return b
  e=read(22,ident[3]-22);n=u(e,10,2);size=u(e,12,4);off=u(e,16,4)
  req(e[:4]==b'PK\x05\x06' and u(e,4,2)==u(e,6,2)==u(e,20,2)==0 and u(e,8,2)==n and n<=512 and size<=2**20 and off+size==ident[3]-22,'unsupported EOCD/comment/ZIP64 or central limits')
  raw=read(size,off);req(c.stamp(os.fstat(fd))==ident,'fd identity drift after central')
 finally:os.close(fd)
 req(c.stamp(f.stat())==ident,'archive identity drift after central')
 j=0;rows=[];names=set();offsets=set()
 while j<len(raw):
  guard();req(j+46<=len(raw),'truncated central record');h=raw[j:j+46]
  nl=u(h,28,2);el=u(h,30,2);cl=u(h,32,2);end=j+46+nl+el+cl
  req(h[:4]==b'PK\x01\x02' and end<=len(raw) and 0<nl<=1024,'malformed central record/name bound')
  nb=raw[j+46:j+46+nl];extra=raw[j+46+nl:j+46+nl+el];comment=raw[j+46+nl+el:end];flags=u(h,8,2);method=u(h,10,2);crc=u(h,16,4);cs=u(h,20,4);us=u(h,24,4);ea=u(h,38,4);loc=u(h,42,4)
  issues=[]
  try:nm=nb.decode('utf-8'if flags&2048 else 'ascii','strict')
  except UnicodeError:nm=None;issues.append('UNSUPPORTED_NAME_ENCODING')
  if nm is not None:
   if not nm or nm.startswith(('/','\\')) or '\\'in nm or any(ord(x)<32 or ord(x)==127 for x in nm) or any(x in ('','.','..')for x in nm.rstrip('/').split('/')):issues.append('UNSAFE_NAME')
   if nm.casefold()in names:issues.append('DUPLICATE_CASEFOLD_NAME')
   names.add(nm.casefold())
   if any(x.lower().endswith(('.zip','.tar','.tgz','.gz','.7z','.xz','.zst'))for x in nm.split('/')):issues.append('NESTED_CONTAINER_UNRESOLVED')
   if nm.endswith('/'):issues.append('DIRECTORY_ENTRY_UNRESOLVED')
  if flags not in (0,2048) or method not in (0,8)or u(h,34,2) or stat.S_IFMT(ea>>16)not in (0,stat.S_IFREG):issues.append('UNSUPPORTED_ENTRY_FEATURE')
  if loc in offsets or loc+30+nl+cs>off or cs>=2**32-1 or us>=2**32-1:issues.append('UNSUPPORTED_LOCAL_OFFSET_OR_ZIP64')
  offsets.add(loc)
  rows.append(dict(name=nm,name_bytes_hex=nb.hex()if nm is None else None,central_record_sha256=sha(raw[j:end]),decoded=us,compressed=cs,crc=crc,method=method,flags=flags,external_attr=ea,local_header_offset=loc,extra_bytes=el,comment_bytes=cl,extra_sha256=sha(extra),comment_sha256=sha(comment),issues=issues,role='UNRESOLVED_MEMBER_PAYLOAD_AND_SEMANTIC_PROOF_REQUIRED'));j=end
 req(j==len(raw)and len(rows)==n,'central count mismatch')
 return dict(eocd_sha256=sha(e),central_sha256=sha(raw),central_bytes=len(raw)+22,row_count=n,declared_decoded_bytes=sum(x['decoded']for x in rows),rows_sha256=sha(canon(rows)),rows=rows)
def lease_doc(l,b):
 lo=dt.datetime.fromisoformat(l['issued_utc']);hi=dt.datetime.fromisoformat(l['expires_utc'])
 req(lo.utcoffset()==hi.utcoffset()==dt.timedelta(0)and lo<=c.now()<hi and 0<(hi-lo).total_seconds()<=300,'current independent metadata lease')
 expected=dict(schema='AG07_ZIP_OTHER_CENTRAL_TERMINAL_VERIFICATION_LEASE_V1',coordinator='Ram Dotman',source_run=RUN,scope_id=SCOPE,lease_id=l['lease_id'],issued_utc=l['issued_utc'],expires_utc=l['expires_utc'],bindings=b,producer_exit=0,no_active_central_process=True,no_other_heavy_jobs=True,max_cpu_threads=1,max_receipt_bytes=2**20,max_rss_bytes=256*2**20,max_central_bytes=16*2**20,exclusive_central_metadata_only=True,member_payload_read_authorized=False,archive_decode_authorized=False,source_generation_authorized=False,labels_authorized=False,training_authorized=False,global_historical_clearance=False,pc_off=True,budget_eur=0)
 req(canon(l)==canon(expected) and type(l['lease_id'])is str and l['lease_id'].startswith('DOT-'),'exact root lease');return hi
def main():
 a=argparse.ArgumentParser()
 for k in ('root','plan','groups','role','b3-plan','runner','review','producer-lease','producer-receipt','verification-lease','out'):a.add_argument('--'+k,required=True)
 q=a.parse_args();root=P(q.root).resolve()
 names=[*PINS,'producer_lease','producer_receipt','verification_lease'];raw={k:c.path(root,getattr(q,k)).read_bytes()for k in names}
 for k,h in PINS.items():req(sha(raw[k])==h,'exact static pin '+k)
 req(sha(P(c.__file__).read_bytes())==HELPER,'own exact central helper')
 b={k+'_sha256':sha(raw[k])for k in names if k!='verification_lease'};b['verifier_sha256']=sha(P(__file__).read_bytes());b['independent_central_helper_sha256']=HELPER
 l=c.parse(raw['verification_lease']);expiry=lease_doc(l,b);req(len(os.sched_getaffinity(0))==1,'one CPU');resource.setrlimit(resource.RLIMIT_AS,(256*2**20,256*2**20));resource.setrlimit(resource.RLIMIT_CPU,(300,301));start=time.monotonic();deadline=start+(expiry-c.now()).total_seconds()
 def guard():
  req(c.now()<expiry and time.monotonic()<deadline,'absolute deadline');sv=os.statvfs(root);req(sv.f_bavail*sv.f_frsize>=3017867264+64*2**20+2**20,'storage floor')
 plan=c.parse(raw['plan']);grp=c.parse(raw['groups']);role=c.parse(raw['role']);b3=c.parse(raw['b3_plan']);prod=c.parse(raw['producer_receipt']);pl=c.parse(raw['producer_lease'])
 pb=dict(runner_sha256=PINS['runner'],plan_sha256=PINS['plan'],container_groups_sha256=PINS['groups'],prior_role_component_sha256=PINS['role'],b3_plan_sha256=PINS['b3_plan'],static_review_sha256=PINS['review'])
 req(prod['schema']=='AG05_ZIP_OTHER_CENTRAL_RECEIPT_V1' and prod['source_run']==RUN and prod['scope_id']==SCOPE and prod['status']=='CENTRAL_DISCOVERY_COMPLETE_ALL_MEMBER_ROLES_UNRESOLVED' and prod['bindings']==pb==pl['bindings'] and prod['root_lease_sha256']==b['producer_lease_sha256'],'exact actual producer metadata receipt')
 req(prod['member_payload_bytes_read']==prod['local_header_bytes_read']==0 and prod['actual_member_decode']is False and prod['all_prior_coverage_complete']is False and prod['global_historical_clearance']is False and prod['no_source']is True and prod['no_labels']is True and prod['no_training']is True,'metadata only scope')
 allg={(x['sha256'],x['bytes']):x for x in grp['groups']};proved={(x['container_sha256'],x['container_bytes'])for x in role['proved_groups']};rest={(x['container_sha256'],x['bytes']):x for x in plan['groups']}
 req(len(allg)==542 and len(proved)==432 and len(rest)==110 and not(proved&set(rest))and set(allg)==proved|set(rest),'exact group complement')
 todo=[x for x in plan['groups']if x['format']=='ZIP'];paths=[n for x in todo for n in x['paths']];req(len(todo)==64 and len(paths)==len(set(paths))==105,'all64 groups/105 paths')
 stats={x['path']:x for x in b3['files']};ident={}
 for g in todo:
  x=allg[g['container_sha256'],g['bytes']];req(x['paths']==g['paths'] and x['format']=='ZIP','group exact')
  for n in g['paths']:
   s=stats[n];ident[n]=tuple(s[k]for k in ('dev','inode','mode','bytes','mtime_ns','ctime_ns'));req(ident[n][3]==g['bytes']and c.stamp(c.path(root,n).stat())==ident[n],'actual B3 identity')
 meter=[0];rows=[]
 for g in todo:
  copies=[];rep=None;bad=False
  for n in g['paths']:
   guard()
   try:
    z=read_meta(c.path(root,n),ident[n],guard,meter)
    if rep is None:rep=z
    same=z==rep;bad|=not same;copies.append(dict(path=n,status='CENTRAL_DIRECTORY_PARSED'if same else'CENTRAL_COPY_MISMATCH',central_sha256=z['central_sha256'],eocd_sha256=z['eocd_sha256'],rows_sha256=z['rows_sha256'],row_count=z['row_count'],central_bytes=z['central_bytes']))
   except (ValueError,OSError)as ex:
    guard();bad=True;copies.append(dict(path=n,status='CENTRAL_COPY_BLOCK',reason=str(ex)[:160]))
  rows.append(dict(container_sha256=g['container_sha256'],paths=g['paths'],copies=copies,representative_central=rep,status='CENTRAL_GROUP_BLOCK'if bad or rep is None or any(x['issues']for x in rep['rows'])else'CENTRAL_TUPLES_EXACT_MEMBER_PROOF_PENDING'))
 req(rows==prod['groups'] and sha(canon(rows))==prod['groups_sha256'] and sum(len(g['copies'])for g in rows)==105 and len(rows)==64 and meter[0]==prod['actual_central_metadata_bytes_read'] and sum(g['status']=='CENTRAL_GROUP_BLOCK'for g in rows)==prod['blocked_groups'],'independent exact metadata including every blocked disposition')
 def terminal():
  guard()
  for n,s in ident.items():req(c.stamp(c.path(root,n).stat())==s,'terminal archive identity drift')
  for k in names:req(c.path(root,getattr(q,k)).read_bytes()==raw[k],'terminal control drift')
  guard()
 terminal();out=root/q.out;req(out.parent==c.path(root,q.plan).parent and not out.exists(),'fresh exact receipt')
 receipt=dict(schema='AG07_ZIP_OTHER_CENTRAL_INDEPENDENT_V1',agent='AG07',source_run=RUN,scope_id=SCOPE,status='CENTRAL_METADATA_EXACT_ALL_MEMBER_ROLES_UNRESOLVED',bindings=b,producer_receipt_sha256=b['producer_receipt_sha256'],verification_lease_sha256=sha(raw['verification_lease']),exclusive_verification_lease=l['lease_id'],groups_sha256=sha(canon(rows)),actual_group_count=64,actual_container_path_count=105,actual_central_metadata_bytes_read=meter[0],actual_blocked_groups=prod['blocked_groups'],exact_all_copy_metadata_and_blocked_disposition_equality=True,all_member_roles_unresolved=True,member_payload_bytes_read=0,local_header_bytes_read=0,actual_member_decode=False,no_alias_dedupe_authorized=True,all_prior_coverage_complete=False,global_historical_clearance=False,source_generation_authorized=False,labels_authorized=False,training_authorized=False,wall_s=time.monotonic()-start)
 bb=canon(receipt);req(len(bb)<=2**20,'receipt cap')
 with out.open('xb')as f:f.write(bb);f.flush();os.fsync(f.fileno())
 req(out.read_bytes()==bb,'readback');terminal();print(sha(bb))
if __name__=='__main__':main()
