"""Existing private E071 checkpoints: read-only virtual QB128 in-memory diagnostic.
No export, training, game, or per-row artifact. Existing official own Python feature decoder.
"""
import os
for v in ('OMP_NUM_THREADS','MKL_NUM_THREADS','OPENBLAS_NUM_THREADS'): os.environ[v]='1'
from pathlib import Path
import sys,json,csv,hashlib
import numpy as np,torch
torch.set_num_threads(1);torch.set_num_interop_threads(1)
P=Path(__file__).resolve().parent; ROOT=P.parents[1]
sys.path.insert(0,str(ROOT/'gen17-pipeline-audit-20261225/tools'))
import nnue_train as nt,nnue_export as ex
F=ROOT/'day25-expansion/fresh80k'
def sha(p):
 with open(p,'rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
pins={}
def pin(p,h):
 assert sha(p)==h,(p,h);pins[str(p.relative_to(ROOT))]=h
pin(ROOT/'gen17-pipeline-audit-20261225/tools/nnue_train.py','9124618d4aef50fb2e74b1912df9ebd114775e4d8b9f0b0c3e5777fe6c6e9505')
pin(ROOT/'gen17-pipeline-audit-20261225/tools/nnue_export.py','67a866f29b597d46b31ee6644d28d1d4f9406b7d2a793845b2fd868f9927dde0')
pin(F/'RESULT.json','267c87adccd73f28c0218a237cf1d9bb145caab1a37c5d627d5117e735f9b4ea')
pin(F/'MATCHED-FRESH80K-ROWS.jsonl','9d4efa6243594dfaedd9f982388a8fce059ff9f314563b75d26a021d2cbf9106')
packs=[F/f'RESEARCH-ONLY-E070-pack-{x}' for x in (20000,80000)]
for pack,h in zip(packs,['ff1d316c32dbf029a8f5d2c823d721be852004b75c2d4a05e07c001717de04f8','d3d523c42de4bda17cf17ad5e1de82f7e5c35b67d3ab73dbbfdb0966e31d17f5']):pin(pack/'validation-000.btd',h)
data,other=[nt.load_split(x,'validation') for x in packs]
assert data.shape==other.shape==(496,32) and np.array_equal(data[:,:24],other[:,:24]) and np.array_equal(data[:,26:],other[:,26:])
d=nt.decode(torch.from_numpy(data),2,1,need_classical=False)
bucket=d['bucket'].numpy();games=data[:,28:32].copy().view('<u4').reshape(-1)
rows=[q for q in map(json.loads,(F/'MATCHED-FRESH80K-ROWS.jsonl').open()) if q['split']=='validation']
assert len(rows)==len(data) and all(q['index']==int(games[i]) for i,q in enumerate(rows))
targets={str(a):nt.decode(torch.from_numpy(x),2,1,need_classical=False)['score'].numpy().astype('int64') for a,x in zip((20000,80000),(data,other))}
assert all(max(-1000,min(1000,q['label'+k]))==int(y[i]) and q['actual'+k]==int(k) for k,y in targets.items() for i,q in enumerate(rows))
targets.update({k+"_raw":np.array([q["label"+k] for q in rows]) for k in ("20000","80000")})
hs=['795bf6a8c0e1610d3df26b50b50ebdb3dd92e964b58d03de0344d33d78576a17','42ebd4e3e2a86d72b27f800da4eaafa0230c0cbe9ab02458d7b606a176b9479f','ebc8e486159e29bda6a70606ac9ad3b1bc43cfb7d04159c194c146b1baf3645c','3c858ddd9dc76ee659cf237f1e8fbc93ffb68f077badd46ddf53240ff95d957d','67971db31582e415c5d973a823f16d505ec71805e35ede04849e38094b88fcd5','c85dee6e22f4d5ad1fc8551b3ecaedeea6320f7b2a72994a95a1b184c833d1a9']
ref={}
for i,h in enumerate(hs):
 p=ROOT/f'day25-expansion/fresh-pilot/dev-reference/worker{i}/RAW.tsv';pin(p,h)
 for r in csv.DictReader(p.open(),delimiter='\t'):
  k=int(r['position']);assert k not in ref
  if int(r['actual_nodes'])==200000 and int(r['depth'])>=2 and abs(int(r['score']))<31872:ref[k]=int(r['score'])
ix=np.array([i for i,q in enumerate(rows) if q['id'] in ref]);assert len(ix)==493
yref=np.array([ref[rows[i]['id']] for i in ix]); allix=np.arange(len(data))
def center(x,b):
 z=x.astype(float)
 for k in np.unique(b):
  m=b==k;z[m]-=z[m].mean()
 return z
def rank(p,y,b,g):
 m=np.triu((b[:,None]==b[None,:])&(g[:,None]!=g[None,:]),1)
 u=(p[:,None]-p[None,:])[m];v=(y[:,None]-y[None,:])[m]
 s,t=np.sign(u),np.sign(v)
 # Pair MSE uses continuous within-bucket differences; tie-aware exact and non-tie accuracy.
 sg=lambda x:1/(1+np.exp(-np.clip(x/400.,-700,700)))
 return {'pairs':int(m.sum()),'sign_agreement':float((s==t).mean()),'target_nontie_sign_agreement':float((s[t!=0]==t[t!=0]).mean()),'pred_ties':int((s==0).sum()),'sigmoid_difference_mse':float(np.mean((sg(u)-sg(v))**2))}
def mer(p,inds,y):
 b=bucket[inds];g=games[inds];a=p[inds];e=a-y
 return {'raw_mae':float(np.abs(e).mean()),'bucket_centered_mae':float(np.abs(center(e,b)).mean()),'signed_error_mean':float(e.mean()),**rank(a,y,b,g)}
def metrics(p):
 return {**{k:mer(p,allix,y) for k,y in targets.items()},'200000':mer(p,ix,yref)}
def delta(a,b):
 z=a-b;r=center(z,bucket)
 return {'changed':int(np.count_nonzero(z)),'positive':int(np.sum(z>0)),'negative':int(np.sum(z<0)),'mean':float(z.mean()),'mean_abs':float(np.abs(z).mean()),'min':int(z.min()),'max':int(z.max()),'bucket_centered_mean_abs':float(np.abs(r).mean()),'residual_rms':float(np.sqrt(np.mean(r*r))),'fraction_squared_effect_bucket_mean':float(1-np.sum(r*r)/np.sum(z.astype(float)**2)) if np.any(z) else None,'buckets':[{'bucket':int(k),'n':int(sum(bucket==k)),'mean':float(z[bucket==k].mean()),'residual_mae':float(np.abs(r[bucket==k]).mean()),'min':int(z[bucket==k].min()),'max':int(z[bucket==k].max())} for k in np.unique(bucket)]}
def features(q):
 # Chunked NumPy int64; exact same decoded own features. Clamp then square.
 out=[]
 for s in range(0,len(data),32):
  a=np.clip(q.b0+q.w0[d['f_stm'][s:s+32].numpy()].sum(1),0,255)
  b=np.clip(q.b0+q.w0[d['f_nstm'][s:s+32].numpy()].sum(1),0,255)
  out.append(np.concatenate([a*a,b*b],axis=1))
 return np.concatenate(out)
def cp(x,w,b,q):
 t=((x*w[bucket]).sum(1)+b[bucket])*400
 return np.clip(np.sign(t)*(np.abs(t)//(255*255*q)),-20000,20000)
def exact(q,x):
 p=cp(x,q.w1,q.b1,64);oracle=ex.quantised_cp_batch(q,d).numpy()
 assert np.array_equal(p,oracle)
 assert np.array_equal(p,cp(x,q.w1*2,q.b1*2,128))
 return p
base=ROOT/'gen17-recovery/gen13-c0.bnn';pin(base,'134fc41cd6585f69e22526b54495b3f47343e2b4539fcc48efaaaae1072d2f96')
q=ex.read_btnn(base);p0=exact(q,features(q));wbase=q.w1.copy();del q
o={'run_id':'DOT-AG06-QB128-VIRTUAL-EVAL-R2','scope':'E070 dev validation, E071 existing Q64-trained models; virtual integer arithmetic no BNN/export/engine changes; 200k own search correlated diagnostic, not Elo; mean centering fitted on same dev rows, not independent generalization','rows':496,'reference_rows':493,'base':metrics(p0),'models':[],'match_depth_comparisons':[],'pins':pins}
pred={}
for r in json.load(open(F/'RESULT.json'))['results']:
 seed,arm=r['seed'],r['arm'];root=F/'RESEARCH-ONLY-E071-runs';bn=root/r['bnn'];ck=root/f'seed{seed}-arm{arm}/trainer/checkpoint.pt'
 pin(bn,r['bnn_sha256']);pin(ck,r['checkpoint_sha256'])
 q=ex.read_btnn(bn);x=features(q);a=exact(q,x)
 c=torch.load(ck,map_location='cpu',weights_only=True);assert c['step']==368;state=c['model']
 z=ex.quantise(state,scheme=1)
 for k in ('w0','b0','w1','b1'):assert np.array_equal(getattr(q,k),getattr(z,k))
 assert np.array_equal(q.w1,wbase)
 w=np.rint(state['w1'].detach().double().numpy()*128).astype('int64')
 b=np.rint(state['b1'].detach().double().numpy()*255**2*128).astype('int64')
 assert np.max(np.abs(w))<=256 and np.max(np.abs(b))<2**31
 v=cp(x,w,b,128);v_weight=cp(x,w,q.b1*2,128)
 # Output-bias-grid contribution separated; first layer held identical for both grids.
 m64,m128=metrics(a),metrics(v)
 rec={'seed':seed,'teacher_nodes':arm,'QB64':m64,'QB128':m128,'QB128_minus_QB64':delta(v,a),'QB128_bias_round_only_effect':delta(v,v_weight),'QB64_minus_Gen13':delta(a,p0),'QB128_minus_Gen13':delta(v,p0),'metric_delta_128_minus64':{k:{j:m128[k][j]-m64[k][j] for j in ('raw_mae','bucket_centered_mae','sign_agreement','target_nontie_sign_agreement','sigmoid_difference_mse')} for k in m64}}
 assert abs(m64['200000']['raw_mae']-r['raw_200k_mae'])<1e-10
 assert abs(m64['200000']['bucket_centered_mae']-r['centered_200k_mae'])<1e-10
 o['models'].append(rec);pred[seed,arm,64]=a;pred[seed,arm,128]=v
 del c,state,z,q,x
for seed in (79,83):
 for grid in (64,128):
  a,b=pred[seed,20000,grid],pred[seed,80000,grid];m,n=metrics(a),metrics(b)
  o['match_depth_comparisons'].append({'seed':seed,'QB':grid,'80k_minus20k_eval':delta(b,a),'metric_delta_80k_minus20k':{k:{j:n[k][j]-m[k][j] for j in ('raw_mae','bucket_centered_mae','sign_agreement','target_nontie_sign_agreement','sigmoid_difference_mse')} for k in m}})
o['status']='PASS_READ_ONLY_DIAGNOSTIC'
(P/'QB128-VIRTUAL-INFERENCE.json').write_text(json.dumps(o,indent=2)+'\n')
print(json.dumps([{'seed':r['seed'],'arm':r['teacher_nodes'],'effect':{k:v for k,v in r['QB128_minus_QB64'].items() if k!='buckets'},'reference_metric_delta':r['metric_delta_128_minus64']['200000']} for r in o['models']],indent=2))
