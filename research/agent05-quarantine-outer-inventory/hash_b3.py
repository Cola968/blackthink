#!/usr/bin/env python3
"""Hash only B3 exact remaining broader prior candidate refs; no chess, no decompression, no content output."""
import argparse,datetime as dt,hashlib,json,os,pathlib,stat,time
P=pathlib.Path
RUN='AG05-V3-DIFF-QUARANTINE-DEVREF-20261225'
PLAN_SHA='0e7c86bd67b609bb3af266a79c2cfeffd2362870ad0da418e7de1138e87390e1'
BATCH='E104_HASH_B3_OTHER_BROAD_CANDIDATES'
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
 need(issued.utcoffset()==expires.utcoffset()==dt.timedelta(0)and issued<=utc()<expires and 0<(expires-issued).total_seconds()<=600,'valid B3 10-minute lease')
 need(all(type(doc.get(k))is bool for k in ('exclusive_hash_only','no_other_heavy_jobs','actual_replay_authorized','source_generation_authorized','labels_authorized','training_authorized','global_historical_clearance','pc_off'))and all(type(doc.get(k))is int for k in ('maximum_cpu_threads','maximum_receipt_bytes','budget_eur')),'strict lease bool/int types')
 need(doc==dict(schema='AG05_QUARANTINE_ROOT_HASH_ONLY_LEASE_V1',source_run=RUN,batch_id=BATCH,coordinator='Ram Dotman',lease_id=doc.get('lease_id'),issued_utc=issued.isoformat(),expires_utc=expires.isoformat(),bindings=expected,exclusive_hash_only=True,no_other_heavy_jobs=True,maximum_cpu_threads=1,maximum_receipt_bytes=2*2**20,actual_replay_authorized=False,source_generation_authorized=False,labels_authorized=False,training_authorized=False,global_historical_clearance=False,pc_off=True,budget_eur=0)and str(doc.get('lease_id','')).startswith('DOT-'),'exact actual root hash lease')
 return expires
def discover(root,plan,done):
 # Exact metadata-only helper, pinned code + metadata floor: no raw read, no archive extraction.
 import sys
 qp=path(root,'day25-expansion/agent05-differential-quarantine-prereg/quarantine_common.py')
 need(sha(qp.read_bytes())==plan['discovery_code_sha256'],'exact discovery code')
 sys.path.insert(0,str(qp.parent));import quarantine_common as q
 need(P(q.__file__).resolve()==qp and q.BROAD_PATHS_SHA==plan['broad_candidate_paths_sha256'],'exact metadata-only discovery helper')
 r,_,_=q.required_historical_candidates(root,done);fresh=q.discover_broad_candidates(root,r)
 need(len(fresh)==8869 and sha(canon(sorted(fresh)))==plan['broad_candidate_paths_sha256'],'broader actual candidate discovery drift')
 return fresh-done
