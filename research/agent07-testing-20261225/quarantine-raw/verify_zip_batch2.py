#!/usr/bin/env python3
"""Independent bounded eight-group ZIP member byte proof; no extraction/legal replay."""
import argparse, datetime as dt, hashlib, json, os, pathlib, resource, stat, time, zipfile
import verify_zip1 as v
P=pathlib.Path
RUN=v.RUN;SCOPE='ZIP_BATCH2_FIRST8_REPORT_BACKED_TYPED_GROUPS'
HELPER='b033ec4fb56478566ef0cb4a1569c1e7081fb3a17e01f976ce402497ea5a3b8f'
PINS={'plan':'842201c73c1487199420f9c10e355b774839e44274ffdc630b7b556d96902455','runner':'da93f461c8d4f795073e8b40c369246d65184aa6589398a4ef452aa9296e5b94','review':'40370129aa3592ca5a98436af43e21886c762fc130d8396e98cd1b53ed942253','groups':v.PINS['groups'],'prior':v.PINS['prior'],'zip1_producer':'00f3b8a71d78ff475767b2395cbc8eaf5512055f0a801b73362dce4eb868160b','zip1_independent':'ed6190baaf4c982c8d2dce5799fd648fb972bbc8d68062e66a115e3d52143ca8','zip1_runner':v.PINS['runner']}
req=v.req;digest=v.digest;canon=v.canon
def lease_doc(l,b):
 issued=dt.datetime.fromisoformat(l['issued_utc']);expires=dt.datetime.fromisoformat(l['expires_utc'])
 req(issued.utcoffset()==expires.utcoffset()==dt.timedelta(0) and issued<=v.now()<expires and 0<(expires-issued).total_seconds()<=300,'current lease')
 expected=dict(schema='AG07_ZIP_BATCH2_TERMINAL_VERIFICATION_LEASE_V1',coordinator='Ram Dotman',source_run=RUN,scope_id=SCOPE,lease_id=l['lease_id'],issued_utc=l['issued_utc'],expires_utc=l['expires_utc'],bindings=b,producer_exit=0,no_active_member_hash_process=True,no_other_heavy_jobs=True,maximum_cpu_threads=1,maximum_receipt_bytes=262144,decoded_batch_cap=134217728,member_hash_only=True,actual_legal_replay_authorized=False,source_generation_authorized=False,labels_authorized=False,training_authorized=False,global_historical_clearance=False,pc_off=True,budget_eur=0)
 req(canon(l)==canon(expected) and type(l['lease_id'])is str and l['lease_id'].startswith('DOT-'),'exact root lease');return expires
def stream(z,g,expiry,budget):
 mm=[]
 for x in z.infolist():
  n=x.filename;req(n==x.orig_filename and n and '\\' not in n and not n.startswith('/') and all(a not in ('','.','..') for a in n.split('/')) and not any(a.lower().endswith(('.zip','.tar','.tgz','.gz','.7z','.xz','.zst')) for a in n.split('/')),'unsafe member name')
  req(not x.is_dir() and x.flag_bits==0 and x.compress_type==zipfile.ZIP_DEFLATED and stat.S_IFMT(x.external_attr>>16) in (0,stat.S_IFREG) and 0<=x.file_size<=16*2**20,'unsafe member info')
  mm.append(dict(name=n,size=x.file_size,compressed=x.compress_size,crc=x.CRC,method=x.compress_type,flag_bits=x.flag_bits,external_attr=x.external_attr,create_system=x.create_system,is_dir=x.is_dir()))
 req(len(mm)==len(g['members'])==g['member_count']==len({x['name'].casefold() for x in mm}) and digest(canon(mm))==g['central_metadata_sha256'],'central metadata mismatch')
 req(mm==[{k:y[k] for k in x} for x,y in zip(mm,g['members'])] and sum(x['size'] for x in mm)==g['declared_uncompressed_bytes']<=32*2**20,'central ordered exact group')
 rows=[];total=0;manifest=None
 for x,p in zip(z.infolist(),g['members']):
  n=0;h=hashlib.sha256();buf=bytearray() if x.filename=='MANIFEST-SHA256.json' else None
  with z.open(x) as f:
   for b in iter(lambda:f.read(32768),b''):
    v.check_live(expiry);n+=len(b);total+=len(b);budget[0]+=len(b)
    req(n<=p['size'] and n<=16*2**20 and total<=32*2**20 and budget[0]<=128*2**20,'decoded cap');h.update(b)
    if buf is not None:req(len(buf)+len(b)<=65536,'manifest cap');buf.extend(b)
  d=h.hexdigest();req(n==p['size'],'member size');role=p['proposed_role']
  if role=='EXACT_LOCAL_BYTE_ALIAS_PENDING_MEMBER_HASH':req(d==p['expected_sha256'],'local alias mismatch');final='PRODUCER_MEMBER_MATCHES_INDEPENDENT_LOCAL_REF'
  elif role=='EMPTY_TELEMETRY_SUPPORT':req(n==0 and d==digest(b''),'stderr nonempty');final='EMPTY_TELEMETRY_SUPPORT'
  elif role=='STATIC_NONPATH_METADATA_PENDING_INDEPENDENT_ROLE_REVIEW':req(d==p['expected_sha256'],'source/doc mismatch');final='INDEPENDENTLY_STATIC_REVIEWED_NONPATH_METADATA_BYTE_ALIAS'
  elif role=='TYPED_MEMBER_MANIFEST_PENDING_PARSE':req(buf is not None and manifest is None,'manifest identity');manifest=v.decode(buf);final='TYPED_MEMBER_MANIFEST_SUPPORT'
  else:raise ValueError('unknown role')
  rows.append(dict(name=x.filename,sha256=d,bytes=n,role=final,expected_ref=p.get('verified_local_ref'),static_metadata_ref=p.get('static_metadata_ref')))
 req(type(manifest)is dict and manifest=={x['name']:x['sha256'] for x in rows if x['name']!='MANIFEST-SHA256.json'} and total==g['declared_uncompressed_bytes'],'manifest or group aggregate mismatch')
 return rows,total
