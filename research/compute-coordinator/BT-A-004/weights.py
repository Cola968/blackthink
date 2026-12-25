import pathlib,hashlib,struct,json,numpy as np
P=pathlib.Path(__file__).resolve().parent;B=P.parents[1]; sha=lambda p: hashlib.file_digest(p.open('rb'),'sha256').hexdigest();files={'gen13':(B/'gen17-recovery/gen13-c0.bnn','134fc41cd6585f69e22526b54495b3f47343e2b4539fcc48efaaaae1072d2f96'),'deep80-s1':(P/'deep80-s1.bnn','41f472945cad25096c271de7c03477673f536efe568b20c58cacc16b99acc4d3'),'deep80-s2':(P/'deep80-s2.bnn','d08ff3f1dbf4091d2e91322450bacbffa9c02df756c59886bf43f1703e8b7946'),'deep20-s1':(P/'deep20-s1.bnn','9a06205d24136a9257c7a8076f134b3f619b4ec0ef5b5e0682ffedb5a22a8e2d')}
def parse(p,h):
 assert sha(p)==h; d=p.read_bytes();assert d[:4]==b'BTNN';header=struct.unpack_from('<11IQ',d,4);assert header==(2,2,2,6144,512,8,1,255,64,400,1,6308896),header;assert hashlib.sha256(d[:56]+d[88:120]+d[128:]).digest()==d[56:88];assert d[120:128]==bytes(8)
 cursor=128;layers={}
 for name,count,typ in [('l0w',6144*512,'<i2'),('l0b',512,'<i2'),('l1w',8*2*512,'<i2'),('l1b',8,'<i4')]:
  a=np.frombuffer(d,dtype=typ,count=count,offset=cursor);cursor+=a.nbytes;layers[name]=a.astype(np.int64)
 assert cursor==len(d)
 return layers,{'sha256':h,'git_blob_sha1':hashlib.sha1(b'blob '+str(len(d)).encode()+b'\0'+d).hexdigest(),'internal_checksum':d[56:88].hex(),'provenance':d[88:120].hex()}
ns={};meta={}
for name,(p,h) in files.items():ns[name],meta[name]=parse(p,h)
assert meta['gen13']['git_blob_sha1']=='e37c8297bebd1432ba22144621fb5e962a498693'
def compare(a,b):
 out={}
 for k in a:
  x=a[k];y=b[k];diff=y-x;ad=np.abs(diff);changed=ad>0
  out[k]={'n':len(x),'changed':int(changed.sum()),'changed_pct':100*float(changed.mean()),'exactly_1_qstep':int((ad==1).sum()),'ge_2_qsteps':int((ad>=2).sum()),'mean_abs_qstep':float(ad.mean()),'max_abs_qstep':int(ad.max()),'rms_delta_qstep':float(np.sqrt(np.mean(diff.astype(float)**2))),'base_range':[int(x.min()),int(x.max())],'candidate_range':[int(y.min()),int(y.max())],'l1_delta_over_base_l1':float(ad.sum()/np.abs(x).sum()) if np.abs(x).sum() else None}
  if k=='l0w':out[k]['king_bucket_changed_pct']=[100*float(t.mean()) for t in changed.reshape(8,-1)];out[k]['hidden_units_with_change']=int(changed.reshape(6144,512).any(axis=0).sum());out[k]['feature_rows_with_change']=int(changed.reshape(6144,512).any(axis=1).sum())
  if k in ('l0b','l1b'):out[k]['signed_delta']=[int(z) for z in diff] if len(diff)<=8 else None
 return out
r={'job_id':'BT-A-004','scope':'actual exported integer weights only, no float optimizer checkpoint reconstructed; QAT plain/quantized discrepancy from previous export reports separate; no Elo or training release','meta':meta,'comparisons':{f'{n}_vs_gen13':compare(ns['gen13'],ns[n]) for n in ('deep20-s1','deep80-s1','deep80-s2')}};r['comparisons']['deep80-s1_vs_deep20-s1']=compare(ns['deep20-s1'],ns['deep80-s1']);r['comparisons']['deep80-s2_vs_deep80-s1']=compare(ns['deep80-s1'],ns['deep80-s2']);(P/'WEIGHTS.json').write_text(json.dumps(r,indent=2,sort_keys=True));print(json.dumps({k:{layer:(v['changed_pct'],v['mean_abs_qstep'],v['max_abs_qstep']) for layer,v in vv.items()} for k,vv in r['comparisons'].items()},indent=2))