def scoped_composition(root,plan,planf):
 folder=planf.parent
 def load(name,h):
  f=folder/name;need(f.resolve()==f and f.is_file()and not f.is_symlink(),'exact scoped metadata ref')
  raw=f.read_bytes();need(sha(raw)==h,'exact scoped metadata SHA '+name);return read_json(raw)
 c=load('GEN17-SCOPE-HASH-COMPOSITION.json',plan['gen17_scope_hash_composition_sha256'])
 need(c['schema']=='AG05_GEN17_SCOPE_HASH_COMPOSITION_V1'and c['all_4501_scoped_hashes_independently_verified']is True and c['actual_manifest_replay_executed']is False and c['global_historical_clearance']is False,'scoped hash-only composition')
 cv=load('GEN17-COMPLETE-SCOPE.json',plan['complete_scope_manifest_sha256']);pv=load('GEN17-PARTIAL-SCOPE.json',plan['partial_scope_manifest_sha256'])
 need(c['complete_manifest_sha256']==plan['complete_scope_manifest_sha256']and c['partial_manifest_sha256']==plan['partial_scope_manifest_sha256']and len(cv['files'])==4470 and len(pv['files'])==27 and len(pv['nonpath_files'])==4,'exact previous scoped manifests')
 refs=cv['files']+pv['files']+pv['nonpath_files'];done={z['path']for z in refs}
 need(len(done)==4501 and sum(z['bytes']for z in refs)==1183413414,'exact previous scoped refs')
 for batch,b in c['bindings'].items():
  p=load(batch+'-ACTUAL.json',b['producer_receipt_sha256']);i=load(batch+'-AG07-ACTUAL.json',b['independent_receipt_sha256'])
  need(i['independent_exact_file_digest_equality']is True and i['producer_receipt_sha256']==b['producer_receipt_sha256']and p['files_sha256']==i['files_sha256']==b['files_sha256']and sha(canon(p['files']))==b['files_sha256']and i['actual_legal_paths_replayed']is False and i['global_historical_clearance']is False,'exact B1/B2 independent byte equality')
 return done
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
 planf=path(root,a.plan);raw=planf.read_bytes();need(sha(raw)==PLAN_SHA,'pinned actual B3 plan');plan=read_json(raw)
 need(plan['schema']=='AG05_QUARANTINE_HASH_BATCH_PLAN_V1' and plan['source_run']==RUN and plan['batch_id']==BATCH and plan['status']=='DRAFT_ROOT_LEASE_REQUIRED' and plan['actual_content_hashes_computed']is False,'plan scope')
 leasef=path(root,a.lease);lr=leasef.read_bytes();doc=read_json(lr)
 expected=dict(hash_batch_plan_sha256=PLAN_SHA,hash_runner_sha256=sha(P(__file__).read_bytes()),base_metadata_sha256=plan['base_metadata_sha256'],role_delta_sha256=plan['role_delta_sha256'],broad_candidate_paths_sha256=plan['broad_candidate_paths_sha256'],discovery_code_sha256=plan['discovery_code_sha256'],gen17_scope_hash_composition_sha256=plan['gen17_scope_hash_composition_sha256'],complete_scope_manifest_sha256=plan['complete_scope_manifest_sha256'],partial_scope_manifest_sha256=plan['partial_scope_manifest_sha256'])
 expires=lease(expected,doc)
 done=scoped_composition(root,plan,planf)
 files=plan['files'];names=[x['path']for x in files]
 need(names==sorted(set(names)) and set(names)==discover(root,plan,done) and len(names)==4368 and sum(x['bytes']for x in files)==5369375955 and not(set(names)&done) and sha(canon(names))==plan['ordered_path_list_sha256'],'exact B3 refs')
 out=root/a.out;need(out.parent.resolve()==out.parent and out.parent.is_dir()and not out.exists()and out.parent==planf.parent,'fresh exact output directory')
 free=os.statvfs(out.parent);need(free.f_bavail*free.f_frsize>=3017867264+2*2**20,'output floor')
 start=utc();wall=time.monotonic();cpu=time.process_time();hashed=[hash_file(path(root,x['path']),x,expires)for x in files];rows=[row for row,_ in hashed]
 need(utc()<expires and set(names)==discover(root,plan,done) and sum(x['matched_previous_pin']for x in rows)==1044,'terminal expiry, pin or file set drift')
 for ref,(_,original) in zip(files,hashed):
  st=path(root,ref['path']).stat();need(identity(st)==original,'terminal full file identity drift')
 result=dict(schema='AG05_QUARANTINE_HASH_BATCH_RECEIPT_V1',source_run=RUN,batch_id=BATCH,status='HASH_ONLY_REVIEW_PENDING',bindings=expected,root_lease_sha256=sha(lr),file_count=len(rows),actual_bytes_hashed=sum(x['bytes']for x in rows),actual_previous_pins_matched=sum(x['matched_previous_pin']for x in rows),new_actual_hashes=sum(not x['matched_previous_pin']for x in rows),files=rows,files_sha256=sha(canon(rows)),started_utc=start.isoformat(),ended_utc=utc().isoformat(),wall_s=time.monotonic()-wall,cpu_s=time.process_time()-cpu,raw_workers_hashed=True,archive_members_decompressed=False,all_prior_coverage_complete=False,all_broad_candidate_bytes_hashed=True,actual_legal_paths_replayed=False,source_generation_authorized=False,labels_authorized=False,training_authorized=False,global_historical_clearance=False)
 payload=canon(result);need(len(payload)<=2*2**20,'cap')
 with out.open('xb')as f:f.write(payload);f.flush();os.fsync(f.fileno())
 need(out.read_bytes()==payload,'receipt readback mismatch');need(utc()<expires,'lease expired during receipt fsync/readback');print(json.dumps(dict(receipt_sha256=sha(payload),files=len(rows),bytes=result['actual_bytes_hashed'],matched=result['actual_previous_pins_matched'],new=result['new_actual_hashes'],wall_s=result['wall_s'],cpu_s=result['cpu_s'])))
if __name__=='__main__':main()

