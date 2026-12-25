#!/usr/bin/env python3
"""Prospective ZIP1 bounded streaming member-hash proof. No extraction or legal replay."""
import argparse,datetime as dt,hashlib,json,math,os,pathlib,re,resource,stat,time,zipfile
P=pathlib.Path
RUN='AG05-V3-DIFF-QUARANTINE-DEVREF-20261225'
PLAN_SHA='b56c21ef964ed7e80380922e31a5629d7beacdc75cd265131d5d540531d7ce11'
GROUP_SHA='f4abe8fa7c4ef9a32926d61d144be9e4da594094acbacadc0a2d16c218fd2d01'
SCOPE='ZIP1_GEN17_244501000_480_20000';CHUNK=65536
def need(x,msg):
 if not x:raise ValueError(msg)
def canon(x):return json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=True).encode()+b'\n'
def sha(x):return hashlib.sha256(x).hexdigest()
def utc():return dt.datetime.now(dt.timezone.utc)
def read_json(raw):
 def unique(pairs):
  d={}
  for k,v in pairs:need(k not in d,'duplicate JSON field');d[k]=v
  return d
 def reject(k):raise ValueError('nonfinite JSON constant')
 return json.loads(raw,object_pairs_hook=unique,parse_constant=reject)
def pth(root,rel):
 need(type(rel)is str and not P(rel).is_absolute()and '..'not in P(rel).parts,'relative path')
 f=root/rel;need(f.resolve()==f and f.is_file()and not f.is_symlink(),'regular immutable path')
 return f
def identity(st):return (st.st_dev,st.st_ino,st.st_mode,st.st_size,st.st_mtime_ns,st.st_ctime_ns)
def safe_member(n):return type(n)is str and not n.startswith(('/','\\'))and '\\' not in n and P(n).as_posix()==n and all(x not in ('','.','..')for x in n.split('/'))and not any(x.lower().endswith(('.zip','.tar','.tgz','.gz','.7z','.xz','.zst'))for x in n.split('/'))
def meta(x):return dict(name=x.filename,size=x.file_size,compressed=x.compress_size,crc=x.CRC,method=x.compress_type,flag_bits=x.flag_bits,external_attr=x.external_attr,create_system=x.create_system,is_dir=x.is_dir())
def central(z,plan):
 mm=[meta(x)for x in z.infolist()]
 need(len(mm)==17 and len({x['name']for x in mm})==17 and len({x['name'].casefold()for x in mm})==17 and sha(canon(mm))==plan['central_metadata_sha256'],'exact central directory before streaming')
 for z in mm:
  typ=stat.S_IFMT(z['external_attr']>>16)
  need(safe_member(z['name'])and not z['is_dir']and z['flag_bits']==0 and z['method']==zipfile.ZIP_DEFLATED and typ in (0,stat.S_IFREG)and 0<=z['size']<=plan['member_size_cap'],'safe known regular member only; no encrypted/nested/unknown path')
 need(sum(z['size']for z in mm)==plan['declared_uncompressed_bytes']and sum(z['size']for z in mm)<=plan['decoded_total_cap'],'declared aggregate member bound')
 return mm
def hash_path(f,n,expires):
 a=f.stat();need(stat.S_ISREG(a.st_mode)and a.st_size==n,'container/metadata size drift')
 fd=os.open(f,os.O_RDONLY|os.O_NOFOLLOW)
 with os.fdopen(fd,'rb')as q:
  need(identity(os.fstat(q.fileno()))==identity(a),'fd identity')
  h=hashlib.sha256();read=0
  while True:
   need(utc()<expires,'lease expiry during byte hash')
   b=q.read(CHUNK)
   if not b:break
   read+=len(b);need(read<=n,'input grew');h.update(b)
  need(identity(os.fstat(q.fileno()))==identity(a),'fd mutated')
 need(read==n and identity(f.stat())==identity(a),'container/metadata changed')
 return h.hexdigest(),identity(a)
def review_doc(plan,runner):
 return dict(schema='AG07_ZIP_MEMBER_SCOPE_STATIC_REVIEW_V1',agent='AG07',source_run=RUN,scope_id=SCOPE,plan_sha256=PLAN_SHA,runner_sha256=runner,container_groups_sha256=GROUP_SHA,static_metadata_refs_sha256=sha(canon(plan['static_member_refs'])),static_source_metadata_nonpath_reviewed=True,typed_manifest_schema_reviewed=True,exact_local_verified_refs_reviewed=True,all_member_classes_fail_closed=True,no_filename_only_exclusion=True,no_archive_member_actual_hash_yet=True,global_historical_clearance=False,no_source=True,no_labels=True,no_training=True)
