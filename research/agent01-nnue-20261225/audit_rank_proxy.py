"""Existing actual E071 evaluation rank comparison, no project model trained."""
from pathlib import Path
import sys,json,csv,hashlib,collections
import numpy as np,torch
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'gen17-pipeline-audit-20261225/tools'))
import nnue_train as nt,nnue_export as ex
torch.set_num_threads(1);torch.set_num_interop_threads(1)
P=ROOT/'day25-expansion/fresh80k';pk=P/'RESEARCH-ONLY-E070-pack-20000'
def sha(p):
 with open(p,'rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
r=json.load((P/'RESULT.json').open());assert sha(P/'RESULT.json')=='267c87adccd73f28c0218a237cf1d9bb145caab1a37c5d627d5117e735f9b4ea'
data=nt.load_split(pk,'validation');d=nt.decode(torch.from_numpy(data),2,1,need_classical=False);bucket=d['bucket'].numpy();games=data[:,28:32].copy().view('<u4').reshape(-1);rows=[q for q in map(json.loads,(P/'MATCHED-FRESH80K-ROWS.jsonl').open())if q['split']=='validation']
assert len(rows)==len(data)==496 and all(int(q['index'])==int(games[i])for i,q in enumerate(rows))
ref={}
for i in range(6):
 p=ROOT/f'day25-expansion/fresh-pilot/dev-reference/worker{i}';rec=json.load((p/'RECEIPT.json').open());f=p/'RAW.tsv';assert sha(f)==rec['raw_sha256']
 for z in csv.DictReader(f.open(),delimiter='\t'):
  k=int(z['position']);assert k not in ref
  if int(z['actual_nodes'])==200000 and int(z['depth'])>=2 and abs(int(z['score']))<31872:ref[k]=int(z['score'])
ix=np.array([i for i,q in enumerate(rows)if q['id']in ref]);y=np.array([ref[rows[i]['id']]for i in ix]);assert len(ix)==493;bb=bucket[ix];gg=games[ix];mask=(bb[:,None]==bb[None,:])&(gg[:,None]!=gg[None,:]);cnt=mask.sum(1);ok=cnt>0
sg=lambda a:1/(1+np.exp(-np.clip(a/400.,-700,700)))
target=sg(y[:,None]-y[None,:])
def pred(p,sha0):
 assert sha(p)==sha0;q=ex.read_btnn(p);out=[]
 for j in range(0,len(data),128):out+=ex.quantised_cp_batch(q,{k:v[j:j+128]for k,v in d.items()}).numpy().tolist()
 a=np.array(out)[ix];err=((sg(a[:,None]-a[None,:])-target)**2*mask).sum(1)/np.maximum(cnt,1)
 return a,err
base=ROOT/'gen17-recovery/gen13-c0.bnn';p0,e0=pred(base,'134fc41cd6585f69e22526b54495b3f47343e2b4539fcc48efaaaae1072d2f96')
# Aggregate by GAME on anchor axis; other endpoints reused, so CI omitted (two-way cluster dependence).
def stats(a,e):
 return dict(anchor_balanced_mse=float(e[ok].mean()),delta_vs_original=float((e-e0)[ok].mean()),pair_sign_agree=float((((np.sign(a[:,None]-a[None,:])==np.sign(y[:,None]-y[None,:]))&mask).sum())/mask.sum()))
o={'scope':'actual existing E071 BNNs vs existing correlated 200k dev-only proxy; descriptive pairs reuse positions, no independent inference/Elo/train','rows':493,'unordered_pairs':int(mask.sum()//2),'original_Gen13':stats(p0,e0),'models':[]}
for v in r['results']:
 p=P/'RESEARCH-ONLY-E071-runs'/v['bnn'];a,e=pred(p,v['bnn_sha256']);o['models'].append({'seed':v['seed'],'arm':v['arm'],**stats(a,e)})
print(json.dumps(o,indent=2))
