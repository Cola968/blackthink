"""FINAL-DELIVERY-ONLY standalone streamed known-union builder for a CLEAN terminal legacy. Never a production gate."""
import argparse,collections,hashlib,json,os,pathlib,re,shutil,stat,struct,zipfile
import numpy as np
P0={10000:3050335,20000:1738935};FIRST=206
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
def terminal_contract(state,ts,proof,entries):
 req(state.get('status')=='DEADLINE_COMPLETE'and state.get('controller')=='CLAIMSAFE_V2'and state.get('variant','RAM72_MID_V1')=='RAM72_MID_V1'and state.get('no_active_workers',True)is True,'clean legacy terminal required')
 req(type(state.get('next_wave'))is int and state['next_wave']>FIRST,'terminal wave schema')
 req(isinstance(entries,list)and bool(entries)and [x.get('wave')for x in entries]==list(range(FIRST,state['next_wave'])),'noncontiguous/incomplete frozen wave inventory')
 last=entries[-1]
 req(proof.get('status')=='ROOT_PINNED_MID_CLEAN_TERMINAL_NO_TRAINING'and proof.get('terminal_sha256')==ts and proof.get('next_wave')==state['next_wave']and proof.get('last_verified_wave')==last['wave']and proof.get('last_verified_receipt_sha')==last.get('receipt_sha')and proof.get('controller_exit_verified')is True and proof.get('no_active_workers')is True and proof.get('all_completed_waves_archived')is True,'missing/invalid external root terminal proof')
 req('last_wave'not in state or state['last_wave']==last['wave'],'legacy last wave mismatch');req('receipt_sha256'not in state or state['receipt_sha256']==last['receipt_sha'],'legacy last receipt mismatch')
 for e in entries:req(bool(re.fullmatch('[0-9a-f]{64}',e.get('receipt_sha','')))and isinstance(e.get('archive'),str),'wave index entry')
 t=state.get('totals',{});req(set(t)=={'10000','20000'}and all(type(t[str(b)])is int and t[str(b)]>=P0[b]for b in P0),'terminal budget totals')
 target={str(b):t[str(b)]-P0[b]for b in P0};req(sum(target.values())>0,'empty terminal production')
 return target
def wave_metadata(entry,r,manifest,names):
 req(r.get('schema')=='RAM72_CLAIMSAFE_VERIFIED_V2'and r.get('status')=='VERIFIED_KNOWN_SCOPE_QUARANTINE_ONLY'and r.get('mid_binding',{}).get('variant')=='RAM72_MID_V1','not completed legacy wave')
 req(manifest.get('status')=='ARCHIVED_VERIFIED_MID_QUARANTINE_ONLY'and manifest.get('verified_receipt_sha')==entry['receipt_sha']and manifest.get('wave')==entry['wave']and manifest.get('mid_binding')==r['mid_binding']and manifest.get('gate_sha')==r['gate_sha256']and manifest.get('budget_counts')==r['budgets']and manifest.get('phase_role_counts')==r['counts'],'archive binding')
 fm=manifest['files_sha256'];req(set(names)==set(fm)|{'archive-manifest.json'}and len(names)==len(set(names)),'archive scope')
 req(set(r['counts'])==set(r['files'])and len(r['workers'])==3,'legacy receipt inventory')
 mandatory={'verified/verified.json'}|{'verified/'+n for n in r['files']}
 for i,w in enumerate(r['workers']):
  req(w['path']==f'worker-{i}'and w['budget']==(10000 if i<2 else 20000),'legacy worker inventory')
  mandatory.update(w['path']+'/'+n for n in('receipt.json','all-trajectories.jsonl','attempts.jsonl'));mandatory.add(w['path']+'.log')
 req(mandatory==set(fm)and fm['verified/verified.json']==entry['receipt_sha'],'archive mandatory scope')
 q=collections.Counter()
 for n,x in r['files'].items():
  m=re.fullmatch('QUARANTINE-(train|val)-n(10000|20000)-(mid|end)\\.btd',n);req(m is not None and type(x['rows'])is int and x['rows']>=0 and x['rows']==r['counts'][n]and fm['verified/'+n]==x['sha256'],'wave row proof');q[m.group(2)]+=x['rows']
 req(dict(q)=={k:v for k,v in r['budgets'].items()if v}or dict(+q)=={k:v for k,v in r['budgets'].items()if v},'archive budget conservation')
 return q
