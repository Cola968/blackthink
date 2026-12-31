#!/usr/bin/env python3
import hashlib,sys,json,time,multiprocessing as mp,csv,os
from pathlib import Path
import numpy as np
base=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(base/'teacherxl-frozen-crossjoin-20261231'))
from opus_frozen_crossjoin import digest_rows
pack=Path(sys.argv[1]); dest=Path(sys.argv[2]); n=52_120_125; h='8a14ab9a454ebee8d4d6b43c14549efeb34bf7ec1051c80bdc90c9122bbc2b72'
prior_sha='abd440902c155e38a5c2ace004b6f4988c65fbb36f8ab1f205da8a20b9a9e95c'; prior=Path(__file__).parent/'pack-local-scope-audit.json'
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def sig(p):
 s=p.stat();return s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns
assert sha(prior)==prior_sha and sha(pack)==h and pack.stat().st_size==32*n
j=json.loads(prior.read_text());assert j['rows']==n and j['union_hit_rows']==326 and j['holdout_hit_rows']==[0,6,320,0]
z=base/'teacherxl-quarantine-rate-pilot-20261231'
inputs=[(z/f'batch{i}-held-digests.u64',j['inputs'][i]['sha256'],j['inputs'][i]['digests']) for i in [1,2,3]]
inputs_gids=[(z/'prior-gids-plus-batch1-3.txt','44da884c348d882a621c04bbfc73bed64de104aed2380360468f5315f04ed984')]
# Entire combined GID set must remain protected even if no sanitized row carries a GID.
for p,s in inputs_gids:assert sha(p)==s
pre={str(p):sig(p) for p in (pack,prior,*[v[0] for v in inputs],*[v[0] for v in inputs_gids])};sets=[]
for p,s,c in inputs:
 assert p.is_file() and not p.is_symlink() and p.stat().st_size==8*c and sha(p)==s
 a=np.memmap(p,mode='r',dtype='<u8');assert np.all(a[1:]>a[:-1]);sets.append(a)
x=np.memmap(pack,mode='r',dtype=np.uint8).reshape(n,32)
def segment(pair):
 a,b=pair;out=[]
 for i in range(a,b,65536):
  raw=x[i:min(i+65536,b)];d=digest_rows(raw);mask=np.zeros(len(d),np.uint8)
  for k,s in enumerate(sets):
   z=np.searchsorted(s,d);v=z<len(s);m=np.zeros(len(d),bool);m[v]=s[z[v]]==d[v];mask[m]|=1<<k
  for ix in np.flatnonzero(mask):
   ix=int(ix);row=raw[ix].tobytes();assert row[26]==255 and row[28:]==b'\0'*4
   out.append((i+ix,f'{int(d[ix]):016x}',int(mask[ix]),hashlib.sha256(row).hexdigest()))
 print('BLOCK',a,b,len(out),flush=True);return a,b,out
if __name__=='__main__':
 t=time.monotonic();parts=[(i,min(i+2_000_000,n)) for i in range(0,n,2_000_000)]
 with mp.get_context('fork').Pool(4) as p:result=p.map(segment,parts)
 assert [(a,b) for a,b,o in result]==parts and sum(b-a for a,b,o in result)==n
 found=[item for a,b,o in result for item in o];assert len(found)==326 and len({r[0] for r in found})==326 and found==sorted(found)
 assert [sum(bool(r[2]&(1<<k)) for r in found) for k in range(3)]==[6,320,0]
 assert all(sig(Path(k))==v for k,v in pre.items());assert sha(pack)==h and sha(prior)==prior_sha and all(sha(p)==s for p,s,c in inputs) and all(sha(p)==s for p,s in inputs_gids)
 dest.mkdir(exist_ok=False)
 p=dest/'overlap-326.csv'
 with p.open('x',newline='') as f:
  w=csv.writer(f,lineterminator='\n');w.writerow(['row_index_0based','canonical_u64_hex_numeric','batch_bitmask_1_2_4','raw_btd32_sha256']);w.writerows(found)
 unique=[len({r[1] for r in found if r[2]&(1<<k)}) for k in range(3)]
 receipt={'schema':'BLACKTHINK-REJECTED-REFERENCE-OVERLAP-1','train_pack':{'rows':n,'sha256':h},'prior_scope_audit_sha':prior_sha,'scope':'complete 52,120,125 rows, all three rejected pilot batch digest sets; earlier base main 30,402,930 digests zero overlap established by prior audit','row_count':len(found),'distinct_canonical_digests':len({r[1] for r in found}),'rows_by_batch':[6,320,0],'distinct_digests_by_batch':unique,'csv_sha256':sha(p),'source_batches':[{'batch':i+1,'digest_sha256':s,'digest_count':c,'independent_performance_evidence':'PERMANENTLY_INELIGIBLE','accepted_roots':0} for i,(p,s,c) in enumerate(inputs)],'combined_gid_inventory_sha256':inputs_gids[0][1],'owner_instruction_message_id':'Sentinel_c51f35f1ade081919cce83310b12cf9f','training_release':'HOLD_UNTIL_OPUS_CONFIRMS_TRUE_EXAM_EXCLUSIONS_AND_PRECISION','originals':'immutable; no deletion/relabeling; all rejected source lineages and observed paths remain barred as independent evidence','seconds':round(time.monotonic()-t,3)}
 (dest/'receipt.json').write_text(json.dumps(receipt,sort_keys=True,indent=2)+'\n');print('FINAL',json.dumps(receipt,sort_keys=True),flush=True)
