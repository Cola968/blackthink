#!/usr/bin/env python3
"""Prospective ZIP batch2 bounded member digest proof; no extraction/legal replay."""
import argparse,datetime as dt,hashlib,importlib.util,json,os,pathlib,re,resource,stat,time,zipfile
P=pathlib.Path
RUN='AG05-V3-DIFF-QUARANTINE-DEVREF-20261225'
PLAN_SHA='842201c73c1487199420f9c10e355b774839e44274ffdc630b7b556d96902455'
GROUP_SHA='f4abe8fa7c4ef9a32926d61d144be9e4da594094acbacadc0a2d16c218fd2d01'
ZIP1_RUNNER_SHA='a2a8ffcd07014b4d0aa9ec4afb7c7320ba418180e4002a208b5dcb14f98b8ea6'
PRIOR_SHA='369da42574df712f3f0106a1a01dfb87f7460c8840e6d6fccf6374a4c8c44b09'
SCOPE='ZIP_BATCH2_FIRST8_REPORT_BACKED_TYPED_GROUPS';CHUNK=65536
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
def helper():
 p=P(__file__).resolve().with_name('zip1_member_proof.py');need(sha(p.read_bytes())==ZIP1_RUNNER_SHA,'exact independently reviewed ZIP1 helper')
 spec=importlib.util.spec_from_file_location('_zip1_helper',p);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m
def central(z,group,h):
 mm=[h.meta(x)for x in z.infolist()]
 need(len(mm)==group['member_count']==len({x['name']for x in mm})==len({x['name'].casefold()for x in mm})and sha(canon(mm))==group['central_metadata_sha256'],'exact group central directory')
 for x in mm:
  typ=stat.S_IFMT(x['external_attr']>>16)
  need(h.safe_member(x['name'])and not x['is_dir']and x['flag_bits']==0 and x['method']==zipfile.ZIP_DEFLATED and typ in (0,stat.S_IFREG)and 0<=x['size']<=group['member_size_cap'],'safe known regular member only')
 need(sum(x['size']for x in mm)==group['declared_uncompressed_bytes']and sum(x['size']for x in mm)<=group['decoded_group_cap'],'declared group decoded bound')
def stream_members(z,group,h,expiry,budget):
 central(z,group,h);rows=[];unresolved=[];manifest_bytes=None;total=0
 for entry,expected in zip(z.infolist(),group['members']):
  need(entry.filename==expected['name'],'exact member order');digest=hashlib.sha256();n=0;buf=None
  if expected['proposed_role']=='TYPED_MEMBER_MANIFEST_PENDING_PARSE':buf=bytearray()
  with z.open(entry,'r')as member:
   while True:
    need(utc()<expiry,'lease expired during member streaming')
    b=member.read(CHUNK)
    if not b:break
    n+=len(b);total+=len(b);budget[0]+=len(b)
    need(n<=expected['size']and n<=group['member_size_cap']and total<=group['decoded_group_cap']and budget[0]<=budget[1],'decoded member/group/batch cap')
    digest.update(b)
    if buf is not None:need(len(buf)+len(b)<=65536,'typed manifest buffer cap');buf.extend(b)
  need(n==expected['size'],'member length mismatch');d=digest.hexdigest();role=expected['proposed_role'];final=None
  if role=='EXACT_LOCAL_BYTE_ALIAS_PENDING_MEMBER_HASH'and d==expected['expected_sha256']:final='PRODUCER_MEMBER_MATCHES_INDEPENDENT_LOCAL_REF'
  elif role=='EMPTY_TELEMETRY_SUPPORT'and n==0 and d==sha(b''):final='EMPTY_TELEMETRY_SUPPORT'
  elif role=='STATIC_NONPATH_METADATA_PENDING_INDEPENDENT_ROLE_REVIEW'and d==expected['expected_sha256']:final='INDEPENDENTLY_STATIC_REVIEWED_NONPATH_METADATA_BYTE_ALIAS'
  elif role=='TYPED_MEMBER_MANIFEST_PENDING_PARSE':manifest_bytes=bytes(buf);final='TYPED_MEMBER_MANIFEST_PENDING_PARSE'
  else:unresolved.append(dict(name=entry.filename,reason='member expected SHA/role mismatch'))
  rows.append(dict(name=entry.filename,sha256=d,bytes=n,role=final or'UNRESOLVED',expected_ref=expected.get('verified_local_ref'),static_metadata_ref=expected.get('static_metadata_ref')))
 try:
  manifest=read_json(manifest_bytes);actual={x['name']:x['sha256']for x in rows if x['name']!='MANIFEST-SHA256.json'}
  need(type(manifest)is dict and manifest==actual and all(re.fullmatch('[0-9a-f]{64}',v)for v in manifest.values()),'exact typed manifest digest ledger mismatch')
  for x in rows:
   if x['name']=='MANIFEST-SHA256.json':x['role']='TYPED_MEMBER_MANIFEST_SUPPORT'
 except (TypeError,ValueError):
  unresolved.append(dict(name='MANIFEST-SHA256.json',reason='manifest schema or member digest mismatch'))
  for x in rows:
   if x['name']=='MANIFEST-SHA256.json':x['role']='UNRESOLVED'
 need(total==group['declared_uncompressed_bytes']and len(rows)==group['member_count'],'exact complete group member iteration')
 return rows,unresolved,total
