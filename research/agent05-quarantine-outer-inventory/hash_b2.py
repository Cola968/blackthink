#!/usr/bin/env python3
"""Hash only B2 exact GEN17 worker/complete refs; no chess, no decompression, no content output."""
import argparse,datetime as dt,hashlib,json,os,pathlib,stat,time
P=pathlib.Path
RUN='AG05-V3-DIFF-QUARANTINE-DEVREF-20261225'
PLAN_SHA='9199aabd66d7fb5c07826e9d16078343b18c83ceee507b9e4cc970da0262bdb3'
BATCH='E104_HASH_B2_GEN17_WORKERS_COMPLETE_RAW'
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
 need(issued.utcoffset()==expires.utcoffset()==dt.timedelta(0)and issued<=utc()<expires and 0<(expires-issued).total_seconds()<=600,'valid B2 10-minute lease')
 need(all(type(doc.get(k))is bool for k in ('exclusive_hash_only','no_other_heavy_jobs','actual_replay_authorized','source_generation_authorized','labels_authorized','training_authorized','global_historical_clearance','pc_off'))and all(type(doc.get(k))is int for k in ('maximum_cpu_threads','maximum_receipt_bytes','budget_eur')),'strict lease bool/int types')
 need(doc==dict(schema='AG05_QUARANTINE_ROOT_HASH_ONLY_LEASE_V1',source_run=RUN,batch_id=BATCH,coordinator='Ram Dotman',lease_id=doc.get('lease_id'),issued_utc=issued.isoformat(),expires_utc=expires.isoformat(),bindings=expected,exclusive_hash_only=True,no_other_heavy_jobs=True,maximum_cpu_threads=1,maximum_receipt_bytes=2**20,actual_replay_authorized=False,source_generation_authorized=False,labels_authorized=False,training_authorized=False,global_historical_clearance=False,pc_off=True,budget_eur=0)and str(doc.get('lease_id','')).startswith('DOT-'),'exact actual root hash lease')
 return expires
def discover(root):
 complete={x.parent for x in (root/'gen17-night').glob('shard-*/REPORT.json')}
 partial={x for x in (root/'gen17-night').glob('shard-*')if x.is_dir()and x not in complete}
 need(len(complete)==432 and partial=={root/'gen17-night'/n for n in ('shard-244535600-2400-40000','shard-244540400-2400-40000','shard-244705280-2400-40000')},'exact report-backed/partial namespace')
 a={str(f.relative_to(root))for d in complete for f in d.glob('worker*.jsonl')};b={str(f.relative_to(root))for d in partial for f in d.glob('worker*.jsonl')};c={str(f.relative_to(root))for d in complete for f in d.glob('games-complete.jsonl')}
 need(len(a)==3174 and len(b)==24 and len(c)==432 and not(a&b or a&c or b&c),'exact B2 paths all complete/raw, no omission')
 for d in partial:need(not(d/'REPORT.json').exists()and not(d/'games-complete.jsonl').exists(),'partial artifacts changed')
 return a|b|c