def main():
 a=argparse.ArgumentParser()
 for k in ['root','plan','runner','review','groups','prior','zip1-producer','zip1-independent','zip1-runner','producer-lease','producer-receipt','verification-lease','out']:a.add_argument('--'+k,required=True)
 q=a.parse_args();root=P(q.root).resolve()
 raw={k:v.path(root,getattr(q,k)).read_bytes() for k in [*PINS,'producer_lease','producer_receipt','verification_lease']}
 for k,h in PINS.items():req(digest(raw[k])==h,'exact pin '+k)
 req(digest(P(v.__file__).read_bytes())==HELPER,'independent helper exact')
 pins={k+'_sha256':digest(raw[k]) for k in [*PINS,'producer_lease','producer_receipt']};pins['verifier_sha256']=digest(P(__file__).read_bytes());pins['independent_helper_sha256']=HELPER
 expiry=lease_doc(v.decode(raw['verification_lease']),pins);start=time.monotonic();req(len(os.sched_getaffinity(0))==1,'one CPU')
 resource.setrlimit(resource.RLIMIT_AS,(256*2**20,256*2**20));resource.setrlimit(resource.RLIMIT_CPU,(300,301))
 p=v.decode(raw['plan']);allg=v.decode(raw['groups']);old=v.decode(raw['prior']);prod=v.decode(raw['producer_receipt']);pl=v.decode(raw['producer_lease']);z1p=v.decode(raw['zip1_producer']);z1i=v.decode(raw['zip1_independent'])
 req(z1i['exact_member_row_equality'] is True and z1i['member_rows_sha256']==z1p['member_rows_sha256'] and z1i['actual_legal_replay'] is False and z1i['no_alias_dedupe_authorized'] is True,'ZIP1 actual prior')
 req(prod['schema']=='AG05_ZIP_BATCH2_MEMBER_PROOF_RECEIPT_V1' and prod['source_run']==RUN and prod['scope_id']==SCOPE and prod['status']=='SCOPED_BATCH_MEMBER_PROOF_REVIEW_PENDING','producer terminal')
 pb=dict(plan_sha256=PINS['plan'],runner_sha256=PINS['runner'],static_review_sha256=PINS['review'],container_groups_sha256=PINS['groups'],zip1_helper_sha256=PINS['zip1_runner'],zip1_independent_receipt_sha256=PINS['zip1_independent'])
 req(prod['bindings']==pb and prod['root_lease_sha256']==pins['producer_lease_sha256'] and pl['bindings']==pb,'producer receipt binding')
 for k in ['actual_raw_legal_history_replayed','all_prior_coverage_complete','global_historical_clearance','source_generation_authorized','labels_authorized','training_authorized']:req(prod[k] is False,'producer scope '+k)
 for k in ['all_members_exact_classified','all_members_classified_or_explicitly_unresolved','no_global_dedupe_authorized','no_extraction_to_disk']:req(prod[k] is True,'producer scope '+k)
 req((prod['group_count'],prod['container_path_count'],prod['actual_member_count'],prod['actual_decoded_bytes'],prod['unresolved_count'],prod['local_alias_count'])==(8,17,196,93672182,0,102),'producer totals')
 ledger={};seen_refs={};oldrefs={x['path']:x for x in old['files']};req(len(oldrefs)==len(old['files']),'duplicate old refs');allpaths=set();budget=[0];results=[]
 def check(ref):
  if ref['path'] not in ledger:
   v.read_hash(root,ref,expiry,ledger);seen_refs[ref['path']]=(ref['sha256'],ref['bytes'])
  else:req(seen_refs[ref['path']]==(ref['sha256'],ref['bytes']) and v.ident(v.path(root,ref['path']).stat())==ledger[ref['path']],'repeated ref SHA/size/stat drift')
 for ref in p['static_source_refs']:check(ref)
 for g in p['groups']:
  grp=g['container_group'];req(grp in allg['groups'] and not(set(grp['paths'])&(allpaths|set(z1i['all_container_path_refs_retained']))),'exact distinct group');allpaths.update(grp['paths'])
  for n in grp['paths']:check(dict(path=n,sha256=grp['sha256'],bytes=grp['bytes']))
  check(g['report_ref']);report=v.decode(v.path(root,g['report_ref']['path']).read_bytes())
  for n,ref in g['static_member_refs'].items():
   check(ref)
   if ref['metadata_role']=='SOURCE_PRODUCER_CODE':req(ref['sha256']==report['producer_sha256'],'producer source')
   if ref['metadata_role']=='SOURCE_GAME_DRIVER_CODE':req(ref['sha256']==report['engine_source_sha256'],'driver source')
  for m in g['members']:
   ref=m.get('verified_local_ref')
   if ref is not None:
    o=oldrefs[ref['path']];req(o['independent_exact_file_digest_equality'] is True and (o['sha256'],o['bytes'])==(ref['sha256'],ref['bytes']),'prior exact alias');check(ref)
  f=v.path(root,grp['representative']);fd,s=v.open_checked(f,grp['bytes'])
  with fd:
   req(s==ledger[grp['representative']],'representative drift')
   with zipfile.ZipFile(fd) as z:rows,n=stream(z,g,expiry,budget)
   req(v.ident(os.fstat(fd.fileno()))==s,'archive fd drift')
  results.append(dict(scope_id=g['scope_id'],container_sha256=grp['sha256'],all_container_path_refs_retained=grp['paths'],actual_member_count=len(rows),actual_decoded_bytes=n,member_rows=rows,member_rows_sha256=digest(canon(rows)),unresolved=[],all_members_exact_classified=True))
 req(len(results)==8 and len(allpaths)==17 and budget[0]==93672182 and sum(x['actual_member_count'] for x in results)==196 and results==prod['groups'] and digest(canon(results))==prod['groups_sha256'],'exact independent all member rows')
 for n,s in ledger.items():req(v.ident(v.path(root,n).stat())==s,'terminal identity drift')
 v.check_live(expiry);out=root/q.out;req(out.parent==v.path(root,q.plan).parent and out.parent.resolve()==out.parent and not out.exists(),'fresh receipt')
 receipt=dict(schema='AG07_ZIP_BATCH2_TERMINAL_INDEPENDENT_V1',agent='AG07',source_run=RUN,scope_id=SCOPE,status='SCOPED_BATCH_MEMBER_BYTE_EQUALITY_REVIEW_PENDING',bindings=pins,verification_lease_sha256=digest(raw['verification_lease']),exclusive_verification_lease=v.decode(raw['verification_lease'])['lease_id'],groups_sha256=digest(canon(results)),group_count=8,container_path_count=17,actual_member_count=196,actual_decoded_bytes=93672182,exact_member_row_equality=True,all_container_path_refs_retained=sorted(allpaths),actual_legal_replay=False,no_extraction=True,no_alias_dedupe_authorized=True,all_prior_coverage_complete=False,global_historical_clearance=False,source_generation_authorized=False,labels_authorized=False,training_authorized=False,wall_s=time.monotonic()-start)
 b=canon(receipt);req(len(b)<=262144,'receipt cap')
 with out.open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
 req(out.read_bytes()==b,'readback');v.check_live(expiry);print(digest(b))
if __name__=='__main__':main()
