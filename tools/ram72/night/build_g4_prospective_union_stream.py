"""Standalone prospective exact sorted-u64 union builder, no gate activation.
Root-only output; --plan-only performs read-only exact count/hash. No historical writes.
"""
import argparse,hashlib,json,os,pathlib,re,shutil,stat,struct
import numpy as np
RESERVE=4*1024**3+1024**2
def req(v,m):
 if not v:raise ValueError(m)
def sha(p):
 with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def pin(actual,expected):
 req(bool(re.fullmatch('[0-9a-f]{64}',expected))and actual==expected,'SHA256 pin mismatch')
def parse(spec,counted=True):
 z=spec.rsplit('::',2 if counted else 1);req(len(z)==(3 if counted else 2),'expected path::sha256'+('::count'if counted else ''))
 p=pathlib.Path(z[0]).resolve();s=z[1];pin(sha(p),s)
 n=int(z[2])if counted else None;req(n is None or n>=1,'count must be positive')
 return p,s,n
def fingerprint(p):
 s=p.stat();req(stat.S_ISREG(s.st_mode),'regular source required')
 return(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns,s.st_nlink)
def ordered(a,count):
 req(a.ndim==1 and a.dtype==np.dtype('<u8')and len(a)==count and count>0,'digest count/width')
 for i in range(0,len(a)-1,1000000):
  z=a[i:min(i+1000001,len(a))];req(bool((z[1:]>z[:-1]).all()),'digest order/duplicate')
 return a
def read_u64(p,h,n):
 pin(sha(p),h);req(p.stat().st_size==8*n,'digest byte count')
 return ordered(np.memmap(p,mode='r',dtype='<u8'),n)
