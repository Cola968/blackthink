"""E069 prospective fresh-only Gen13 probability-residual bucket centering.
Not Claude normbig or global affine normalization. Train-only offset to match
original Gen13 expected sigmoid score per material bucket; no raw pack rewrite.
"""
from pathlib import Path
import numpy as np,torch,sys,json,hashlib
P=Path(__file__).resolve().parent;B=P.parents[1];F=P.parent/'fresh-pilot';T=B/'gen17-pipeline-audit-20261225/tools';sys.path.insert(0,str(T));import nnue_train as nt,nnue_export as ex
sha=lambda f:hashlib.file_digest(Path(f).open('rb'),'sha256').hexdigest()
torch.set_num_threads(2)
gf=F/'FRESH-RESEARCH-GATE.json';assert sha(gf)=='6f84457a69642d58bf7f2a8abf437f30c608bf2a364a8b971cdbe0c282653bf4';g=json.load(gf.open());assert g['status']=='FRESH_RESEARCH_ONLY_E050_PASS' and g['fresh_only'] and not g['global_historical_clearance']
pack=F/g['packs']['20000']['directory'];assert sha(pack/'manifest.json')=='c83e5df96b5418b421e5dfb499f5238ba859e5ec4ee328459f595d072e583234'
base=B/'gen17-recovery/gen13-c0.bnn';assert sha(base)=='134fc41cd6585f69e22526b54495b3f47343e2b4539fcc48efaaaae1072d2f96'
init=P.parent/'true20k-pilot-preflight/warmstart-check/start.pt';assert sha(init)=='864a4da005f1c06396519f22e6cbaa62f48cb6e0744cc6c6ab987c6ebc23893a'
q=ex.read_btnn(base)
def read(split):
 arr=nt.load_split(pack,split)
 # Historical trainer sometimes returns ndarray or mmap; this small pack is exact whichever path.
 if not isinstance(arr,np.ndarray):arr=arr.read(0,arr.shape[0])
 records=torch.from_numpy(arr);d=nt.decode(records,2,1,need_classical=False);pred=[]
 for i in range(0,len(records),128):pred.append(ex.quantised_cp_batch(q,{k:v[i:i+128]for k,v in d.items()}).numpy())
 return d['score'].numpy(),d['bucket'].numpy(),np.concatenate(pred)
y,buck,p=read('train');y=y.astype(np.float64);p=p.astype(np.float64);assert len(y)==3012
sig=lambda x:1/(1+np.exp(-np.asarray(x,dtype='float64')/400))
offsets={};stats={}
for b in range(8):
 m=buck==b;n=int(m.sum())
 if n<20:
  offsets[str(b)]=0.;stats[str(b)]=dict(n=n,reason='fewer than20 rows, unchanged');continue
 target=float(sig(p[m]).mean());lo,hi=-300.,300.
 # bounded fail-closed; do not fit outside this range.
 assert float(sig(y[m]-lo).mean())>=target>=float(sig(y[m]-hi).mean()), (b,target)
 for _ in range(60):
  c=(lo+hi)/2
  if float(sig(y[m]-c).mean())>target:lo=c
  else:hi=c
 c=(lo+hi)/2;offsets[str(b)]=c;stats[str(b)]=dict(n=n,original_teacher_mean_prob=float(sig(y[m]).mean()),original_static_mean_prob=target,offset_cp=c,centered_target_mean_prob=float(sig(y[m]-c).mean()),raw_teacher_minus_static_cp=float(np.mean(y[m]-p[m])))
 assert abs(stats[str(b)]['centered_target_mean_prob']-target)<1e-10
rec=dict(scope='Fresh research only, exact original Gen13 static probability anchor per material bucket, train set3012 only, no global affine scaling and not normbig, no dev fitting',owner_fresh_gate=g['owner_authorization'],gate_sha256=sha(gf),pack_manifest_sha256=sha(pack/'manifest.json'),original_gen13_sha256=sha(base),init_checkpoint_sha256=sha(init),offsets_cp=offsets,bucket_stats=stats,fit_rule='For each bucket with>=20 train rows bisection fixed ±300cp to match mean sigmoid((teacher-offset)/400) to exact original Gen13 mean sigmoid(static/400), no slope; fit train only, freeze offsets; unchanged if <20.',unknown_historical_overlap=g['unknown_historical_overlap'],production_gate_approved=False,champion_approved=False)
(P/'TARGET-OFFSETS.json').write_text(json.dumps(rec,indent=2,sort_keys=True)+'\n');print({k:v for k,v in rec.items()if k in ('offsets_cp','bucket_stats')})