def review_doc(plan,runner):
 return dict(schema='AG07_ZIP_BATCH2_STATIC_REVIEW_V1',agent='AG07',source_run=RUN,scope_id=SCOPE,plan_sha256=PLAN_SHA,runner_sha256=runner,zip1_helper_sha256=ZIP1_RUNNER_SHA,container_groups_sha256=GROUP_SHA,zip1_independent_receipt_sha256=plan['zip1_independent_receipt_sha256'],static_metadata_refs_sha256=sha(canon([x['static_member_refs']for x in plan['groups']])),static_source_metadata_nonpath_reviewed=True,typed_manifest_schema_reviewed=True,exact_local_verified_refs_reviewed=True,all_member_classes_fail_closed=True,no_filename_only_exclusion=True,no_batch_member_actual_hash_yet=True,global_historical_clearance=False,no_source=True,no_labels=True,no_training=True)
def lease_doc(doc,binding):
 issued=dt.datetime.fromisoformat(doc['issued_utc']);expires=dt.datetime.fromisoformat(doc['expires_utc'])
 need(issued.utcoffset()==expires.utcoffset()==dt.timedelta(0)and issued<=utc()<expires and 0<(expires-issued).total_seconds()<=300,'current exclusive 5-minute batch lease')
 expected=dict(schema='AG05_ZIP_BATCH2_ROOT_LEASE_V1',coordinator='Ram Dotman',source_run=RUN,scope_id=SCOPE,lease_id=doc.get('lease_id'),issued_utc=issued.isoformat(),expires_utc=expires.isoformat(),bindings=binding,exclusive_member_hash_only=True,no_other_heavy_jobs=True,maximum_cpu_threads=1,maximum_receipt_bytes=262144,decoded_batch_cap=128*2**20,actual_legal_replay_authorized=False,source_generation_authorized=False,labels_authorized=False,training_authorized=False,global_historical_clearance=False,pc_off=True,budget_eur=0)
 need(canon(doc)==canon(expected)and str(doc.get('lease_id','')).startswith('DOT-'),'exact actual root lease required');return expires