def hash_file(f,ref,expires):
 a=f.stat();need(stat.S_ISREG(a.st_mode)and a.st_size==ref['bytes']and a.st_mtime_ns==ref['mtime_ns'],'stat plan drift')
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
 ap=argparse.ArgumentParser();ap.add_argument('--root',required=True);ap.add_argument('--plan',required=True);ap.add_argument('--lease',required=True);ap.add_argument('--b1-producer',required=True);ap.add_argument('--b1-independent',required=True);ap.add_argument('--out',required=True);a=ap.parse_args();root=P(a.root).resolve()
 planf=path(root,a.plan);raw=planf.read_bytes();need(sha(raw)==PLAN_SHA,'pinned actual B2 plan');plan=read_json(raw)
 need(plan['schema']=='AG05_QUARANTINE_HASH_BATCH_PLAN_V1' and plan['source_run']==RUN and plan['batch_id']==BATCH and plan['status']=='DRAFT_ROOT_LEASE_REQUIRED' and plan['actual_content_hashes_computed']is False,'plan scope')
 b1p=path(root,a.b1_producer).read_bytes();b1i=path(root,a.b1_independent).read_bytes();need(sha(b1p)==plan['b1_producer_receipt_sha256'] and sha(b1i)==plan['b1_independent_receipt_sha256'],'exact actual B1 terminal triplet bound')
 bp=read_json(b1p);bi=read_json(b1i);need(bp['schema']=='AG05_QUARANTINE_HASH_BATCH_RECEIPT_V1'and bi['schema']=='AG07_QUARANTINE_HASH_BATCH_INDEPENDENT_V1'and bi['producer_receipt_sha256']==sha(b1p)and bi['independent_exact_file_digest_equality']is True and bi['file_count']==871 and bi['actual_bytes_hashed']==59568807 and bi['actual_previous_pins_matched']==868 and bi['new_actual_hashes']==3 and bi['actual_legal_paths_replayed']is False and bi['global_historical_clearance']is False and bi['files_sha256']==bp['files_sha256'],'independent exact B1 actual equality')
 leasef=path(root,a.lease);lr=leasef.read_bytes();doc=read_json(lr)
 expected=dict(hash_batch_plan_sha256=PLAN_SHA,hash_runner_sha256=sha(P(__file__).read_bytes()),base_metadata_sha256=plan['base_metadata_sha256'],role_delta_sha256=plan['role_delta_sha256'],b1_producer_receipt_sha256=sha(b1p),b1_independent_receipt_sha256=sha(b1i))
 expires=lease(expected,doc)
 files=plan['files'];names=[x['path']for x in files]
 need(names==sorted(set(names)) and set(names)==discover(root) and len(names)==3630 and sum(x['bytes']for x in files)==1123844607 and sha(canon(names))==plan['ordered_path_list_sha256'] and not(set(names)&{x['path']for x in bp['files']}),'exact B2 refs')
 out=root/a.out;need(out.parent.resolve()==out.parent and out.parent.is_dir()and not out.exists()and out.parent==planf.parent,'fresh exact output directory')
 free=os.statvfs(out.parent);need(free.f_bavail*free.f_frsize>=3017867264+2**20,'output floor')
 start=utc();wall=time.monotonic();cpu=time.process_time();hashed=[hash_file(path(root,x['path']),x,expires)for x in files];rows=[row for row,_ in hashed]
 need(utc()<expires and set(names)==discover(root) and sum(x['matched_previous_pin']for x in rows)==3606,'terminal expiry, pin or file set drift')
 for ref,(_,original) in zip(files,hashed):
  st=path(root,ref['path']).stat();need(identity(st)==original,'terminal full file identity drift')
 result=dict(schema='AG05_QUARANTINE_HASH_BATCH_RECEIPT_V1',source_run=RUN,batch_id=BATCH,status='HASH_ONLY_REVIEW_PENDING',bindings=expected,root_lease_sha256=sha(lr),file_count=len(rows),actual_bytes_hashed=sum(x['bytes']for x in rows),actual_previous_pins_matched=sum(x['matched_previous_pin']for x in rows),new_actual_hashes=sum(not x['matched_previous_pin']for x in rows),files=rows,files_sha256=sha(canon(rows)),started_utc=start.isoformat(),ended_utc=utc().isoformat(),wall_s=time.monotonic()-wall,cpu_s=time.process_time()-cpu,raw_workers_hashed=True,all_other_raw_paths_unverified=True,actual_legal_paths_replayed=False,source_generation_authorized=False,labels_authorized=False,training_authorized=False,global_historical_clearance=False)
 payload=canon(result);need(len(payload)<=2**20,'cap')
 with out.open('xb')as f:f.write(payload);f.flush();os.fsync(f.fileno())
 need(out.read_bytes()==payload,'receipt readback mismatch');need(utc()<expires,'lease expired during receipt fsync/readback');print(json.dumps(dict(receipt_sha256=sha(payload),files=len(rows),bytes=result['actual_bytes_hashed'],matched=result['actual_previous_pins_matched'],new=result['new_actual_hashes'],wall_s=result['wall_s'],cpu_s=result['cpu_s'])))
if __name__=='__main__':main()

