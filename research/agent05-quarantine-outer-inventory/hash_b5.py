#!/usr/bin/env python3
"""Hash only B5 exact early numbered raw-game refs; no chess, no decompression, no content output."""
import argparse,datetime as dt,hashlib,json,os,pathlib,stat,time
P=pathlib.Path
RUN='AG05-V3-DIFF-QUARANTINE-DEVREF-20261225'
PLAN_SHA='1bc897f02f3bb30b1c16445794a1636288f2e6875cce1c94f04be2053f41d8fe'
BATCH='E104_HASH_B5_EARLY_NUMERIC_RAW_GAMES'
def need(x,msg):
 if not x:raise ValueError(msg)
def canon(x):return json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=True).encode()+b'\n'
def sha(b):return hashlib.sha256(b).hexdigest()
def utc():return dt.datetime.now(dt.timezone.utc)
def path(root,rel):
 need(type(rel)is str and not P(rel).is_absolute()and '..'not in P(rel).parts,'relative path')
 f=root/rel;need(f.resolve()==f and f.is_file()and not f.is_symlink(),'regular immutable path')
 return f
def read_json(raw):
 def unique(pairs):
  d={}
  for k,v in pairs:
   need(k not in d,'duplicate JSON key');d[k]=v
  return d
 return json.loads(raw,object_pairs_hook=unique)