def main():
 a=argparse.ArgumentParser();a.add_argument('--root',required=True);a.add_argument('--plan',required=True);a.add_argument('--independent-review',required=True);a.add_argument('--lease',required=True);a.add_argument('--out',required=True);args=a.parse_args();root=P(args.root).resolve()
 planf=pth(root,args.plan);raw=planf.read_bytes();need(sha(raw)==PLAN_SHA,'exact fixed ZIP batch2 plan');plan=read_json(raw)
 need(plan['schema']=='AG05_ZIP_MEMBER_BATCH2_PLAN_V1'and plan['source_run']==RUN and plan['scope_id']==SCOPE and plan['container_groups_sha256']==GROUP_SHA and plan['actual_member_hashes_computed']is False and plan['archive_members_decompressed']is False and len(plan['groups'])==8 and plan['member_count']==196 and plan['declared_uncompressed_bytes']==93672182,'fixed batch scope')
 h=helper();runner=sha(P(__file__).read_bytes());review_raw=pth(root,args.independent_review).read_bytes();review=read_json(review_raw);need(canon(review)==canon(review_doc(plan,runner)),'exact independent AG07 static review required')
 lr=pth(root,args.lease).read_bytes();l=read_json(lr);binding=dict(plan_sha256=PLAN_SHA,runner_sha256=runner,static_review_sha256=sha(review_raw),container_groups_sha256=GROUP_SHA,zip1_helper_sha256=ZIP1_RUNNER_SHA,zip1_independent_receipt_sha256=plan['zip1_independent_receipt_sha256'])
 expiry=lease_doc(l,binding);resource.setrlimit(resource.RLIMIT_AS,(256*2**20,256*2**20));resource.setrlimit(resource.RLIMIT_CPU,(300,301))
 out=root/args.out;need(out.parent.resolve()==out.parent and out.parent==planf.parent and not out.exists(),'fresh exact local receipt output')
 sv=os.statvfs(out.parent);need(sv.f_bavail*sv.f_frsize>=3017867264+262144,'storage floor')
 prior_file=planf.parent/'OUTER-B1-B5-INTEGRATED-LEDGER.json';prior_raw=prior_file.read_bytes();need(sha(prior_raw)==PRIOR_SHA,'exact independent prior byte ledger');prior=read_json(prior_raw);need(prior['all_scoped_b1_b5_byte_digests_independently_verified']is True,'prior independent bytes');old={x['path']:x for x in prior['files']}
 groups_raw=(planf.parent/'ARCHIVE-CONTAINER-BYTE-ALIAS-GROUPS.json').read_bytes();need(sha(groups_raw)==GROUP_SHA,'exact archive digest group proof');allgroups={x['representative']:x for x in read_json(groups_raw)['groups']}
 z1p=(planf.parent/'E113-ZIP1-ACTUAL.json').read_bytes();z1i=(planf.parent/'E113-ZIP1-AG07-ACTUAL.json').read_bytes();need(sha(z1p)==plan['zip1_producer_receipt_sha256']and sha(z1i)==plan['zip1_independent_receipt_sha256'],'exact ZIP1 actual receipt pair')
 p=read_json(z1p);i=read_json(z1i);need(i['exact_member_row_equality']is True and i['member_rows_sha256']==p['member_rows_sha256']and i['actual_legal_replay']is False and i['no_alias_dedupe_authorized']is True,'ZIP1 actual exact scoped byte proof')
 start=utc();wall=time.monotonic();budget=[0,plan['decoded_batch_cap']];results=[];checks={};local_alias_count=local_alias_bytes=0;allpaths=set()
 def check(ref):
  k=ref['path'];f=pth(root,k)
  if k not in checks:
   digest,st=h.hash_path(f,ref['bytes'],expiry);need(digest==ref['sha256'],'current exact byte reference changed '+k);checks[k]=(digest,ref['bytes'],st)
  else:need(checks[k][:2]==(ref['sha256'],ref['bytes']),'conflicting byte reference')
  return f
 for ref in plan['static_source_refs']:check(ref)
 for group in plan['groups']:
  need(utc()<expiry,'lease expired before group')
  grp=group['container_group'];need(allgroups[grp['representative']]==grp and not(set(grp['paths'])&allpaths)and grp['representative'] not in i['all_container_path_refs_retained'],'exact new container group; no prior ZIP1 reuse');allpaths.update(grp['paths'])
  for k in grp['paths']:check(dict(path=k,sha256=grp['sha256'],bytes=grp['bytes']))
  check(group['report_ref']);report=read_json(pth(root,group['report_ref']['path']).read_bytes())
  for n,ref in group['static_member_refs'].items():
   check(ref)
   if ref['metadata_role']=='SOURCE_PRODUCER_CODE':need(ref['sha256']==report['producer_sha256'],'report producer pin')
   if ref['metadata_role']=='SOURCE_GAME_DRIVER_CODE':need(ref['sha256']==report['engine_source_sha256'],'report driver pin')
  for m in group['members']:
   if m['proposed_role']=='EXACT_LOCAL_BYTE_ALIAS_PENDING_MEMBER_HASH':
    v=m['verified_local_ref'];o=old[v['path']];need(o['independent_exact_file_digest_equality']is True and o['sha256']==v['sha256']==m['expected_sha256']and o['bytes']==v['bytes']==m['size'],'exact independently verified local alias reference')
    check(v);local_alias_count+=1;local_alias_bytes+=v['bytes']
  f=pth(root,grp['representative']);fd=os.open(f,os.O_RDONLY|os.O_NOFOLLOW)
  with os.fdopen(fd,'rb')as archive:
   need(h.identity(os.fstat(archive.fileno()))==checks[grp['representative']][2],'representative fd identity')
   with zipfile.ZipFile(archive)as z:rows,unresolved,n=stream_members(z,group,h,expiry,budget)
   need(h.identity(os.fstat(archive.fileno()))==checks[grp['representative']][2],'representative fd changed')
  results.append(dict(scope_id=group['scope_id'],container_sha256=grp['sha256'],all_container_path_refs_retained=grp['paths'],actual_member_count=len(rows),actual_decoded_bytes=n,member_rows=rows,member_rows_sha256=sha(canon(rows)),unresolved=unresolved,all_members_exact_classified=not unresolved))
 need(len(results)==8 and len(allpaths)==plan['container_path_count'] and sum(x['actual_member_count']for x in results)==196 and budget[0]==93672182,'exact all eight group iteration')
 for k,(_,_,st)in checks.items():need(h.identity(pth(root,k).stat())==st,'terminal byte reference identity drift')
 unresolved=sum(len(x['unresolved'])for x in results)
 receipt=dict(schema='AG05_ZIP_BATCH2_MEMBER_PROOF_RECEIPT_V1',source_run=RUN,scope_id=SCOPE,status='SCOPED_BATCH_MEMBER_PROOF_REVIEW_PENDING'if not unresolved else'ZIP_BATCH_MEMBER_PROOF_BLOCK',bindings=binding,root_lease_sha256=sha(lr),group_count=len(results),container_path_count=len(allpaths),actual_member_count=196,actual_decoded_bytes=budget[0],local_alias_count=local_alias_count,local_alias_bytes=local_alias_bytes,groups=results,groups_sha256=sha(canon(results)),unresolved_count=unresolved,all_members_classified_or_explicitly_unresolved=True,all_members_exact_classified=not unresolved,actual_raw_legal_history_replayed=False,no_global_dedupe_authorized=True,no_extraction_to_disk=True,all_prior_coverage_complete=False,global_historical_clearance=False,source_generation_authorized=False,labels_authorized=False,training_authorized=False,started_utc=start.isoformat(),ended_utc=utc().isoformat(),wall_s=time.monotonic()-wall)
 payload=canon(receipt);need(utc()<expiry and len(payload)<=262144,'terminal lease/receipt cap')
 with out.open('xb')as f:f.write(payload);f.flush();os.fsync(f.fileno())
 need(out.read_bytes()==payload and utc()<expiry,'receipt readback or lease expiry')
 print(json.dumps(dict(receipt_sha256=sha(payload),status=receipt['status'],groups=len(results),members=196,decoded_bytes=budget[0],unresolved=unresolved,wall_s=receipt['wall_s'])))
 if unresolved:raise SystemExit(2)
if __name__=='__main__':main()