def canonical25(k):
 req(len(k)==25 and k[24]in(0,1),'canonical width/side');occ=int.from_bytes(k[:8],'little');pos=[];z=occ
 while z:
  bit=z&-z;i=len(pos);req(i<32,'piece count');v=(k[8+i//2]>>(4*(i%2)))&15;req(v<12,'piece nibble');pos.append((bit.bit_length()-1,v));z^=bit
 req(sum(v==5 for _,v in pos)==sum(v==11 for _,v in pos)==1,'kings')
 req(all(((k[8+i//2]>>(4*(i%2)))&15)==0 for i in range(len(pos),32)),'spare nibble')
 variants=[]
 for flip,swap in ((0,False),(7,False),(56,True),(63,True)):
  bits=0;a=bytearray(16)
  for i,(sq,v)in enumerate(sorted((s^flip,(t+6)%12 if swap else t)for s,t in pos)):
   bits|=1<<sq;a[i//2]|=v<<(4*(i%2))
  variants.append(struct.pack('<Q16sB',bits,a,k[24]^swap))
 return min(variants)
def hex_digest_lines(lines,n):
 ds=[];previous=None
 for line in lines:
  t=line.rstrip('\r\n');req(bool(re.fullmatch('[0-9a-f]{50}',t)),'invalid hex line')
  k=bytes.fromhex(t);req(canonical25(k)==k,'noncanonical orbit key')
  req(previous is None or previous<k,'hex order/duplicate');previous=k
  ds.append(int.from_bytes(hashlib.sha256(k).digest()[:8],'little'))
 req(len(ds)==n and n>0,'hex exact key count')
 return np.unique(np.asarray(ds,dtype='<u8'))
def read_hex(p,h,n):
 pin(sha(p),h)
 with p.open('rt',encoding='ascii')as f:return hex_digest_lines(f,n)
def member(base,values):
 for i in range(0,len(values),262144):
  x=values[i:i+262144];j=np.searchsorted(base,x);req(bool((j<len(base)).all())and np.array_equal(base[j],x),'inherited source absent in base')
def chunks(arrays,batch=262144):
 """Bounded k-way merge, inclusive common threshold; no full union allocation."""
 req(1<=batch<=1000000 and arrays,'chunk size')
 offsets=[0]*len(arrays);prior=None
 while True:
  active=[i for i,a in enumerate(arrays)if offsets[i]<len(a)]
  if not active:break
  boundary=min(int(arrays[i][min(offsets[i]+batch,len(arrays[i]))-1])for i in active);pieces=[]
  for i in active:
   a=arrays[i];j=int(np.searchsorted(a,np.uint64(boundary),side='right'))
   req(j>=offsets[i],'stream offset regression')
   if j>offsets[i]:pieces.append(a[offsets[i]:j]);offsets[i]=j
  req(bool(pieces),'stream progress');z=np.unique(np.concatenate(pieces)).astype('<u8',copy=False);req(len(z)>0 and (prior is None or int(z[0])>prior)and bool((z[1:]>z[:-1]).all()),'stream global order');prior=int(z[-1])
  yield z
def stream(arrays,batch=262144,target=None):
 h=hashlib.sha256();n=0
 for z in chunks(arrays,batch):
  b=z.tobytes();h.update(b);n+=len(z)
  if target is not None:req(target.write(b)==len(b),'short union write')
 return n,h.hexdigest()
def syncdir(p):
 fd=os.open(str(p),os.O_RDONLY|os.O_DIRECTORY)
 try:os.fsync(fd)
 finally:os.close(fd)
def main():
 ap=argparse.ArgumentParser();ap.add_argument('--root',required=True,type=pathlib.Path);ap.add_argument('--base',required=True,help='path::sha256::count');ap.add_argument('--base-receipt',required=True,help='path::sha256');ap.add_argument('--digest-source',action='append',default=[],help='path::sha256::count, including Tier F');ap.add_argument('--hex-source',action='append',default=[],help='path::sha256::exact canonical key count');ap.add_argument('--out',required=True,type=pathlib.Path);ap.add_argument('--plan-only',action='store_true');ap.add_argument('--chunk-rows',type=int,default=262144);a=ap.parse_args()
 root=a.root.resolve();out=a.out.absolute();req(out==out.resolve()and out.parent==root and not out.exists(),'fresh nested handover output directory required');req(root.is_dir(),'handover root')
 bp,bh,bn=parse(a.base);rp,rh,_=parse(a.base_receipt,False);br=json.loads(rp.read_text())
 req(br.get('status')=='KNOWN_SCOPE_QUARANTINE_ONLY_NO_TRAINING'and br.get('union_sha')==bh and br.get('union_rows')==bn and isinstance(br.get('residual_scope'),str),'base receipt mismatch')
 base=read_u64(bp,bh,bn);arrays=[base];snap={bp:(bh,fingerprint(bp)),rp:(rh,fingerprint(rp))}
 extra={};digests={}
 def register(p,h,n,kind,inherited=False):
  p=p.resolve();req(p not in (bp,rp),'base/receipt cannot be supplemental source')
  store=digests if kind=='u64'else extra;key=str(p)
  info=dict(sha256=h,rows=n,format='uint64-le')if kind=='u64'else dict(sha256=h,unique_exact_keys=n)
  if key in store:req(store[key]==info,'conflicting repeated source');return
  req(key not in(digests if kind!='u64'else extra),'source claimed two formats')
  vals=read_u64(p,h,n)if kind=='u64'else read_hex(p,h,n)
  snap[p]=(h,fingerprint(p));store[key]=info
  if inherited:member(base,vals)
  else:arrays.append(vals)
 for name,x in br.get('extra_orbit_sources',{}).items():register(pathlib.Path(name),x['sha256'],x['unique_exact_keys'],'hex',True)
 for name,x in br.get('digest_sources',{}).items():register(pathlib.Path(name),x['sha256'],x['rows'],'u64',True)
 for spec in a.digest_source:
  p,h,n=parse(spec);register(p,h,n,'u64')
 for spec in a.hex_source:
  p,h,n=parse(spec);register(p,h,n,'hex')
 req(len(arrays)>1,'no new pinned inputs')
 expected_n,expected_h=stream(arrays,a.chunk_rows);req(expected_n>=bn,'union lost base')
 result=dict(status='KNOWN_SCOPE_QUARANTINE_ONLY_NO_TRAINING',source_old_sha=bh,source_old_receipt_sha=rh,source_old_count=bn,union_sha=expected_h,union_rows=expected_n,added=expected_n-bn,extra_orbit_sources=extra,digest_sources=digests,residual_scope=br['residual_scope']+' Additional pinned EVAL_ONLY/Tier F sources included. Historical and future holdout gaps remain; no training release. Whole GID holds remain separate.',expected_bytes=expected_n*8,stream_chunk_rows=a.chunk_rows)
 # Exact first-pass output size, no speculative large allocation or second union copy.
 needed=RESERVE+expected_n*8+1024**2;free=shutil.disk_usage(root).free
 def verify_inputs():
  for p,(h,s)in snap.items():req(fingerprint(p)==s and sha(p)==h,'pinned source changed')
 verify_inputs()
 if a.plan_only:
  print(json.dumps(dict(result,plan_only=True,free_bytes=free,required_free_bytes=needed,reserve_pass=free>=needed),sort_keys=True))
  if free<needed:raise SystemExit(4)
  return
 req(free>=needed and shutil.disk_usage(root).free>=needed,'4GiB+1MiB reserve plus expected output and metadata')
 out.mkdir(mode=0o700);syncdir(out.parent);f=out/'known-all-digests.u64'
 with f.open('xb')as target:
  actual=stream(arrays,a.chunk_rows,target);target.flush();os.fsync(target.fileno())
 req(actual==(expected_n,expected_h)and f.stat().st_size==expected_n*8 and sha(f)==expected_h,'output count/hash')
 # Freeze ONLY this newly generated file. Never chmod any source/old file.
 f.chmod(0o444)
 with f.open('rb')as frozen:os.fsync(frozen.fileno())
 st=f.lstat();req(stat.S_ISREG(st.st_mode)and stat.S_IMODE(st.st_mode)==0o444 and st.st_nlink==1 and st.st_dev==root.stat().st_dev and sha(f)==expected_h,'immutable direct output')
 syncdir(out);verify_inputs();result.update(immutable_mode='0444',single_link=True,output_relative_path=f.relative_to(root).as_posix(),output_inode=st.st_ino,no_duplicate_copy=True)
 with(out/'receipt.json').open('x')as w:json.dump(result,w,sort_keys=True,indent=2);w.write('\n');w.flush();os.fsync(w.fileno())
 syncdir(out);req(shutil.disk_usage(root).free>=RESERVE,'full 4GiB+1MiB reserve after output')
 print(json.dumps(result,sort_keys=True))
if __name__=='__main__':main()