def identity(s):return (s.st_dev,s.st_ino,s.st_mode,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
def lease(expected,doc):
 issued=dt.datetime.fromisoformat(doc['issued_utc']);expires=dt.datetime.fromisoformat(doc['expires_utc'])
 need(issued.utcoffset()==expires.utcoffset()==dt.timedelta(0)and issued<=utc()<expires and 0<(expires-issued).total_seconds()<=300,'valid B5 5-minute lease')
 need(all(type(doc.get(k))is bool for k in ('exclusive_hash_only','no_other_heavy_jobs','actual_replay_authorized','source_generation_authorized','labels_authorized','training_authorized','global_historical_clearance','pc_off'))and all(type(doc.get(k))is int for k in ('maximum_cpu_threads','maximum_receipt_bytes','budget_eur')),'strict lease bool/int types')
 need(doc==dict(schema='AG05_QUARANTINE_ROOT_HASH_ONLY_LEASE_V1',source_run=RUN,batch_id=BATCH,coordinator='Ram Dotman',lease_id=doc.get('lease_id'),issued_utc=issued.isoformat(),expires_utc=expires.isoformat(),bindings=expected,exclusive_hash_only=True,no_other_heavy_jobs=True,maximum_cpu_threads=1,maximum_receipt_bytes=2**20,actual_replay_authorized=False,source_generation_authorized=False,labels_authorized=False,training_authorized=False,global_historical_clearance=False,pc_off=True,budget_eur=0)and str(doc.get('lease_id','')).startswith('DOT-'),'exact actual root hash lease')
 return expires
def discover(root,plan,known):
 import re
 expected=set()
 for scope in plan['scopes']:
  d=root/scope['raw_directory'];need(d.resolve()==d and d.is_dir(),'exact numbered game directory')
  names={f.name for f in d.iterdir()if f.is_file()};need(names=={f'{i:09d}.json'for i in range(scope['raw_count'])},'exact numbered game files')
  expected|={str((d/n).relative_to(root))for n in names}
 actual=set()
 for d in root.iterdir():
  if not d.is_dir()or not d.name.startswith(('blackthink','gen17','kaggle','bt-feature','compute-coord','day25')):continue
  for f in d.rglob('*.json'):
   rel=str(f.relative_to(root))
   if f.parent.name=='games'and re.fullmatch(r'\d{6,12}',f.stem)and rel not in known:actual.add(rel)
 need(actual==expected and len(actual)==2384,'numeric raw game scope drift')
 return actual
def verify_prior(root,plan,planf):
 folder=planf.parent
 def load(name,h=None):
  f=folder/name;need(f.resolve()==f and f.is_file(),'exact prior receipt path')
  raw=f.read_bytes();need(h is None or sha(raw)==h,'exact prior receipt SHA')
  return read_json(raw),sha(raw)
 prior,_=load('OUTER-HASH-COMPOSITION-INDEPENDENT.json',plan['original_8869_composition_sha256'])
 need(prior['schema']=='AG05_OUTER_HASH_COMPOSITION_DRAFT_V1'and prior['all_8869_independent_hashes_verified']is True and prior['files_sha256']==plan['original_8869_files_sha256']==sha(canon(prior['files']))and prior['actual_file_count']==8869,'original exact scope byte equality only')
 b4plan,_=load('HASH-B4-PLAN.json',plan['b4_plan_sha256']);bp,ps=load('E109-B4-ACTUAL.json');bi,is_=load('E109-B4-AG07-ACTUAL.json')
 need(bp['schema']=='AG05_QUARANTINE_HASH_BATCH_RECEIPT_V1'and bi['schema']=='AG07_QUARANTINE_HASH_BATCH_INDEPENDENT_V1'and bi['producer_receipt_sha256']==ps and bi['independent_exact_file_digest_equality']is True and bp['files_sha256']==bi['files_sha256']==sha(canon(bp['files']))and bp['bindings']['hash_batch_plan_sha256']==plan['b4_plan_sha256']and bi['actual_legal_paths_replayed']is False and bi['global_historical_clearance']is False and bi['file_count']==261 and bi['actual_bytes_hashed']==380134854 and {z['path']for z in bp['files']}=={z['path']for z in b4plan['files']},'actual independent B4 exact digest receipt')
 known={z['path']for z in prior['files']}|{z['path']for z in bp['files']}
 need(len(known)==9130,'exact original + B4 disjoint paths')
 return known,ps,is_
def hash_file(f,ref,expires):
 a=f.stat();need(stat.S_ISREG(a.st_mode)and identity(a)==(ref['dev'],ref['inode'],ref['mode'],ref['bytes'],ref['mtime_ns'],ref['ctime_ns']),'full stat plan drift')
 fd=os.open(f,os.O_RDONLY|os.O_NOFOLLOW)
 with os.fdopen(fd,'rb')as stream:
  need(identity(os.fstat(stream.fileno()))==identity(a),'fd identity drift')
  h=hashlib.sha256();n=0
  while True:
   need(utc()<expires,'lease expiry during hash')
   b=stream.read(1<<20)
   if not b:break
   h.update(b);n+=len(b)
   need(n<=ref['bytes'],'file grew')
  need(identity(os.fstat(stream.fileno()))==identity(a),'open file changed')
 need(identity(f.stat())==identity(a) and n==ref['bytes'],'file changed or byte count')
 d=h.hexdigest();need(ref['expected_sha256']is None or d==ref['expected_sha256'],'prior SHA mismatch '+ref['path'])
 return dict(path=ref['path'],sha256=d,bytes=n,matched_previous_pin=ref['expected_sha256']is not None),identity(a)
def main():
 ap=argparse.ArgumentParser();ap.add_argument('--root',required=True);ap.add_argument('--plan',required=True);ap.add_argument('--lease',required=True);ap.add_argument('--out',required=True);a=ap.parse_args();root=P(a.root).resolve()
 planf=path(root,a.plan);raw=planf.read_bytes();need(sha(raw)==PLAN_SHA,'pinned actual B5 plan');plan=read_json(raw)
 need(plan['schema']=='AG05_QUARANTINE_HASH_BATCH_PLAN_V1' and plan['source_run']==RUN and plan['batch_id']==BATCH and plan['status']=='DRAFT_ROOT_LEASE_REQUIRED' and plan['actual_content_hashes_computed']is False,'plan scope')
 leasef=path(root,a.lease);lr=leasef.read_bytes();doc=read_json(lr)
 known,b4p,b4i=verify_prior(root,plan,planf)
 expected=dict(hash_batch_plan_sha256=PLAN_SHA,hash_runner_sha256=sha(P(__file__).read_bytes()),original_8869_composition_sha256=plan['original_8869_composition_sha256'],original_8869_files_sha256=plan['original_8869_files_sha256'],b4_plan_sha256=plan['b4_plan_sha256'],b4_producer_receipt_sha256=b4p,b4_independent_receipt_sha256=b4i)
 expires=lease(expected,doc)
 files=plan['files'];names=[x['path']for x in files]
 need(names==sorted(set(names)) and set(names)==discover(root,plan,known) and len(names)==2384 and sum(x['bytes']for x in files)==20143653 and not(set(names)&known) and sha(canon(names))==plan['ordered_path_list_sha256'],'exact B5 refs')
 code={};
 for scope in plan['scopes']:
  for z in scope['static_source_evidence']:
   need(code.setdefault(z['path'],(z['sha256'],z['bytes']))==(z['sha256'],z['bytes']),'conflicting static producer pin')
 for rel,(digest,n) in code.items():
  f=path(root,rel);content=f.read_bytes();need(len(content)==n and sha(content)==digest,'static producer evidence drift')
 out=root/a.out;need(out.parent.resolve()==out.parent and out.parent.is_dir()and not out.exists()and out.parent==planf.parent,'fresh exact output directory')
 free=os.statvfs(out.parent);need(free.f_bavail*free.f_frsize>=3017867264+2**20,'output floor')
 start=utc();wall=time.monotonic();cpu=time.process_time();hashed=[hash_file(path(root,x['path']),x,expires)for x in files];rows=[row for row,_ in hashed]
 need(utc()<expires and set(names)==discover(root,plan,known) and sum(x['matched_previous_pin']for x in rows)==2096,'terminal expiry, pin or file set drift')
 for ref,(_,original) in zip(files,hashed):
  st=path(root,ref['path']).stat();need(identity(st)==original,'terminal full file identity drift')
 result=dict(schema='AG05_QUARANTINE_HASH_BATCH_RECEIPT_V1',source_run=RUN,batch_id=BATCH,status='HASH_ONLY_REVIEW_PENDING',bindings=expected,root_lease_sha256=sha(lr),file_count=len(rows),actual_bytes_hashed=sum(x['bytes']for x in rows),actual_previous_pins_matched=sum(x['matched_previous_pin']for x in rows),new_actual_hashes=sum(not x['matched_previous_pin']for x in rows),files=rows,files_sha256=sha(canon(rows)),started_utc=start.isoformat(),ended_utc=utc().isoformat(),wall_s=time.monotonic()-wall,cpu_s=time.process_time()-cpu,raw_workers_hashed=False,numbered_raw_game_files_hashed=True,archive_members_decompressed=False,all_prior_coverage_complete=False,actual_legal_paths_replayed=False,source_generation_authorized=False,labels_authorized=False,training_authorized=False,global_historical_clearance=False)
 payload=canon(result);need(len(payload)<=2**20,'cap')
 with out.open('xb')as f:f.write(payload);f.flush();os.fsync(f.fileno())
 need(out.read_bytes()==payload,'receipt readback mismatch');need(utc()<expires,'lease expired during receipt fsync/readback');print(json.dumps(dict(receipt_sha256=sha(payload),files=len(rows),bytes=result['actual_bytes_hashed'],matched=result['actual_previous_pins_matched'],new=result['new_actual_hashes'],wall_s=result['wall_s'],cpu_s=result['cpu_s'])))
if __name__=='__main__':main()

