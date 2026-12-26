#!/usr/bin/env python3
"""All 105 remaining ZIP copies, EOCD/central only, explicit unresolved groups. No payload."""
import argparse,datetime as dt,hashlib,json,os,pathlib,re,resource,stat,struct,time
P=pathlib.Path
RUN='AG05-V3-DIFF-QUARANTINE-DEVREF-20261225';SCOPE='ZIP_OTHER_64_CENTRAL_ONLY'
PLAN='b1dacf66b1965f32c4c974b7d14164947cf7b814630ca1cc67ffaa18d802824b'
GROUP='f4abe8fa7c4ef9a32926d61d144be9e4da594094acbacadc0a2d16c218fd2d01'
ROLE='53c476692c6a94f1a7f7d1e94f63cf5c150ab5933f43f7b02c2beae22982a5b6'
B3='0e7c86bd67b609bb3af266a79c2cfeffd2362870ad0da418e7de1138e87390e1'
EOCD=struct.Struct('<4s4H2IH');CD=struct.Struct('<4s6H3I5H2I')
CAP=2**20;TOTAL_READ=16*2**20;MAX_OUT=2**20
def need(x,msg):
 if not x:raise ValueError(msg)
def canon(x):return json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=True).encode()+b'\n'
def sha(x):return hashlib.sha256(x).hexdigest()
def utc():return dt.datetime.now(dt.timezone.utc)
def read_json(raw):
 def unique(pairs):
  d={}
  for k,v in pairs:need(k not in d,'duplicate key');d[k]=v
  return d
 def reject(k):raise ValueError('nonfinite JSON')
 return json.loads(raw,object_pairs_hook=unique,parse_constant=reject)
def pth(root,rel):
 need(type(rel)is str and not P(rel).is_absolute()and '..'not in P(rel).parts,'relative path')
 f=root/rel;need(f.resolve()==f and f.is_file()and not f.is_symlink(),'immutable regular path');return f
def stamp(st):return(st.st_dev,st.st_ino,st.st_mode,st.st_size,st.st_mtime_ns,st.st_ctime_ns)
def expected(v):return tuple(v[k]for k in ('dev','inode','mode','bytes','mtime_ns','ctime_ns'))
def read_meta(f,ident,guard,meter):
 guard();need(stamp(f.stat())==ident and stat.S_ISREG(ident[2])and ident[3]>=22,'archive identity/size drift')
 fd=os.open(f,os.O_RDONLY|os.O_NOFOLLOW)
 try:
  need(stamp(os.fstat(fd))==ident,'fd identity drift')
  def pread(n,off):
   guard();need(n>=0 and off>=0 and meter[0]+n<=TOTAL_READ,'total central byte cap')
   b=os.pread(fd,n,off);meter[0]+=len(b);need(len(b)==n,'central metadata truncated');return b
  e=pread(22,ident[3]-22);sig,disk,cd_disk,on_disk,count,cs,off,comment=EOCD.unpack(e)
  need(sig==b'PK\x05\x06'and disk==cd_disk==comment==0 and on_disk==count and count<=512 and cs<=CAP and off+cs==ident[3]-22,'unsupported EOCD/comment/ZIP64 or central limits')
  raw=pread(cs,off);need(stamp(os.fstat(fd))==ident,'fd identity drift after central')
 finally:os.close(fd)
 need(stamp(f.stat())==ident,'archive identity drift after central')
 pos=0;rows=[];names=set();offsets=set()
 while pos<len(raw):
  guard();need(pos+CD.size<=len(raw),'truncated central record')
  v=CD.unpack_from(raw,pos);sig,made,needed,flags,method,mt,md,crc,compressed,decoded,nl,el,cl,disk_start,ia,ea,offset=v
  end=pos+CD.size+nl+el+cl
  need(sig==b'PK\x01\x02'and end<=len(raw)and 0<nl<=1024,'malformed central record/name bound')
  nb=raw[pos+CD.size:pos+CD.size+nl];extra=raw[pos+CD.size+nl:pos+CD.size+nl+el];commentb=raw[end-cl:end]
  problems=[]
  try:name=nb.decode('utf-8'if flags&2048 else 'ascii','strict')
  except UnicodeError:name=None;problems.append('UNSUPPORTED_NAME_ENCODING')
  if name is not None:
   if not name or name.startswith(('/','\\'))or '\\'in name or any(ord(c)<32 or ord(c)==127 for c in name)or any(x in ('','.','..')for x in name.rstrip('/').split('/')):problems.append('UNSAFE_NAME')
   if name.casefold()in names:problems.append('DUPLICATE_CASEFOLD_NAME')
   names.add(name.casefold())
   if any(x.lower().endswith(('.zip','.tar','.tgz','.gz','.7z','.xz','.zst'))for x in name.split('/')):problems.append('NESTED_CONTAINER_UNRESOLVED')
   if name.endswith('/'):problems.append('DIRECTORY_ENTRY_UNRESOLVED')
  if flags not in (0,2048) or method not in (0,8)or disk_start or stat.S_IFMT(ea>>16)not in (0,stat.S_IFREG):problems.append('UNSUPPORTED_ENTRY_FEATURE')
  if offset in offsets or offset+30+nl+compressed>off or compressed>=2**32-1 or decoded>=2**32-1:problems.append('UNSUPPORTED_LOCAL_OFFSET_OR_ZIP64')
  offsets.add(offset)
  # Exact central tuple, compact per-entry digest of full fixed+variable record.
  rows.append(dict(name=name,name_bytes_hex=nb.hex()if name is None else None,central_record_sha256=sha(raw[pos:end]),decoded=decoded,compressed=compressed,crc=crc,method=method,flags=flags,external_attr=ea,local_header_offset=offset,extra_bytes=el,comment_bytes=cl,extra_sha256=sha(extra),comment_sha256=sha(commentb),issues=problems,role='UNRESOLVED_MEMBER_PAYLOAD_AND_SEMANTIC_PROOF_REQUIRED'))
  pos=end
 need(pos==len(raw)and len(rows)==count,'central count mismatch')
 return dict(eocd_sha256=sha(e),central_sha256=sha(raw),central_bytes=len(raw)+22,row_count=count,declared_decoded_bytes=sum(x['decoded']for x in rows),rows_sha256=sha(canon(rows)),rows=rows)
