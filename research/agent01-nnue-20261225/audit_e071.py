import os,sys,json,hashlib,csv,collections
from pathlib import Path
import numpy as np,torch
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'gen17-pipeline-audit-20261225/tools'))
import nnue_train as nt
torch.set_num_threads(1);torch.set_num_interop_threads(1)
P=ROOT/'day25-expansion/fresh80k'; BASE=P/'RESEARCH-ONLY-E070-pack-20000'; ALT=P/'RESEARCH-ONLY-E070-pack-80000'
def sha(p):return hashlib.file_digest(open(p,'rb'),'sha256').hexdigest()
gate=P/'FRESH80K-GATE.json';g=json.load(gate.open()); assert sha(gate)=='f2c741c5085365c2d9d2206b5a3d78cbe5556b629103ca00feddee88bf692d5b' and g['quality_gate'] and not g['global_historical_clearance']
assert sha(P/'RESULT.json')=='267c87adccd73f28c0218a237cf1d9bb145caab1a37c5d627d5117e735f9b4ea'
def decodepack(pack,split):
 a=nt.load_split(pack,split)
 d=nt.decode(torch.from_numpy(a),2,1,need_classical=False)
 return a,d['score'].numpy(),d['bucket'].numpy(),a[:,28:32].copy().view('<u4').reshape(-1)
a,y,b,gid=decodepack(BASE,'train');a2,y2,b2,gid2=decodepack(ALT,'train');assert np.array_equal(a[:,:24],a2[:,:24]) and np.array_equal(a[:,26:],a2[:,26:])
coverage={}
for seed in (79,83):
 total=anchors=single=unord=0;min_peer=999
 for ep in range(16):
  rng=torch.Generator().manual_seed(seed*1000003+ep)
  perm=torch.randperm(len(a),generator=rng).numpy()
  for i in range(len(a)//128):
   ix=perm[i*128:(i+1)*128];q=b[ix];ids=gid[ix];cnt=((q[:,None]==q[None,:])&(ids[:,None]!=ids[None,:])).sum(1)
   anchors+=int((cnt>0).sum());total+=len(ix);single+=int((cnt==0).any());unord+=int(cnt.sum()//2);min_peer=min(min_peer,int(cnt.min()))
 coverage[str(seed)]={'rows':total,'pairable_anchors':anchors,'fraction':anchors/total,'batches_with_unpaired':single,'pairs_unordered':unord,'min_peers':min_peer}
# Read-only actual quantization drift: initial plus final checkpoints, no forward/train.
start=ROOT/'day25-expansion/true20k-pilot-preflight/warmstart-check/start.pt'
assert sha(start)=='864a4da005f1c06396519f22e6cbaa62f48cb6e0744cc6c6ab987c6ebc23893a'
init=torch.load(start,map_location='cpu',weights_only=True)['model']
res=json.load((P/'RESULT.json').open())
drift=[]
for x in res['results']:
 ck=P/'RESEARCH-ONLY-E071-runs'/f"seed{x['seed']}-arm{x['arm']}"/'trainer/checkpoint.pt'
 assert sha(ck)==x['checkpoint_sha256']
 state=torch.load(ck,map_location='cpu',weights_only=True);assert state['step']==368; model=state['model']
 w={}
 for k,s in [('ft.weight',255),('b0',255),('w1',64),('b1',255*255*64)]:
  q0=torch.round(init[k]*s);q1=torch.round(model[k]*s);delta=(model[k]-init[k]).abs()
  w[k]={'float_max_abs_delta':float(delta.max()),'float_mean_abs_delta':float(delta.mean()),'integer_changed':int((q0!=q1).sum()),'elements':q0.numel(),'float_abs_ge_halfgrid':int((delta>=.5/s).sum())}
 drift.append({'seed':x['seed'],'arm':x['arm'],'weight_drift':w})
 # release ck without touching disk
 del state,model
# Existing 200k reference: no new search/no labels moved; pairwise quality diagnostic only.
aa,v20,bv,gv=decodepack(BASE,'validation');aa2,v80,bv2,gv2=decodepack(ALT,'validation');assert np.array_equal(aa[:,:24],aa2[:,:24]) and np.array_equal(aa[:,26:],aa2[:,26:])
rows=[r for r in map(json.loads,(P/'MATCHED-FRESH80K-ROWS.jsonl').open()) if r['split']=='validation']
assert len(rows)==len(v20)==496
assert all(int(x['index'])==int(gv[i]) for i,x in enumerate(rows))
ref={}
for i in range(6):
 p=ROOT/f'day25-expansion/fresh-pilot/dev-reference/worker{i}';r=json.load((p/'RECEIPT.json').open());f=p/'RAW.tsv';assert sha(f)==r['raw_sha256']
 for z in csv.DictReader(f.open(),delimiter='\t'):
  k=int(z['position']);assert k not in ref
  if int(z['actual_nodes'])==200000 and int(z['depth'])>=2 and abs(int(z['score']))<31872:ref[k]=int(z['score'])
ix=np.array([i for i,x in enumerate(rows) if x['id'] in ref]);deep=np.array([ref[rows[i]['id']]for i in ix]);assert len(ix)==493; mask=(bv[ix,None]==bv[ix][None,:])&(gv[ix,None]!=gv[ix][None,:])
sig=lambda x:1/(1+np.exp(-np.clip(x/400,-700,700)))
target=sig(deep[:,None]-deep[None,:]);cnt=mask.sum(1);ok=cnt>0
candidate={}
for name,v in [('20k',v20),('80k',v80)]:
 pred=sig(v[ix,None]-v[ix][None,:]);err=((pred-target)**2*mask).sum(1)/np.maximum(cnt,1)
 sign_agree=((np.sign(v[ix,None]-v[ix][None,:])==np.sign(deep[:,None]-deep[None,:]))&mask)
 candidate[name]={'anchor_balanced_pair_probability_mse':float(err[ok].mean()),'raw_pair_sign_agreement':float(sign_agree.sum()/mask.sum())}
out={'scope':'read-only actual E071 checkpoint drift and existing fresh dev 200k proxy; pair results descriptive, not independent pair inference; no project training','gate_sha':sha(gate),'result_sha':sha(P/'RESULT.json'),'pair_coverage':coverage,'drift':drift,'existing_dev_pair_proxy':{'rows':len(ix),'cross_game_same_bucket_pairs':int(mask.sum()//2),'anchor_balanced':candidate}}
print(json.dumps(out,indent=2))
