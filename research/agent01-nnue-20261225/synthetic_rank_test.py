"""Small synthetic actual torch H16 QAT smoke, no private project training."""
import sys,json,time
from pathlib import Path
import torch
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'gen17-pipeline-audit-20261225/tools'))
import nnue_train as nt
from rank_objective import *
torch.set_num_threads(1);torch.set_num_interop_threads(1);torch.use_deterministic_algorithms(True)
# Fabricated features/score/bucket/game IDs, independent of all project data.
g=torch.Generator().manual_seed(151)
n=32
bucket=torch.tensor([i%4 for i in range(n)])
game=torch.tensor([i//2 for i in range(n)])
score=torch.linspace(-900,900,n)
d={'f_stm':torch.randint(0,6144,(n,7),generator=g), 'f_nstm':torch.randint(0,6144,(n,7),generator=g),'bucket':bucket,'score':score,'wdl':torch.full((n,),255)}
net0=nt.BTNet(16,177,qat=True,arch=2,scheme=1);net1=nt.BTNet(16,177,qat=True,arch=2,scheme=1)
assert all(torch.equal(x,y)for x,y in zip(net0.parameters(),net1.parameters()))
out=nt.predict(net0,d);basent=nt.loss_of(net0,d,0)
assert torch.equal(mixed_loss(out,score,bucket,game,0),basent)
# Exact common offset invariance (floating-point tolerance).
x=out.detach().clone().requires_grad_(True);loss=rank_loss(x,score,bucket,game)
offset=torch.tensor([.5,-.4,.2,.9])[bucket]
assert torch.allclose(loss,rank_loss(x+offset,score,bucket,game),atol=1e-8,rtol=0)
loss.backward()
bucket_sums=[float(x.grad[bucket==k].sum())for k in range(4)]
assert max(map(abs,bucket_sums))<1e-7
mask,count=eligible(score,bucket,game);assert torch.equal(mask,mask.T) and not bool(mask.diagonal().any()) and not bool((mask&(game[:,None]==game[None,:])).any())
# Synthetic fail-closed invalid/no-pair input.
failed=[]
for name,fn in [('all_same_game',lambda:rank_loss(x,score,bucket,torch.zeros_like(game))),('bad_score',lambda:rank_loss(x,score+2000,bucket,game)),('bad_weight',lambda:mixed_loss(x,score,bucket,game,.5)),('oversize_batch',lambda:eligible(torch.zeros(257),torch.zeros(257,dtype=torch.long),torch.arange(257)))]:
 try:fn()
 except (ValueError,RuntimeError):failed.append(name)
assert len(failed)==4
# Actual three-step synthetic update, nondefault objective changes parameters.
o0=torch.optim.AdamW(net0.parameters(),lr=3e-4);o1=torch.optim.AdamW(net1.parameters(),lr=3e-4)
for _ in range(3):
 o0.zero_grad();l0=nt.loss_of(net0,d,0);l0.backward();o0.step();net0.clip_()
 o1.zero_grad();l1=mixed_loss(nt.predict(net1,d),score,bucket,game);l1.backward();o1.step();net1.clip_()
assert any(not torch.equal(p0,p1)for p0,p1 in zip(net0.parameters(),net1.parameters()))
# Deterministic independent replay of candidate steps.
net2=nt.BTNet(16,177,qat=True,arch=2,scheme=1);o2=torch.optim.AdamW(net2.parameters(),lr=3e-4)
for _ in range(3):
 o2.zero_grad();l2=mixed_loss(nt.predict(net2,d),score,bucket,game);l2.backward();o2.step();net2.clip_()
assert all(torch.equal(p1,p2)for p1,p2 in zip(net1.parameters(),net2.parameters()))
print(json.dumps({'scope':'SYNTHETIC_ONLY actual H16 A2 QAT, 3 steps each; no project data or model','default_loss_exact':True,'bucket_offset_invariant':True,'rank_bucket_gradient_sums':bucket_sums,'eligible_unordered_pairs':int(mask.sum()//2),'rejects':failed,'candidate_parameter_differences':sum(int((p0!=p1).sum())for p0,p1 in zip(net0.parameters(),net1.parameters())),'candidate_replay_exact':True},indent=2))
