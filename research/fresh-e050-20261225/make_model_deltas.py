"""Lossless compact storage of actual exported BNNs against exact recovered own Gen13. No raw data."""
from pathlib import Path
import json,hashlib,base64,os,subprocess,sys
P=Path(__file__).resolve().parent;B=P.parents[1];R=P/'RESEARCH-ONLY-E050-runs'
sha=lambda f:hashlib.file_digest(f.open('rb'),'sha256').hexdigest()
base=B/'compute-coordinator-20261225/BT-A-018/package/engines/00-REFERENCE-MAX-A2-Gen13/blackthink.bnn';assert sha(base)=='134fc41cd6585f69e22526b54495b3f47343e2b4539fcc48efaaaae1072d2f96'
source=base.read_bytes();r=json.load((R/'RESULT.json').open());out=[]
for x in r['results']:
 p=R/x['bnn'];assert sha(p)==x['bnn_sha256'];data=p.read_bytes();assert len(data)==len(source)
 spans=[];i=0
 while i<len(data):
  if data[i]==source[i]:i+=1;continue
  start=i
  while i<len(data)and data[i]!=source[i]:i+=1
  spans.append(dict(offset=start,bytes_base64=base64.b64encode(data[start:i]).decode()))
 out.append(dict(name=p.name,seed=x['seed'],arm=x['arm'],size_bytes=len(data),bnn_sha256=sha(p),delta_spans=spans,changed_bytes=sum(len(base64.b64decode(v['bytes_base64']))for v in spans),checkpoint_sha256=x['matched_checkpoint_sha256'],matched_steps=x['matched_steps'],research_only=True))
manifest=dict(scope='Actual E050 output BNN lossless delta against already recovered Gen13 exact SHA. Not model approximation; restore byte-for-byte; never Champion/official claim.',base_bnn_sha256=sha(base),models=out,source_result_sha256=sha(R/'RESULT.json'),research_only=True)
(P/'MODEL-DELTAS.json').write_text(json.dumps(manifest,indent=2)+'\n');print([(m['name'],m['changed_bytes'])for m in out])