def review_doc(runner):
 return dict(schema='AG07_ZIP_OTHER_CENTRAL_STATIC_REVIEW_V1',agent='AG07',source_run=RUN,scope_id=SCOPE,runner_sha256=runner,plan_sha256=PLAN,container_groups_sha256=GROUP,prior_role_component_sha256=ROLE,b3_plan_sha256=B3,exact_64_groups_105_paths_reviewed=True,central_only_parser_reviewed=True,all_unknown_groups_retained=True,no_payload_or_local_header_read=True,no_archive_decode=True,no_source=True,no_labels=True,no_training=True,global_historical_clearance=False)
def lease_template(binding,cpu,lo,hi,lease_id):
 return dict(schema='AG05_ZIP_OTHER_CENTRAL_ROOT_LEASE_V1',coordinator='Ram Dotman',source_run=RUN,scope_id=SCOPE,lease_id=lease_id,issued_utc=lo.isoformat(),expires_utc=hi.isoformat(),bindings=binding,cpu=cpu,max_cpu_threads=1,max_receipt_bytes=MAX_OUT,max_rss_bytes=256*2**20,max_central_bytes=TOTAL_READ,exclusive_central_metadata_only=True,no_other_heavy_jobs=True,member_payload_read_authorized=False,archive_decode_authorized=False,source_generation_authorized=False,labels_authorized=False,training_authorized=False,global_historical_clearance=False,pc_off=True,budget_eur=0)
