#!/usr/bin/env python3
"""Hash only B4 exact bounded omitted linkage refs; no chess, no decompression, no content output."""
import argparse,datetime as dt,hashlib,json,os,pathlib,stat,time
P=pathlib.Path
RUN='AG05-V3-DIFF-QUARANTINE-DEVREF-20261225'
PLAN_SHA='b0188f2a22ba75f1d5ed229048f09cd73b03f37c725931e676a897aa89e92b4a'
BATCH='E104_HASH_B4_ADDITIONAL_PREFIX_LINKS'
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
 need(issued.utcoffset()==expires.utcoffset()==dt.timedelta(0)and issued<=utc()<expires and 0<(expires-issued).total_seconds()<=300,'valid B4 5-minute lease')
 need(all(type(doc.get(k))is bool for k in ('exclusive_hash_only','no_other_heavy_jobs','actual_replay_authorized','source_generation_authorized','labels_authorized','training_authorized','global_historical_clearance','pc_off'))and all(type(doc.get(k))is int for k in ('maximum_cpu_threads','maximum_receipt_bytes','budget_eur')),'strict lease bool/int types')
 need(doc==dict(schema='AG05_QUARANTINE_ROOT_HASH_ONLY_LEASE_V1',source_run=RUN,batch_id=BATCH,coordinator='Ram Dotman',lease_id=doc.get('lease_id'),issued_utc=issued.isoformat(),expires_utc=expires.isoformat(),bindings=expected,exclusive_hash_only=True,no_other_heavy_jobs=True,maximum_cpu_threads=1,maximum_receipt_bytes=2**20,actual_replay_authorized=False,source_generation_authorized=False,labels_authorized=False,training_authorized=False,global_historical_clearance=False,pc_off=True,budget_eur=0)and str(doc.get('lease_id','')).startswith('DOT-'),'exact actual root hash lease')
 return expires
def discover(root,known):
 names={'input.txt','input.tsv','panel.tsv','panel.jsonl','fixtures.tsv','fixtures.jsonl','frozen.jsonl','frozen-cohort.jsonl','frozen-index.json','matched-quarantine.jsonl','true20k-quarantine.jsonl','synthetic-cohort.jsonl','oracle-technical-rows.jsonl','synthetic-oracle-technical-rows.jsonl'}
 selected=set()
 for d in root.iterdir():
  if not d.is_dir()or not d.name.startswith(('blackthink','gen17','kaggle','bt-feature','compute-coord','day25')):continue
  for f in d.rglob('*'):
   if not f.is_file():continue
   k=str(f.relative_to(root));n=f.name.lower()
   if k in known or k.startswith(('day25-expansion/agent05-quarantine-outer-inventory/','day25-expansion/agent05-v3-diff-quarantine-raw/','gen17-night/shard-')):continue
   if n in names or (f.suffix.lower()in('.jsonl','.tsv','.txt','.json')and any(x in n for x in ('frozen-','matched-','cohort-','-cohort','-panel','-fixtures','-input','quarantine-rows','-quarantine.jsonl'))):selected.add(k)
 direct=['day25-expansion/corr-timed-loss-audit/'+n for n in ('CONFIRM.json','DEEP.jsonl','SHALLOW.jsonl')]
 for n in ('state-aliasing','state-history-pilot','state-history-deep'):
  for f in ('DETAILS.json','SELECTION.json','SOURCE-PROVENANCE.json','STATIC.tsv'):
   if (root/'day25-expansion'/n/f).is_file():direct.append('day25-expansion/'+n+'/'+f)
 for i in range(6):
  for budget in (2500,20000):
   f=f'day25-expansion/fresh-pilot/lworker{i}/RECEIPT-{budget}.json'
   if (root/f).is_file():direct.append(f)
 for f in sorted((root/'day25-expansion/nnue-layer-attribution').glob('*-actual.tsv')):direct.append(str(f.relative_to(root)))
 for k in direct:
  if k not in known:selected.add(k)
 return selected
