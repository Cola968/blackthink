"""CPU trainer runtime and exact Gen13 roundtrip, random synthetic features optimizer smoke (NO project training)."""
from pathlib import Path
import hashlib,sys,json,time,types,torch,numpy as np
P=Path(__file__).resolve().parent;B=P.parents[1]
def sha(p):return hashlib.file_digest(p.open('rb'),'sha256').hexdigest()
tools=B/'gen17-pipeline-audit-20261225/tools'
sys.path[:0]=[str(tools),str(B/'gen17-v10-prep-20261225'),str(B/'gen17-gpu-prep')]
import gen17_warmtrain_v10 as v10,nnue_train as nt,nnue_export as ex
for f,h in v10.SOURCE.items():assert sha(tools/f)==h,(f,sha(tools/f))
assert sha(B/'gen17-gpu-prep/external_paths_receipt_v2.py')==v10.EXTERNAL_TOOL_SHA
torch.set_num_threads(4);torch.set_num_interop_threads(1)
net=B/'compute-coordinator-20261225/BT-A-018/package/engines/00-REFERENCE-MAX-A2-Gen13/blackthink.bnn';assert sha(net)==v10.N13
out=P/'warmstart-check';out.mkdir(exist_ok=True)
t=time.monotonic();pt=v10.init(types.SimpleNamespace(out=out),net,2);assert sha(out/'start-roundtrip.bnn')==sha(net)
# Separate random H512 QAT net and synthetic (not actual input) features. No candidate produced.
g=torch.Generator().manual_seed(797909);m=nt.BTNet(512,79,qat=True,arch=2,scheme=1);opt=torch.optim.AdamW(m.parameters(),lr=1e-5)
a=torch.randint(0,m.nf,(64,30),generator=g);b=torch.randint(0,m.nf,(64,30),generator=g);bk=torch.randint(0,8,(64,),generator=g);tar=torch.rand(64,generator=g)
before=m.w1.detach().clone();start=time.monotonic();opt.zero_grad();pred=m(a,b,bk);loss=((torch.sigmoid(pred)-tar)**2).mean();loss.backward();assert all(p.grad is not None and torch.isfinite(p.grad).all() for p in m.parameters());opt.step();m.clip_();assert not torch.equal(before,m.w1)
tmp=P/'synthetic-smoke-only.pt';torch.save({'model':m.state_dict(),'optimizer':opt.state_dict(),'step':1,'synthetic_only':True},tmp)
check=torch.load(tmp,map_location='cpu',weights_only=True);assert check['synthetic_only'] and check['step']==1 and all(torch.equal(check['model'][k],v)for k,v in m.state_dict().items())
r=dict(torch_version=torch.__version__,cuda=torch.cuda.is_available(),torch_threads=torch.get_num_threads(),v10_source_pins=len(v10.SOURCE),gen13_bnn_sha256=sha(net),roundtrip_bnn_sha256=sha(out/'start-roundtrip.bnn'),start_checkpoint_sha256=sha(pt),synthetic_random_optimizer_step=1,synthetic_only=True,synthetic_loss=float(loss.detach()),synthetic_step_wall_s=time.monotonic()-start,total_wall_s=time.monotonic()-t,synthetic_checkpoint_sha256=sha(tmp),production_training_started=False,training_authorized=False,external_gate_missing=True)
(P/'RUNTIME-RECEIPT.json').write_text(json.dumps(r,indent=2)+'\n');print(json.dumps(r,indent=2))