def main():
 a=argparse.ArgumentParser()
 for k in ('root','review','lease','out'):a.add_argument('--'+k,required=True)
 x=a.parse_args();root=P(x.root).resolve();folder=P(__file__).resolve().parent
 def load(n,h):
  f=pth(root,str((folder/n).relative_to(root)));b=f.read_bytes();need(sha(b)==h,'exact pin '+n);return read_json(b),f,b
 plan,pf,pb=load('REMAINING-110-CONTAINER-SCOPE-PLAN.json',PLAN);group,gf,gb=load('ARCHIVE-CONTAINER-BYTE-ALIAS-GROUPS.json',GROUP);role,rf,rb=load('REPORT-BACKED-ZIP-ROLE-COMPONENT.json',ROLE);b3,bf,bb=load('HASH-B3-PLAN.json',B3)
 runner=sha(P(__file__).read_bytes());rv=pth(root,x.review);rvb=rv.read_bytes();need(read_json(rvb)==review_doc(runner)and canon(read_json(rvb))==canon(review_doc(runner)),'exact independent AG07 review')
 lf=pth(root,x.lease);lb=lf.read_bytes();l=read_json(lb);lo=dt.datetime.fromisoformat(l['issued_utc']);hi=dt.datetime.fromisoformat(l['expires_utc'])
 bind=dict(runner_sha256=runner,plan_sha256=PLAN,container_groups_sha256=GROUP,prior_role_component_sha256=ROLE,b3_plan_sha256=B3,static_review_sha256=sha(rvb))
 need(lo.utcoffset()==hi.utcoffset()==dt.timedelta(0)and lo<=utc()<hi and 0<(hi-lo).total_seconds()<=300 and type(l['cpu'])is int and l['cpu']in os.sched_getaffinity(0)and re.fullmatch('DOT-[A-Za-z0-9-]+',l['lease_id']) and canon(l)==canon(lease_template(bind,l['cpu'],lo,hi,l['lease_id'])),'exact current root lease')
 os.sched_setaffinity(0,{l['cpu']});resource.setrlimit(resource.RLIMIT_AS,(256*2**20,256*2**20));resource.setrlimit(resource.RLIMIT_CPU,(300,301));deadline=time.monotonic()+(hi-utc()).total_seconds()
 def guard():
  need(utc()<hi and time.monotonic()<deadline,'absolute deadline')
  sv=os.statvfs(root);need(sv.f_bavail*sv.f_frsize>=3017867264+64*2**20+2**20,'storage floor')
 out=root/x.out;need(out.parent==folder and out.parent.resolve()==out.parent and not out.exists()and not out.is_symlink(),'fresh output path')
 orig={g['sha256']:g for g in group['groups']};proved={g['container_sha256']for g in role['proved_groups']};rest={g['container_sha256']:g for g in plan['groups']}
 need(len(orig)==542 and len(proved)==432 and len(rest)==110 and not(proved&rest.keys()) and set(orig)==proved|rest.keys(),'exact complement')
 todo=[g for g in plan['groups']if g['format']=='ZIP'];paths=[p for g in todo for p in g['paths']];need(len(todo)==64 and len(paths)==len(set(paths))==105,'all 64 groups and 105 copies')
 stats={r['path']:r for r in b3['files']};ident={}
 for g in todo:
  o=orig[g['container_sha256']];need(o['paths']==g['paths'] and o['bytes']==g['bytes']and o['format']=='ZIP','group identity')
  for p in g['paths']:
   ident[p]=expected(stats[p]);need(ident[p][3]==g['bytes'] and stamp(pth(root,p).stat())==ident[p],'all copy immutable stat')
 meter=[0];rows=[];start=time.monotonic()
 for g in todo:
  copies=[];rep=None;bad=False
  for p in g['paths']:
   guard()
   try:
    z=read_meta(pth(root,p),ident[p],guard,meter)
    if rep is None:rep=z
    same=z==rep;bad|=not same
    copies.append(dict(path=p,status='CENTRAL_DIRECTORY_PARSED'if same else 'CENTRAL_COPY_MISMATCH',central_sha256=z['central_sha256'],eocd_sha256=z['eocd_sha256'],rows_sha256=z['rows_sha256'],row_count=z['row_count'],central_bytes=z['central_bytes']))
   except (ValueError,OSError)as e:
    guard();bad=True;copies.append(dict(path=p,status='CENTRAL_COPY_BLOCK',reason=str(e)[:160]))
  rows.append(dict(container_sha256=g['container_sha256'],paths=g['paths'],copies=copies,representative_central=rep,status='CENTRAL_GROUP_BLOCK'if bad or rep is None or any(x['issues']for x in rep['rows'])else'CENTRAL_TUPLES_EXACT_MEMBER_PROOF_PENDING'))
 need(sum(len(g['copies'])for g in rows)==105,'all copy dispositions retained')
 for p in paths:guard();need(stamp(pth(root,p).stat())==ident[p],'late copy stat drift')
 rec=dict(schema='AG05_ZIP_OTHER_CENTRAL_RECEIPT_V1',source_run=RUN,scope_id=SCOPE,status='CENTRAL_DISCOVERY_COMPLETE_ALL_MEMBER_ROLES_UNRESOLVED',bindings=bind,root_lease_sha256=sha(lb),group_count=64,container_path_count=105,groups=rows,groups_sha256=sha(canon(rows)),blocked_groups=sum(g['status']=='CENTRAL_GROUP_BLOCK'for g in rows),actual_central_metadata_bytes_read=meter[0],member_payload_bytes_read=0,local_header_bytes_read=0,actual_member_decode=False,all_prior_coverage_complete=False,global_historical_clearance=False,no_source=True,no_labels=True,no_training=True,wall_seconds=time.monotonic()-start)
 payload=canon(rec);need(len(payload)<=MAX_OUT,'compact receipt cap; no partial receipt')
 with out.open('xb')as f:f.write(payload);f.flush();os.fsync(f.fileno())
 need(out.read_bytes()==payload,'receipt readback')
 for p in paths:guard();need(stamp(pth(root,p).stat())==ident[p],'terminal stat drift')
 for f,b in ((pf,pb),(gf,gb),(rf,rb),(bf,bb),(rv,rvb),(lf,lb)):need(f.read_bytes()==b,'late control pin drift')
 guard();print(sha(payload),rec['blocked_groups'],meter[0],len(payload))
if __name__=='__main__':main()