def archived_receipt_pin(raw,expected):pin(hashlib.sha256(raw).hexdigest(),expected)
def final_marker():return dict(status='KNOWN_SCOPE_QUARANTINE_ONLY_NO_TRAINING',final_delivery_only=True,final_only_marker='FINAL_ONLY_CLEAN_LEGACY_TERMINAL_NO_RESTART_NO_PRODUCTION_GATE_NO_TRAINING')
def derivative_reserve(new_rows):
 req(type(new_rows)is int and new_rows>0,'terminal rows');return 3*1024**3+max(64*1024**2,new_rows*60)
def required_free(new_rows,union_bytes):
 req(type(union_bytes)is int and union_bytes>0,'union bytes');return derivative_reserve(new_rows)+union_bytes+1024**2
def before_guard(free,new_rows,union_bytes):req(free>=required_free(new_rows,union_bytes),'3GiB+terminal derivative reserve plus expected union bytes and metadata')
def after_guard(free,new_rows):req(free>=derivative_reserve(new_rows),'late 3GiB+terminal derivative reserve failure')
def main():
 ap=argparse.ArgumentParser();ap.add_argument('--root',required=True,type=pathlib.Path);ap.add_argument('--terminal',required=True,help='copied terminal path::sha256');ap.add_argument('--terminal-proof',required=True,help='root external terminal proof path::sha256');ap.add_argument('--wave-index',required=True,help='exact contiguous archive inventory path::sha256');ap.add_argument('--base',required=True,help='path::sha256::count');ap.add_argument('--base-receipt',required=True,help='path::sha256');ap.add_argument('--digest-source',action='append',default=[],help='path::sha256::count, including Tier F');ap.add_argument('--hex-source',action='append',default=[],help='path::sha256::exact canonical key count');ap.add_argument('--out',required=True,type=pathlib.Path);ap.add_argument('--plan-only',action='store_true');ap.add_argument('--chunk-rows',type=int,default=262144);a=ap.parse_args()
 root=a.root.resolve();out=a.out.absolute();req(out==out.resolve()and out.parent==root.parent and not out.exists()and out!=root and not out.is_relative_to(root),'fresh sibling outside H required');req(root.is_dir(),'handover root')
 tp,th,_=parse(a.terminal,False);pp,ph,_=parse(a.terminal_proof,False);ip,ih,_=parse(a.wave_index,False)
 req(tp!=(root/'night-status.json').resolve(),'copied terminal required, not live status')
 state=json.loads(tp.read_text());proof=json.loads(pp.read_text());entries=json.loads(ip.read_text());target=terminal_contract(state,th,proof,entries);new_rows=sum(target.values());snap={f:(h,fingerprint(f))for f,h in((tp,th),(pp,ph),(ip,ih))}
 verified=[];tot=collections.Counter()
 for e in entries:
  folder=root/'runs'/f"wave-{e['wave']:03d}";rp=folder/'verified/verified.json';req(rp.is_file(),'missing verified receipt');pin(sha(rp),e['receipt_sha']);r=json.loads(rp.read_text())
  arc,ah,_=parse(e['archive'],False)
  with zipfile.ZipFile(arc)as z:
   m=json.loads(z.read('archive-manifest.json'));q=wave_metadata(e,r,m,z.namelist());archived_receipt_pin(z.read('verified/verified.json'),e['receipt_sha'])
  tot.update(q);snap[rp]=(e['receipt_sha'],fingerprint(rp));snap[arc]=(ah,fingerprint(arc));verified.append(dict(wave=e['wave'],receipt_sha=e['receipt_sha'],archive_sha=ah,budget_counts=dict(q)))
 req(dict(tot)==target,'terminal archive totals mismatch')
 bp,bh,bn=parse(a.base);rp,rh,_=parse(a.base_receipt,False);br=json.loads(rp.read_text())
 req(br.get('status')=='KNOWN_SCOPE_QUARANTINE_ONLY_NO_TRAINING'and not br.get('final_delivery_only')and br.get('union_sha')==bh and br.get('union_rows')==bn and isinstance(br.get('residual_scope'),str),'base receipt mismatch')
 base=read_u64(bp,bh,bn);arrays=[base];snap.update({bp:(bh,fingerprint(bp)),rp:(rh,fingerprint(rp))});extra={};digests={}
 def register(p,h,n,kind,inherited=False):
  p=p.resolve();req(p not in (bp,rp),'base/receipt cannot be supplemental source');store=digests if kind=='u64'else extra;key=str(p)
  info=dict(sha256=h,rows=n,format='uint64-le')if kind=='u64'else dict(sha256=h,unique_exact_keys=n)
  if key in store:req(store[key]==info,'conflicting repeated source');return
  req(key not in(digests if kind!='u64'else extra),'source claimed two formats')
  vals=read_u64(p,h,n)if kind=='u64'else read_hex(p,h,n);snap[p]=(h,fingerprint(p));store[key]=info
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
 # Deliberately omit prospective residual_scope. V3 and prospective builder require
 # that field; final aggregator only consumes known-scope status, SHA, count and keys.
 result=dict(final_marker(),source_old_sha=bh,source_old_receipt_sha=rh,source_old_count=bn,union_sha=expected_h,union_rows=expected_n,added=expected_n-bn,extra_orbit_sources=extra,digest_sources=digests,final_only_residual_scope=br['residual_scope']+' Additional pinned EVAL_ONLY/Tier F sources included. Final derivative only; no restart, no production gate or training release. Whole GID holds remain separate.',expected_bytes=expected_n*8,stream_chunk_rows=a.chunk_rows,terminal_sha=th,terminal_proof_sha=ph,wave_index_sha=ih,terminal_next_wave=state['next_wave'],terminal_new_rows=new_rows,terminal_new_budget_counts=target,archive_inventory=verified,derivative_reserve_bytes=derivative_reserve(new_rows))
 req('residual_scope'not in result and result['final_delivery_only']is True,'final-only receipt must not be prospective compatible')
 needed=required_free(new_rows,expected_n*8);free=shutil.disk_usage(out.parent).free
 def verify_inputs():
  for p,(h,s)in snap.items():req(fingerprint(p)==s and sha(p)==h,'pinned source changed')
 verify_inputs()
 if a.plan_only:
  print(json.dumps(dict(result,plan_only=True,free_bytes=free,required_free_bytes=needed,reserve_pass=free>=needed),sort_keys=True))
  if free<needed:raise SystemExit(4)
  return
 before_guard(free,new_rows,expected_n*8);before_guard(shutil.disk_usage(out.parent).free,new_rows,expected_n*8)
 out.mkdir(mode=0o700);syncdir(out.parent);f=out/'known-all-digests.u64'
 with f.open('xb')as target_file:
  actual=stream(arrays,a.chunk_rows,target_file);target_file.flush();os.fsync(target_file.fileno())
 req(actual==(expected_n,expected_h)and f.stat().st_size==expected_n*8 and sha(f)==expected_h,'output count/hash')
 f.chmod(0o444)
 with f.open('rb')as frozen:os.fsync(frozen.fileno())
 st=f.lstat();req(stat.S_ISREG(st.st_mode)and stat.S_IMODE(st.st_mode)==0o444 and st.st_nlink==1 and st.st_dev==out.parent.stat().st_dev and sha(f)==expected_h,'immutable final-only output')
 syncdir(out);verify_inputs();after_guard(shutil.disk_usage(out.parent).free,new_rows)
 result.update(immutable_mode='0444',single_link=True,output_path=str(f),output_inode=st.st_ino,no_duplicate_copy=True,required_free_before_bytes=needed)
 pending=out/'receipt.pending'
 with pending.open('x')as w:json.dump(result,w,sort_keys=True,indent=2);w.write('\n');w.flush();os.fsync(w.fileno())
 syncdir(out);after_guard(shutil.disk_usage(out.parent).free,new_rows)
 pending.rename(out/'receipt.json');syncdir(out);after_guard(shutil.disk_usage(out.parent).free,new_rows)
 print(json.dumps(result,sort_keys=True))
if __name__=='__main__':main()