def lease_doc(doc,binding):
 issued=dt.datetime.fromisoformat(doc['issued_utc']);expires=dt.datetime.fromisoformat(doc['expires_utc'])
 need(issued.utcoffset()==expires.utcoffset()==dt.timedelta(0)and issued<=utc()<expires and 0<(expires-issued).total_seconds()<=300,'current exclusive 5-minute lease')
 expected=dict(schema='AG05_ZIP_MEMBER_HASH_ROOT_LEASE_V1',coordinator='Ram Dotman',source_run=RUN,scope_id=SCOPE,lease_id=doc.get('lease_id'),issued_utc=issued.isoformat(),expires_utc=expires.isoformat(),bindings=binding,exclusive_member_hash_only=True,no_other_heavy_jobs=True,maximum_cpu_threads=1,maximum_receipt_bytes=65536,decoded_total_cap=8*2**20,actual_legal_replay_authorized=False,source_generation_authorized=False,labels_authorized=False,training_authorized=False,global_historical_clearance=False,pc_off=True,budget_eur=0)
 need(canon(doc)==canon(expected)and str(doc.get('lease_id','')).startswith('DOT-'),'exact actual root lease required')
 return expires
def main():
 a=argparse.ArgumentParser();a.add_argument('--root',required=True);a.add_argument('--plan',required=True);a.add_argument('--independent-review',required=True);a.add_argument('--lease',required=True);a.add_argument('--out',required=True);args=a.parse_args();root=P(args.root).resolve()
 planf=pth(root,args.plan);raw=planf.read_bytes();need(sha(raw)==PLAN_SHA,'exact fixed ZIP1 plan');plan=read_json(raw)
 need(plan['schema']=='AG05_ZIP_MEMBER_PROOF_PLAN_V1'and plan['source_run']==RUN and plan['scope_id']==SCOPE and plan['container_groups_sha256']==GROUP_SHA and plan['actual_member_hashes_computed']is False and plan['archive_members_decompressed']is False,'plan scope')
 runner=sha(P(__file__).read_bytes());review_raw=pth(root,args.independent_review).read_bytes();review=read_json(review_raw);need(canon(review)==canon(review_doc(plan,runner)),'exact independent AG07 static review required')
 lr=pth(root,args.lease).read_bytes();l=read_json(lr);binding=dict(plan_sha256=PLAN_SHA,runner_sha256=runner,static_review_sha256=sha(review_raw),container_groups_sha256=GROUP_SHA)
 expiry=lease_doc(l,binding)
 resource.setrlimit(resource.RLIMIT_AS,(256*2**20,256*2**20))
 resource.setrlimit(resource.RLIMIT_CPU,(300,301))
 out=root/args.out;need(out.parent.resolve()==out.parent and out.parent==planf.parent and not out.exists(),'fresh exact local receipt output')
 sv=os.statvfs(out.parent);need(sv.f_bavail*sv.f_frsize>=3017867264+65536,'storage floor')
 grp=plan['container_group'];need(len(grp['paths'])==3 and grp['representative']==grp['paths'][0],'fixed exact representative')
 checks=[]
 for k in grp['paths']:
  f=pth(root,k);h,st=hash_path(f,grp['bytes'],expiry);need(h==grp['sha256'],'archive container digest mismatch')
  checks.append((k,st))
 refs=[plan['report_ref']]+plan['static_source_refs']+list(plan['static_member_refs'].values())
 for ref in refs:
  f=pth(root,ref['path']);h,_=hash_path(f,ref['bytes'],expiry);need(h==ref['sha256'],'static metadata/source evidence changed')
 report=read_json(pth(root,plan['report_ref']['path']).read_bytes());need(report['producer_sha256']==plan['static_member_refs']['produce.py']['sha256']and report['engine_source_sha256']==plan['static_member_refs']['driver.cpp']['sha256'],'exact report static producer/driver source provenance')
 # Actual local role-bearing aliases are bound to prior independently verified refs, and never inferred from names.
 old_file=planf.parent/'OUTER-B1-B5-INTEGRATED-LEDGER.json';old=read_json(old_file.read_bytes());need(sha(old_file.read_bytes())=='369da42574df712f3f0106a1a01dfb87f7460c8840e6d6fccf6374a4c8c44b09'and old['all_scoped_b1_b5_byte_digests_independently_verified']is True,'exact previous independent byte ledger')
 oldrefs={z['path']:z for z in old['files']};alias_checks=[]
 for m in plan['members']:
  if m['proposed_role']=='EXACT_LOCAL_BYTE_ALIAS_PENDING_MEMBER_HASH':
   v=m['verified_local_ref'];o=oldrefs[v['path']]
   need(o['independent_exact_file_digest_equality']is True and o['sha256']==v['sha256']==m['expected_sha256'] and o['bytes']==v['bytes']==m['size'],'exact independently verified local alias reference')
   h,st=hash_path(pth(root,v['path']),v['bytes'],expiry);need(h==v['sha256'],'current independently verified local alias bytes changed');alias_checks.append((v['path'],st))
 start=utc();wall=time.monotonic();result=[];unresolved=[];manifest_bytes=None;total=0
 representative=pth(root,grp['representative']);fd=os.open(representative,os.O_RDONLY|os.O_NOFOLLOW)
 with os.fdopen(fd,'rb')as archive:
  need(identity(os.fstat(archive.fileno()))==checks[0][1],'representative fd identity')
  with zipfile.ZipFile(archive)as z:
   central(z,plan)
   for entry,expected in zip(z.infolist(),plan['members']):
    need(entry.filename==expected['name'],'exact member order');h=hashlib.sha256();n=0;buf=None
    if expected['proposed_role']=='TYPED_MEMBER_MANIFEST_PENDING_PARSE':buf=bytearray()
    with z.open(entry,'r')as member:
     while True:
      need(utc()<expiry,'lease expired during member streaming')
      b=member.read(CHUNK)
      if not b:break
      n+=len(b);total+=len(b);need(n<=expected['size']and n<=plan['member_size_cap']and total<=plan['decoded_total_cap'],'decoded member/total cap exceeded')
      h.update(b)
      if buf is not None:need(len(buf)+len(b)<=65536,'typed manifest buffer cap');buf.extend(b)
    need(n==expected['size'],'member length mismatch');digest=h.hexdigest()
    role=expected['proposed_role'];final=None
    if role=='EXACT_LOCAL_BYTE_ALIAS_PENDING_MEMBER_HASH'and digest==expected['expected_sha256']:final='PRODUCER_MEMBER_MATCHES_INDEPENDENT_LOCAL_REF'
    elif role=='EMPTY_TELEMETRY_SUPPORT'and n==0 and digest==sha(b''):final='EMPTY_TELEMETRY_SUPPORT'
    elif role=='STATIC_NONPATH_METADATA_PENDING_INDEPENDENT_ROLE_REVIEW'and digest==expected['expected_sha256']:final='INDEPENDENTLY_STATIC_REVIEWED_NONPATH_METADATA_BYTE_ALIAS'
    elif role=='TYPED_MEMBER_MANIFEST_PENDING_PARSE':manifest_bytes=bytes(buf);final='TYPED_MEMBER_MANIFEST_PENDING_PARSE'
    else:unresolved.append(dict(name=entry.filename,reason='member expected SHA/role mismatch'))
    result.append(dict(name=entry.filename,sha256=digest,bytes=n,role=final or'UNRESOLVED',expected_ref=expected.get('verified_local_ref'),static_metadata_ref=expected.get('static_metadata_ref')))
  need(identity(os.fstat(archive.fileno()))==checks[0][1],'representative fd drift')
 # Typed member manifest exact map to every actual member except itself: no filename-only support.
 try:
  manifest=read_json(manifest_bytes);actual={x['name']:x['sha256']for x in result if x['name']!='MANIFEST-SHA256.json'}
  need(type(manifest)is dict and manifest==actual and all(re.fullmatch('[0-9a-f]{64}',v)for v in manifest.values()),'manifest exact full member digest ledger mismatch')
  for x in result:
   if x['name']=='MANIFEST-SHA256.json':x['role']='TYPED_MEMBER_MANIFEST_SUPPORT'
 except (ValueError,TypeError):
  unresolved.append(dict(name='MANIFEST-SHA256.json',reason='manifest schema or member digest mismatch'))
  for x in result:
   if x['name']=='MANIFEST-SHA256.json':x['role']='UNRESOLVED'
 need(total==plan['declared_uncompressed_bytes']and len(result)==17,'exact complete member iteration')
 for k,st in checks+alias_checks:need(identity(pth(root,k).stat())==st,'container/local alias terminal file identity drift')
 receipt=dict(schema='AG05_ZIP_MEMBER_PROOF_RECEIPT_V1',source_run=RUN,scope_id=SCOPE,status='SCOPED_MEMBER_PROOF_REVIEW_PENDING'if not unresolved else'ZIP_MEMBER_PROOF_BLOCK',bindings=binding,root_lease_sha256=sha(lr),container_sha256=grp['sha256'],container_bytes=grp['bytes'],all_container_path_refs_retained=grp['paths'],actual_member_count=len(result),actual_decoded_bytes=total,actual_local_alias_files_rehashed=len(alias_checks),actual_local_alias_bytes_rehashed=sum(m['verified_local_ref']['bytes']for m in plan['members']if m.get('verified_local_ref')is not None),member_rows=result,member_rows_sha256=sha(canon(result)),unresolved=unresolved,all_members_classified_or_explicitly_unresolved=True,all_members_exact_classified=not unresolved,actual_raw_legal_history_replayed=False,no_global_dedupe_authorized=True,no_extraction_to_disk=True,all_prior_coverage_complete=False,global_historical_clearance=False,source_generation_authorized=False,labels_authorized=False,training_authorized=False,started_utc=start.isoformat(),ended_utc=utc().isoformat(),wall_s=time.monotonic()-wall)
 payload=canon(receipt);need(utc()<expiry and len(payload)<=65536,'terminal lease/receipt cap')
 with out.open('xb')as f:f.write(payload);f.flush();os.fsync(f.fileno())
 need(out.read_bytes()==payload and utc()<expiry,'receipt readback or lease expiry')
 print(json.dumps(dict(receipt_sha256=sha(payload),status=receipt['status'],members=len(result),decoded_bytes=total,unresolved=len(unresolved))))
 if unresolved:raise SystemExit(2)
if __name__=='__main__':main()

