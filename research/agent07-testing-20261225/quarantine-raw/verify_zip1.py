#!/usr/bin/env python3
"""Independent ZIP1 member byte proof; no extraction, no chess replay."""
import argparse, datetime as dt, hashlib, json, os, pathlib, stat, time, zipfile
P=pathlib.Path
RUN='AG05-V3-DIFF-QUARANTINE-DEVREF-20261225'
SCOPE='ZIP1_GEN17_244501000_480_20000'
PINS={'plan':'b56c21ef964ed7e80380922e31a5629d7beacdc75cd265131d5d540531d7ce11','runner':'a2a8ffcd07014b4d0aa9ec4afb7c7320ba418180e4002a208b5dcb14f98b8ea6','review':'94e3c18074fce9fb163ef193e6b8b4a05885fd1cd3086309616adae9223a45c8','groups':'f4abe8fa7c4ef9a32926d61d144be9e4da594094acbacadc0a2d16c218fd2d01','prior':'369da42574df712f3f0106a1a01dfb87f7460c8840e6d6fccf6374a4c8c44b09'}
def req(v,msg):
 if not v:raise ValueError(msg)
def now():return dt.datetime.now(dt.timezone.utc)
def canon(x):return json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=True,allow_nan=False).encode()+b'\n'
def digest(b):return hashlib.sha256(b).hexdigest()
def decode(b):
 def hook(items):
  x={}
  for k,v in items:req(k not in x,'duplicate JSON');x[k]=v
  return x
 def reject(v):raise ValueError('nonfinite JSON')
 return json.loads(b,object_pairs_hook=hook,parse_constant=reject)
def path(root,n):
 req(type(n)is str and n and not P(n).is_absolute() and '..' not in P(n).parts,'relative path')
 f=root/n;req(f.resolve()==f and f.is_file() and not f.is_symlink(),'regular immutable path');return f
