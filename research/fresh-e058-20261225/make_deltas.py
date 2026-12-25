"""Lossless E058 actual output-LR BNN patches vs exact Gen13 and verified local checkpoints."""
from pathlib import Path
import json,hashlib,gzip,struct,tarfile
P=Path(__file__).resolve().parent;B=P.parents[2];R=P/'RESEARCH-ONLY-E058-runs'
sha=lambda f:hashlib.file_digest(f.open('rb'),'sha256').hexdigest()
base=B/'compute-coordinator-20261225/BT-A-018/package/engines/00-REFERENCE-MAX-A2-Gen13/blackthink.bnn';assert sha(base)=='134fc41cd6585f69e22526b54495b3f47343e2b4539fcc48efaaaae1072d2f96'
source=base.read_bytes();r=json.load((R/'RESULT.json').open());out=[];files={}
for x in r['results']:
 p=R/x['candidate_bnn'];assert sha(p)==x['candidate_bnn_sha256'];data=p.read_bytes();assert len(data)==len(source)
 patch=bytearray();count=0
 for i,(a,b)in enumerate(zip(source,data)):
  if a!=b:patch.extend(struct.pack('<IB',i,b));count+=1
 f=P/(p.stem+'.delta5.gz');f.write_bytes(gzip.compress(patch,compresslevel=9,mtime=0));assert len(patch)==count*5
 restored=bytearray(source)
 for i,b in struct.iter_unpack('<IB',gzip.decompress(f.read_bytes())):restored[i]=b
 assert bytes(restored)==data
 out.append(dict(name=p.name,seed=x['seed'],arm=20000,output_lr_multiplier=2.0,size_bytes=len(data),bnn_sha256=sha(p),delta_file=f.name,delta_sha256=sha(f),changed_bytes=count,checkpoint_sha256=x['matched_checkpoint_sha256'],matched_steps=x['matched_steps'],research_only=True))
 d=p.parent;files[str(p.relative_to(R))]=sha(p)
 for fn in ('trainer/checkpoint.pt',f'trainer/epoch-{x["matched_epoch"]:02d}.pt','RESULT.json','EXPORT-REPORT.json','trainer/config.json','trainer/metrics.jsonl'):
  g=d/fn;files[str(g.relative_to(R))]=sha(g)
manifest=dict(scope='Actual E058 output-LR BNN lossless delta, fixed-width offset:uint32 byte:uint8 records compressed gzip. No model approximation; never Champion/official claim.',base_bnn_sha256=sha(base),models=out,source_result_sha256=sha(R/'RESULT.json'),research_only=True)
(P/'E058-MODEL-DELTAS.json').write_text(json.dumps(manifest,indent=2)+'\n');print([(m['name'],m['changed_bytes'])for m in out],flush=True)
files['RESULT.json']=sha(R/'RESULT.json');files['PLAN.json']=sha(R/'PLAN.json')
archive=P/'E058-RESEARCH-ONLY-LOCAL-MODEL-CHECKPOINT-BACKUP.tar.gz'
with tarfile.open(archive,'w:gz',compresslevel=2)as t:
 for f in files:t.add(R/f,arcname=f)
with tarfile.open(archive)as t:
 members=t.getmembers();assert len(members)==len(files)
 for x in members:assert hashlib.file_digest(t.extractfile(x),'sha256').hexdigest()==files[x.name]
(P/'E058-MODEL-BACKUP-RECEIPT.json').write_text(json.dumps(dict(scope='Local private model and optimizer checkpoints only; raw data not included, no external transfer',archive_sha256=sha(archive),archive_bytes=archive.stat().st_size,files=files,full_archive_readback=True),indent=2)+'\n')
print(archive.stat().st_size,sha(archive),flush=True)
