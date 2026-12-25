"""Actual tiny synthetic QAT + AdamW runtime, no Blackthink models/data."""
from pathlib import Path
import tempfile,hashlib,json,struct,os,shutil
import torch
from checkpoint_store import Store,StorageError,GIB
from torch_adapter import save_full_state
torch.set_num_threads(1);torch.set_num_interop_threads(1);torch.use_deterministic_algorithms(True)
CFG={"scope":"synthetic only","seed":771,"model":"synthetic 4-8-1 fake-quant STE","steps":4,"optimizer":"AdamW","lr":.003,"wd":.01,"quant_weight_scale":64,"quant_activation_scale":255}
CHECKS=[]
def check(name,x):
 assert x,name;CHECKS.append(name)
def throws(name,fn):
 try:fn()
 except (StorageError,ValueError,OSError)as e:CHECKS.append(name);return str(e)
 else:raise AssertionError(name)
def quant(x,s,lo,hi):
 q=torch.round(x*s).clamp(lo,hi)/s
 return x+(q-x).detach()
class Tiny(torch.nn.Module):
 def __init__(self):
  super().__init__();self.l1=torch.nn.Linear(4,8);self.l2=torch.nn.Linear(8,1)
 def forward(self,x):
  v=torch.nn.functional.linear(x,quant(self.l1.weight,64,-127,127),quant(self.l1.bias,64,-127,127))
  v=quant(v.clamp(0,1),255,0,255)
  return torch.nn.functional.linear(v,quant(self.l2.weight,64,-127,127),quant(self.l2.bias,64,-127,127))
def init():
 torch.manual_seed(CFG["seed"]);m=Tiny();o=torch.optim.AdamW(m.parameters(),lr=CFG["lr"],weight_decay=CFG["wd"]);return m,o
g=torch.Generator().manual_seed(123)
X=torch.rand((16,4),generator=g);Y=torch.randn((16,1),generator=g)
def train(m,o,i):
 j=slice((i%2)*8,(i%2+1)*8);o.zero_grad();loss=torch.nn.functional.mse_loss(m(X[j]),Y[j]);loss.backward();o.step();return float(loss)
def state(m,o,i):return {"model":m.state_dict(),"optimizer":o.state_dict(),"step":i,"config":CFG}
def load(p):
 s=torch.load(p,map_location="cpu",weights_only=True)
 if s["config"]!=CFG or not 1<=s["step"]<=4 or not s["optimizer"]["state"]:raise StorageError("incomplete synthetic state")
 return s
def equal(a,b):
 if isinstance(a,torch.Tensor):return isinstance(b,torch.Tensor)and a.dtype==b.dtype and a.shape==b.shape and torch.equal(a,b)
 if type(a)!=type(b):return False
 if isinstance(a,dict):return a.keys()==b.keys()and all(equal(v,b[k])for k,v in a.items())
 if isinstance(a,(tuple,list)):return len(a)==len(b)and all(equal(x,y)for x,y in zip(a,b))
 return a==b
def signature(x):
 h=hashlib.sha256()
 def walk(v):
  h.update(type(v).__name__.encode()+b"\0")
  if isinstance(v,torch.Tensor):h.update(str(v.dtype).encode()+str(v.shape).encode()+v.detach().contiguous().numpy().tobytes())
  elif isinstance(v,dict):
   for k in sorted(v,key=str):walk(k);walk(v[k])
  elif isinstance(v,(tuple,list)):
   for y in v:walk(y)
  else:h.update(str(v).encode()+b"\0")
 walk(x);return h.hexdigest()