def ident(s):return (s.st_dev,s.st_ino,s.st_mode,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
def open_checked(f,n):
 s=f.stat();req(stat.S_ISREG(s.st_mode) and s.st_size==n,'input size/type')
 a=os.fdopen(os.open(f,os.O_RDONLY|os.O_NOFOLLOW),'rb')
 if ident(os.fstat(a.fileno()))!=ident(s):a.close();raise ValueError('fd identity')
 return a,ident(s)
def check_live(expires):req(now()<expires,'lease expired')
def read_hash(root,ref,expires,ledger):
 f=path(root,ref['path']);a,s=open_checked(f,ref['bytes'])
 with a:
  check_live(expires);h=hashlib.file_digest(a,'sha256').hexdigest();check_live(expires)
  req(ident(os.fstat(a.fileno()))==s,'fd drift')
 req(ident(f.stat())==s and h==ref['sha256'],'exact input byte digest');ledger[ref['path']]=s
def lease_doc(l,pins):
 issued=dt.datetime.fromisoformat(l['issued_utc']);expires=dt.datetime.fromisoformat(l['expires_utc'])
 req(issued.utcoffset()==expires.utcoffset()==dt.timedelta(0) and issued<=now()<expires and 0<(expires-issued).total_seconds()<=300,'current lease')
 expected=dict(schema='AG07_ZIP_MEMBER_TERMINAL_VERIFICATION_LEASE_V1',coordinator='Ram Dotman',source_run=RUN,scope_id=SCOPE,lease_id=l['lease_id'],issued_utc=l['issued_utc'],expires_utc=l['expires_utc'],bindings=pins,producer_exit=0,no_active_member_hash_process=True,no_other_heavy_jobs=True,maximum_cpu_threads=1,maximum_receipt_bytes=65536,decoded_total_cap=8388608,member_hash_only=True,actual_legal_replay_authorized=False,source_generation_authorized=False,labels_authorized=False,training_authorized=False,global_historical_clearance=False,pc_off=True,budget_eur=0)
 req(canon(l)==canon(expected) and type(l['lease_id'])is str and l['lease_id'].startswith('DOT-'),'exact root lease')
 return expires
def central(z,plan):
 mm=[]
 for x in z.infolist():
  n=x.filename
  req(n==x.orig_filename and n and '\\' not in n and not n.startswith('/') and all(a not in ('','.','..') for a in n.split('/')) and not any(a.lower().endswith(('.zip','.tar','.tgz','.gz','.7z','.xz','.zst')) for a in n.split('/')),'unsafe member name')
  req(not x.is_dir() and x.flag_bits==0 and x.compress_type==zipfile.ZIP_DEFLATED and stat.S_IFMT(x.external_attr>>16) in (0,stat.S_IFREG) and 0<=x.file_size<=4194304,'unsafe member info')
  mm.append(dict(name=n,size=x.file_size,compressed=x.compress_size,crc=x.CRC,method=x.compress_type,flag_bits=x.flag_bits,external_attr=x.external_attr,create_system=x.create_system,is_dir=x.is_dir()))
 req(len(mm)==len(plan['members'])==17 and len({x['name'].casefold() for x in mm})==17 and digest(canon(mm))==plan['central_metadata_sha256'],'central metadata mismatch')
 req(mm==[{k:y[k] for k in x} for x,y in zip(mm,plan['members'])] and sum(x['size'] for x in mm)==5600395,'central exact ordered plan')
def stream(z,plan,expires):
 central(z,plan);rows=[];total=0;manifest=None
 for x,p in zip(z.infolist(),plan['members']):
  n=0;h=hashlib.sha256();buf=bytearray() if x.filename=='MANIFEST-SHA256.json' else None
  with z.open(x) as f:
   for b in iter(lambda:f.read(32768),b''):
    check_live(expires);n+=len(b);total+=len(b);req(n<=p['size'] and n<=4194304 and total<=8388608,'decoded cap');h.update(b)
    if buf is not None:req(len(buf)+len(b)<=65536,'manifest cap');buf.extend(b)
  d=h.hexdigest();req(n==p['size'],'member size');role=p['proposed_role']
  if role=='EXACT_LOCAL_BYTE_ALIAS_PENDING_MEMBER_HASH':req(d==p['expected_sha256'],'local alias mismatch');final='PRODUCER_MEMBER_MATCHES_INDEPENDENT_LOCAL_REF'
  elif role=='EMPTY_TELEMETRY_SUPPORT':req(n==0 and d==digest(b''),'stderr nonempty');final='EMPTY_TELEMETRY_SUPPORT'
  elif role=='STATIC_NONPATH_METADATA_PENDING_INDEPENDENT_ROLE_REVIEW':req(d==p['expected_sha256'],'source/doc mismatch');final='INDEPENDENTLY_STATIC_REVIEWED_NONPATH_METADATA_BYTE_ALIAS'
  elif role=='TYPED_MEMBER_MANIFEST_PENDING_PARSE':req(buf is not None and manifest is None,'manifest identity');manifest=decode(buf);final='TYPED_MEMBER_MANIFEST_SUPPORT'
  else:raise ValueError('unknown role')
  rows.append(dict(name=x.filename,sha256=d,bytes=n,role=final,expected_ref=p.get('verified_local_ref'),static_metadata_ref=p.get('static_metadata_ref')))
 req(type(manifest)is dict and manifest=={x['name']:x['sha256'] for x in rows if x['name']!='MANIFEST-SHA256.json'} and total==5600395,'manifest or aggregate mismatch')
 return rows
def main():
 a=argparse.ArgumentParser()
 for k in ['root','plan','runner','review','groups','prior','producer-lease','producer-receipt','verification-lease','out']:a.add_argument('--'+k,required=True)
 q=a.parse_args();root=P(q.root).resolve()
 raw={k:path(root,getattr(q,k)).read_bytes() for k in ['plan','runner','review','groups','prior','producer_lease','producer_receipt','verification_lease']}
 for k,h in PINS.items():req(digest(raw[k])==h,'pinned '+k)
 p=decode(raw['plan']);g=decode(raw['groups']);old=decode(raw['prior']);prod=decode(raw['producer_receipt']);pl=decode(raw['producer_lease'])
 pins={k+'_sha256':digest(raw[k]) for k in ['plan','runner','review','groups','prior','producer_lease','producer_receipt']};pins['verifier_sha256']=digest(P(__file__).read_bytes())
 expiry=lease_doc(decode(raw['verification_lease']),pins);start=time.monotonic()
 req(len(os.sched_getaffinity(0))==1,'one CPU');req(prod['schema']=='AG05_ZIP_MEMBER_PROOF_RECEIPT_V1' and prod['source_run']==RUN and prod['scope_id']==SCOPE and prod['status']=='SCOPED_MEMBER_PROOF_REVIEW_PENDING','producer terminal')
 pb=dict(plan_sha256=PINS['plan'],runner_sha256=PINS['runner'],static_review_sha256=PINS['review'],container_groups_sha256=PINS['groups'])
 req(prod['bindings']==pb and prod['root_lease_sha256']==pins['producer_lease_sha256'] and pl['bindings']==pb,'producer receipt binding')
 for k in ['actual_raw_legal_history_replayed','all_prior_coverage_complete','global_historical_clearance','source_generation_authorized','labels_authorized','training_authorized']:req(prod[k] is False,'producer scope '+k)
 for k in ['all_members_exact_classified','all_members_classified_or_explicitly_unresolved','no_global_dedupe_authorized','no_extraction_to_disk']:req(prod[k] is True,'producer scope '+k)
 req(prod['unresolved']==[] and prod['actual_member_count']==17 and prod['actual_decoded_bytes']==5600395 and prod['actual_local_alias_files_rehashed']==9,'producer count')
 grp=p['container_group'];req(grp in g['groups'] and prod['all_container_path_refs_retained']==grp['paths'] and prod['container_sha256']==grp['sha256'] and prod['container_bytes']==grp['bytes'],'exact group')
 ledger={};oldrefs={x['path']:x for x in old['files']};req(len(oldrefs)==len(old['files']),'duplicate prior paths')
 for n in grp['paths']:read_hash(root,dict(path=n,sha256=grp['sha256'],bytes=grp['bytes']),expiry,ledger)
 for ref in [p['report_ref']]+p['static_source_refs']+list(p['static_member_refs'].values()):read_hash(root,ref,expiry,ledger)
 for m in p['members']:
  ref=m.get('verified_local_ref')
  if ref is not None:
   o=oldrefs[ref['path']];req(o['independent_exact_file_digest_equality'] is True and (o['sha256'],o['bytes'])==(ref['sha256'],ref['bytes']),'prior exact alias')
   read_hash(root,ref,expiry,ledger)
 f=path(root,grp['representative']);fd,s=open_checked(f,grp['bytes'])
 with fd:
  req(s==ledger[grp['representative']],'representative drift')
  with zipfile.ZipFile(fd) as z:rows=stream(z,p,expiry)
  req(ident(os.fstat(fd.fileno()))==s,'archive fd drift')
 req(rows==prod['member_rows'] and digest(canon(rows))==prod['member_rows_sha256'],'independent row equality')
 for n,s in ledger.items():req(ident(path(root,n).stat())==s,'terminal identity drift')
 check_live(expiry)
 out=root/q.out;req(out.parent==path(root,q.plan).parent and out.parent.resolve()==out.parent and not out.exists(),'fresh receipt')
 receipt=dict(schema='AG07_ZIP_MEMBER_TERMINAL_INDEPENDENT_V1',agent='AG07',source_run=RUN,scope_id=SCOPE,status='SCOPED_MEMBER_BYTE_EQUALITY_REVIEW_PENDING',bindings=pins,verification_lease_sha256=digest(raw['verification_lease']),exclusive_verification_lease=decode(raw['verification_lease'])['lease_id'],member_rows_sha256=digest(canon(rows)),actual_member_count=17,actual_decoded_bytes=5600395,exact_member_row_equality=True,all_container_path_refs_retained=grp['paths'],actual_legal_replay=False,no_extraction=True,no_alias_dedupe_authorized=True,all_prior_coverage_complete=False,global_historical_clearance=False,source_generation_authorized=False,labels_authorized=False,training_authorized=False,wall_s=time.monotonic()-start)
 b=canon(receipt);req(len(b)<=65536,'receipt cap')
 with out.open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
 req(out.read_bytes()==b,'readback');check_live(expiry);print(digest(b))
if __name__=='__main__':main()
