"""Actual synthetic-only test for extra-output projection into null of train mean."""
from pathlib import Path
import sys,hashlib,json,torch,subprocess,numpy as np
P=Path(__file__).resolve().parent;V=P.parent;B=V.parents[1];T=V/'tools';sys.path.insert(0,str(T));import nnue_train as nt
sha=lambda p:hashlib.file_digest(Path(p).open('rb'),'sha256').hexdigest()
torch.set_num_threads(2)
pack=B/'day25-expansion/true20k-pilot-preflight/cli-smoke/synthetic-pack'
assert json.load((pack/'manifest.json').open())['synthetic_only']
old_init=V/'SYNTHETIC-H512-RUN/checkpoint.pt';ck=torch.load(old_init,map_location='cpu',weights_only=True);assert ck['config']['arch']=='BT-A3' and ck['config']['hidden']==512
H=768;s=nt.widen_a3_state(ck['model'],H);rng=np.random.default_rng(202612251923);s['ft.weight'][:6144,512:]=torch.from_numpy(rng.integers(-4,5,(6144,256),dtype=np.int16).astype(np.float32)/nt.QA);s['b0'][512:]=torch.from_numpy(rng.integers(80,177,(256,),dtype=np.int16).astype(np.float32)/nt.QA);assert torch.count_nonzero(s['w1'][:,512:H])==torch.count_nonzero(s['w1'][:,H+512:])==0
init=P/'SYNTHETIC-ACTIVE-H768.pt';torch.save({'model':s,'config':dict(ck['config'],hidden=H,synthetic_only=True)},init)
def run(name,trainer,project=False,stop=1):
 out=P/name;cmd=[sys.executable,str(trainer),'--pack',str(pack),'--out',str(out),'--arch','3','--bucket-scheme','1','--hidden','768','--epochs','4','--batch','64','--lr','.001','--lr-final-ratio','.1','--wdl-lambda','0','--seed','79','--device','cpu','--threads','2','--qat','--init-checkpoint',str(init),'--new-output-lr-multiplier','2','--checkpoint-every','1','--log-every','1','--stop-after-steps',str(stop)]
 if project:cmd+=['--project-new-output']
 with (P/f'{name}-step{stop}.log').open('wb')as f:r=subprocess.run(cmd,stdout=f,stderr=subprocess.STDOUT);assert r.returncode==0
 return torch.load(out/'checkpoint.pt',map_location='cpu',weights_only=True)
def same(a,b):
 if isinstance(a,torch.Tensor):return isinstance(b,torch.Tensor)and torch.equal(a,b)
 if isinstance(a,dict):return a.keys()==b.keys()and all(same(v,b[k])for k,v in a.items())
 if isinstance(a,(list,tuple)):return type(a)==type(b)and len(a)==len(b)and all(same(x,y)for x,y in zip(a,b))
 return a==b
old=run('original',V/'active-width-lr/nnue_train_new_output.py');new=run('default',P/'nnue_train_projected.py');assert same(old,new)
x=run('projection',P/'nnue_train_projected.py',True)
assert x['config']['project_new_output'] is True and x['step']==1
n=old['model']['w1'];w=x['model']['w1'];mask=torch.zeros_like(n,dtype=torch.bool);mask[:,512:H]=True;mask[:,H+512:]=True
assert torch.equal(w[~mask],n[~mask]) and int(torch.count_nonzero(w[mask]))>0
for k in old['model']:
 if k!='w1':assert same(old['model'][k],x['model'][k])
for idx,ost in old['optimizer']['state'].items():
 for k,a in ost.items():
  b=x['optimizer']['state'][idx][k]
  if isinstance(a,torch.Tensor) and a.shape==mask.shape:assert torch.equal(a[~mask],b[~mask])
  else:assert same(a,b)
# independently recompute exact initial quantized train-only mean.
data=torch.from_numpy(nt.load_split(pack,'train'));w0=(torch.round(s['ft.weight'].double()*nt.QA)/nt.QA).float();b0=(torch.round(s['b0'].double()*nt.QA)/nt.QA).float()
center=torch.zeros((8,512),dtype=torch.float64);counts=torch.zeros(8,dtype=torch.int64)
for j in range(0,len(data),128):
 d=nt.decode(data[j:j+128],3,1);a=torch.clamp(torch.nn.functional.embedding_bag(d['f_stm'],w0,None,mode='sum',padding_idx=6144)+b0,0,1).square()[:,512:];b=torch.clamp(torch.nn.functional.embedding_bag(d['f_nstm'],w0,None,mode='sum',padding_idx=6144)+b0,0,1).square()[:,512:];ab=torch.cat((a,b),dim=1).double()
 for k in range(8):
  m=d['bucket']==k;center[k]+=ab[m].sum(0);counts[k]+=m.sum()
center/=counts.clamp(min=1).unsqueeze(1);m=json.load((P/'projection/projection-center.json').open());assert m['sha256']==hashlib.sha256(center.numpy().astype('<f8').tobytes()).hexdigest() and m['counts']==counts.tolist()
def dot(v):
 z=torch.cat((v[:,512:H],v[:,H+512:]),1).double();return (z*center).sum(1)
maxdot=float(dot(w).abs().max());originaldot=float(dot(n).abs().max());assert maxdot<1e-6 and originaldot>1e-3
r=run('projection',P/'nnue_train_projected.py',True,stop=4);u=run('projection-uninterrupted',P/'nnue_train_projected.py',True,stop=4);assert same(r,u);assert float(dot(r['model']['w1']).abs().max())<1e-6
rep=dict(scope='Synthetic-only exact isolated new output projection; no real train/release',original_sha256=sha(V/'active-width-lr/nnue_train_new_output.py'),candidate_sha256=sha(P/'nnue_train_projected.py'),default_model_optimizer_config_step_exact=True,one_step_old_parts_and_old_moments_exact=True,one_step_new_output_nonzero=int(torch.count_nonzero(w[mask])),one_step_projected_dot_abs_max=maxdot,one_step_unprojected_dot_abs_max=originaldot,independent_center_sha256=m['sha256'],resume4_exact_uninterrupted=True)
(P/'SYNTHETIC-RECEIPT.json').write_text(json.dumps(rep,indent=2)+'\n');print(rep)