def prior_broad_composition(plan,planf):
 folder=planf.parent;f=folder/'OUTER-HASH-COMPOSITION-INDEPENDENT.json';need(f.resolve()==f and f.is_file(),'exact original composition path')
 raw=f.read_bytes();need(sha(raw)==plan['original_8869_composition_sha256'],'exact immutable original broad ledger')
 prior=read_json(raw);need(prior['schema']=='AG05_OUTER_HASH_COMPOSITION_DRAFT_V1' and prior['all_8869_independent_hashes_verified']is True and prior['actual_file_count']==8869 and prior['files_sha256']==plan['original_8869_files_sha256']==sha(canon(prior['files']))and prior['all_prior_coverage_complete']is False,'prior scoped byte equality only')
 return {z['path']for z in prior['files']}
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
 planf=path(root,a.plan);raw=planf.read_bytes();need(sha(raw)==PLAN_SHA,'pinned actual B4 plan');plan=read_json(raw)
 need(plan['schema']=='AG05_QUARANTINE_HASH_BATCH_PLAN_V1' and plan['source_run']==RUN and plan['batch_id']==BATCH and plan['status']=='DRAFT_ROOT_LEASE_REQUIRED' and plan['actual_content_hashes_computed']is False,'plan scope')
 leasef=path(root,a.lease);lr=leasef.read_bytes();doc=read_json(lr)
 expected=dict(hash_batch_plan_sha256=PLAN_SHA,hash_runner_sha256=sha(P(__file__).read_bytes()),base_metadata_sha256=plan['base_metadata_sha256'],original_8869_composition_sha256=plan['original_8869_composition_sha256'],original_8869_files_sha256=plan['original_8869_files_sha256'],additional_metadata_discovery_sha256=plan['additional_metadata_discovery_sha256'])
 expires=lease(expected,doc)
 known=prior_broad_composition(plan,planf)
 files=plan['files'];names=[x['path']for x in files]
 need(names==sorted(set(names)) and set(names)==discover(root,known) and len(names)==261 and sum(x['bytes']for x in files)==380134854 and not(set(names)&known) and sha(canon(names))==plan['ordered_path_list_sha256'],'exact B4 refs')
 code={};
 for ref in files:
  for z in ref['static_producer_evidence']:
   need(code.setdefault(z['path'],(z['sha256'],z['bytes']))==(z['sha256'],z['bytes']),'conflicting static producer pin')
 for rel,(digest,n) in code.items():
  f=path(root,rel);content=f.read_bytes();need(len(content)==n and sha(content)==digest,'static producer evidence drift')
 out=root/a.out;need(out.parent.resolve()==out.parent and out.parent.is_dir()and not out.exists()and out.parent==planf.parent,'fresh exact output directory')
 free=os.statvfs(out.parent);need(free.f_bavail*free.f_frsize>=3017867264+2**20,'output floor')
 start=utc();wall=time.monotonic();cpu=time.process_time();hashed=[hash_file(path(root,x['path']),x,expires)for x in files];rows=[row for row,_ in hashed]
 need(utc()<expires and set(names)==discover(root,known) and sum(x['matched_previous_pin']for x in rows)==13,'terminal expiry, pin or file set drift')
 for ref,(_,original) in zip(files,hashed):
  st=path(root,ref['path']).stat();need(identity(st)==original,'terminal full file identity drift')
 result=dict(schema='AG05_QUARANTINE_HASH_BATCH_RECEIPT_V1',source_run=RUN,batch_id=BATCH,status='HASH_ONLY_REVIEW_PENDING',bindings=expected,root_lease_sha256=sha(lr),file_count=len(rows),actual_bytes_hashed=sum(x['bytes']for x in rows),actual_previous_pins_matched=sum(x['matched_previous_pin']for x in rows),new_actual_hashes=sum(not x['matched_previous_pin']for x in rows),files=rows,files_sha256=sha(canon(rows)),started_utc=start.isoformat(),ended_utc=utc().isoformat(),wall_s=time.monotonic()-wall,cpu_s=time.process_time()-cpu,raw_workers_hashed=False,archive_members_decompressed=False,all_prior_coverage_complete=False,all_b4_candidate_bytes_hashed=True,actual_legal_paths_replayed=False,source_generation_authorized=False,labels_authorized=False,training_authorized=False,global_historical_clearance=False)
 payload=canon(result);need(len(payload)<=2**20,'cap')
 with out.open('xb')as f:f.write(payload);f.flush();os.fsync(f.fileno())
 need(out.read_bytes()==payload,'receipt readback mismatch');need(utc()<expires,'lease expired during receipt fsync/readback');print(json.dumps(dict(receipt_sha256=sha(payload),files=len(rows),bytes=result['actual_bytes_hashed'],matched=result['actual_previous_pins_matched'],new=result['new_actual_hashes'],wall_s=result['wall_s'],cpu_s=result['cpu_s'])))
if __name__=='__main__':main()