def snapshot(p):return {x.name:hashlib.sha256(x.read_bytes()).hexdigest()for x in p.iterdir()if x.is_file()}
ref,ro=init();rl=[train(ref,ro,i)for i in range(4)];expected=state(ref,ro,4)
with tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parent,prefix="synthetic-torch-")as td:
 p=Path(td)/"run";p.mkdir();free=[shutil.disk_usage(p).free];store=Store(p,Path(td)/"lock",128*1024,(2,),dataforge_active=None,free_bytes=lambda _ :min(free[0],shutil.disk_usage(p).free),export_cap=4096,other_reserved_bytes=4096)
 m,o=init();l=[train(m,o,0)]
 r1=save_full_state(store,state(m,o,1),CFG,lambda x:1<=x<=4)
 l+=[train(m,o,1)];r2=save_full_state(store,state(m,o,2),CFG,lambda x:1<=x<=4)
 rm=save_full_state(store,state(m,o,2),CFG,lambda x:1<=x<=4,slot="milestone-2.pt")
 check("actual torch checkpoint bytes",r2["actual_bytes"]>0 and r2["sha256"]==hashlib.sha256((p/"checkpoint.pt").read_bytes()).hexdigest())
 check("rolling prior actual step1 optimizer",load(p/"checkpoint.prev.pt")["step"]==1)
 check("actual full milestone step2",equal(load(p/"milestone-2.pt"),load(p/"checkpoint.pt")))
 old=snapshot(p);free[0]=2*GIB-1
 err=throws("simulated low-space rejects actual Torch save",lambda:save_full_state(store,state(m,o,2),CFG,lambda x:1<=x<=4))
 check("low-space preserves all actual Torch files",old==snapshot(p));free[0]=shutil.disk_usage(p).free
 # Simulate interruption: discard model/AdamW and restore from actual disk step2.
 del m,o
 selected,s=store.resume(load);check("disk restore step2 selected",selected.name=="checkpoint.pt" and s["step"]==2)
 m,o=init();m.load_state_dict(s["model"]);o.load_state_dict(s["optimizer"])
 check("restored optimizer tensors exact",equal(s,state(m,o,2)))
 for i in range(2,4):l.append(train(m,o,i));rr=save_full_state(store,state(m,o,i+1),CFG,lambda x:1<=x<=4)
 final=state(m,o,4);check("actual uninterrupted vs resumed full exact",equal(expected,final)and equal(expected,load(p/"checkpoint.pt")))
 check("exact losses",l==rl);check("resumed optimizer step count all four",all(float(v["step"])==4 for v in final["optimizer"]["state"].values()))
 check("rolling prev step3",load(p/"checkpoint.prev.pt")["step"]==3)
 # Synthetic immutable quantized bytes; explicitly not Blackthink BNN/format or engine input.
 def export_bytes(s):
  z=bytearray(b"SYNTHETIC-QAT\0")
  for k,v in sorted(s["model"].items()):
   q=torch.round(v*64).clamp(-127,127).to(torch.int8).flatten();z.extend(struct.pack("<I",q.numel()));z.extend(q.numpy().tobytes())
  return bytes(z)
 artifact=export_bytes(final)
 def fixed(p):
  s=load(p)
  if s["step"]!=4 or not equal(s,final):raise StorageError("not fixed final")
 def verify(p):
  if p.read_bytes()!=artifact:raise StorageError("synthetic quantized bytes mismatch")
 old=snapshot(p);throws("actual synthetic export truncated rejected",lambda:store.publish_final(lambda p,f:f.write(b"x"),fixed,verify))
 check("truncated export leaves actual Torch files intact",old==snapshot(p))
 re=store.publish_final(lambda p,f:f.write(export_bytes(load(p))),fixed,verify)
 check("actual tiny quantized export exact",re["actual_bytes"]==len(artifact)and(p/"final-research.bnn").read_bytes()==artifact)
 throws("immutable export prevents later checkpoint",lambda:save_full_state(store,final,CFG,lambda x:1<=x<=4))
 result={"run_id":"DOT-E077-AG01-TORCH-SYNTHETIC-20261225T2003Z","scope":"actual tiny synthetic QAT and AdamW; no Blackthink model/data; simulated low-space and process interruption via destroying in-memory instances; tiny export not BNN format","checks":CHECKS,"passed":len(CHECKS),"total":len(CHECKS),"steps":4,"losses":l,"reference_final_signature":signature(expected),"resumed_final_signature":signature(final),"checkpoint_receipts":[r1,r2,rm,rr],"synthetic_export_bytes":len(artifact),"synthetic_export_sha256":hashlib.sha256(artifact).hexdigest(),"low_space_simulated_error":err,"max_actual_output_bytes":sum(x.stat().st_size for x in p.iterdir()if x.is_file()),"torch_version":torch.__version__}
 print(json.dumps(result,indent=2))
