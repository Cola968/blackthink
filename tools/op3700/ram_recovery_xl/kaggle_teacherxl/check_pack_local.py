#!/usr/bin/env python3
import hashlib,sys,os,time,json,multiprocessing as mp
from pathlib import Path
import numpy as np
base=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(base/'teacherxl-frozen-crossjoin-20261231'))
from opus_frozen_crossjoin import digest_rows
pack=Path(sys.argv[1]); expected='8a14ab9a454ebee8d4d6b43c14549efeb34bf7ec1051c80bdc90c9122bbc2b72'; n=52_120_125
ins=[(base/'g4-final-interrupted-delivery-known-20261231/known-all-digests.u64','678e1fe93b6359184d1430ec1bd9bfc61ec57285d0baee45c7fc29229c8ad01c',30402930),*[(base/'teacherxl-quarantine-rate-pilot-20261231'/f'batch{i}-held-digests.u64',s,c) for i,s,c in [(1,'7750a78386cb2d1d8766ac1699f9d55ad979e088014cf298f987d0713e92f30a',3167),(2,'a51da4fe20dfae6524e9a602802106c0770e7e2a1488135340c6c496f9a3cc26',6285),(3,'26cbab17c3370eb9e4eefd048228ddf82b8b28f76b3f89ee79630765c929a1ca',644)]]]
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def sig(p):
 s=p.stat();return s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns
pre={str(p):sig(p) for p in (pack,*[v[0] for v in ins])};assert pre[str(pack)][2]==n*32 and sha(pack)==expected
sets=[]
for p,h,k in ins:
 assert p.is_file() and not p.is_symlink() and sig(p)[2]==k*8 and sha(p)==h
 a=np.memmap(p,dtype='<u8',mode='r');assert np.all(a[1:]>a[:-1]);sets.append(a)
x=np.memmap(pack,dtype=np.uint8,mode='r').reshape(n,32)
def process(pair):
 lo,hi=pair;out={'start':lo,'end':hi,'rows':0,'wdl_non255':0,'gid_nonzero':0,'black_stm':0,'hits':[0]*len(sets),'union_hits':0};start=time.monotonic()
 for i in range(lo,hi,65536):
  raw=x[i:min(i+65536,hi)];d=digest_rows(raw);u=np.zeros(len(d),dtype=np.bool_)
  for j,s in enumerate(sets):
   z=np.searchsorted(s,d);valid=z<len(s);m=np.zeros(len(d),dtype=np.bool_);m[valid]=s[z[valid]]==d[valid];out['hits'][j]+=int(m.sum());u|=m
  out['rows']+=len(raw);out['wdl_non255']+=int(np.count_nonzero(raw[:,26]!=255));out['gid_nonzero']+=int(np.count_nonzero(np.any(raw[:,28:32]!=0,axis=1)));out['black_stm']+=int(np.count_nonzero(raw[:,27]==1));out['union_hits']+=int(u.sum())
 out['seconds']=round(time.monotonic()-start,3);print('BLOCK',json.dumps(out),flush=True);return out
if __name__=='__main__':
 t=time.monotonic();parts=[(i,min(i+2_000_000,n)) for i in range(0,n,2_000_000)]
 with mp.get_context('fork').Pool(4) as p:result=p.map(process,parts)
 assert all(sig(Path(k))==v for k,v in pre.items());assert sha(pack)==expected and all(sha(p)==h for p,h,c in ins);assert sum(q['rows'] for q in result)==n
 r={'status':'NO_OVERLAP_KNOWN_CLOUD_SCOPE' if not any(q['union_hits'] or q['gid_nonzero'] or q['wdl_non255'] for q in result) else 'HOLD','pack_sha256':expected,'rows':n,'scope':'complete known local union plus batch1-3 supplemental; no claim newer Opus-held scope is complete','inputs':[{'name':p.name,'sha256':h,'digests':c} for p,h,c in ins],'holdout_hit_rows':[sum(q['hits'][j] for q in result) for j in range(len(sets))],'union_hit_rows':sum(q['union_hits'] for q in result),'wdl_non255':sum(q['wdl_non255'] for q in result),'gid_nonzero':sum(q['gid_nonzero'] for q in result),'black_stm':sum(q['black_stm'] for q in result),'elapsed_seconds':round(time.monotonic()-t,3),'workers':4}
 print('FINAL',json.dumps(r,sort_keys=True),flush=True);q=Path(sys.argv[2]);assert not q.exists();q.write_text(json.dumps(r,sort_keys=True,indent=2)+'\n');sys.exit(int(r['status']=='HOLD'))
