"""Read-only output gradient diagnostic. Existing exact integer BNN inference;
auto-differentiate scalar predictions ONLY, never model parameters/optimizer.
"""
from pathlib import Path
import sys,json,hashlib
import numpy as np, torch
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'gen17-pipeline-audit-20261225/tools'))
import nnue_train as nt,nnue_export as ex
from rank_objective import rank_loss,game_indices
torch.set_num_threads(1);torch.set_num_interop_threads(1)
P=ROOT/'day25-expansion/fresh80k';pk=P/'RESEARCH-ONLY-E070-pack-80000'
def sha(p):
 with open(p,'rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
assert sha(pk/'manifest.json')=='e5f14c54fea5d9b60267939b05a348a581395e359eb32fc57ffdbe98781e9852'
data=torch.from_numpy(nt.load_split(pk,'train'));d=nt.decode(data,2,1,need_classical=False)
base=ROOT/'gen17-recovery/gen13-c0.bnn';assert sha(base)=='134fc41cd6585f69e22526b54495b3f47343e2b4539fcc48efaaaae1072d2f96'
q=ex.read_btnn(base);pred=[]
for j in range(0,len(data),128):pred.extend(ex.quantised_cp_batch(q,{k:v[j:j+128]for k,v in d.items()}).tolist())
p=torch.tensor(pred,dtype=torch.float64)/400; y=d['score'].double();b=d['bucket'];game=game_indices(data)
rs=[]
for seed in (79,83):
 g=torch.Generator().manual_seed(seed*1000003);perm=torch.randperm(len(data),generator=g)
 for i in range(len(data)//128):
  ix=perm[i*128:(i+1)*128];x=p[ix].clone().requires_grad_(True);z=y[ix];bb=b[ix];gg=game[ix]
  base_loss=(torch.sigmoid(x)-torch.sigmoid(z/400)).square().mean()
  rank=rank_loss(x,z,bb,gg)
  a=torch.autograd.grad(base_loss,x,retain_graph=True)[0];r=torch.autograd.grad(.25*rank,x)[0]
  cos=float(torch.dot(a,r)/(a.norm()*r.norm()).clamp_min(1e-30));sums=[float(r[bb==k].sum())for k in range(8)]
  rs.append((float(r.norm()/a.norm()),cos,max(map(abs,sums)),float(a.abs().mean()),float(r.abs().mean())))
arr=np.array(rs);out={'scope':'Actual integer original Gen13 predictions, fixed E070 train rows; output-logit gradients ONLY, no model gradients/pytorch optimizer/checkpoint changes','batches':len(rs),'seeds':[79,83],'rank_weight':.25,'norm_ratio_rank_to_pointwise_median':float(np.median(arr[:,0])),'ratio_minmax':[float(arr[:,0].min()),float(arr[:,0].max())],'gradient_cosine_median':float(np.median(arr[:,1])),'gradient_cosine_minmax':[float(arr[:,1].min()),float(arr[:,1].max())],'max_rank_bucket_gradient_sum_abs':float(arr[:,2].max()),'pointwise_mean_abs_grad_median':float(np.median(arr[:,3])),'rank_mean_abs_grad_median':float(np.median(arr[:,4]))}
print(json.dumps(out,indent=2))
