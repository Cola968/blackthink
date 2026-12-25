"""Actual synthetic training default parity and anchored resume, no project data."""
from pathlib import Path
import sys,hashlib,json,torch,subprocess
P=Path(__file__).resolve().parent;B=P.parents[1];T=B/'gen17-pipeline-audit-20261225/tools';sys.path.insert(0,str(T));import nnue_train as nt
sha=lambda f:hashlib.file_digest(Path(f).open('rb'),'sha256').hexdigest()
torch.set_num_threads(2)
pack=B/'day25-expansion/true20k-pilot-preflight/cli-smoke/synthetic-pack';assert json.load((pack/'manifest.json').open())['synthetic_only']
net=nt.BTNet(512,79,qat=True,arch=2,scheme=1);init=P/'SYNTHETIC-A2-INIT.pt';torch.save({'model':net.state_dict(),'config':{'hidden':512,'arch':'BT-A2','qat':True,'residual':False,'bucket_scheme':1,'synthetic_only':True}},init)
receipt=P/'SYNTHETIC-OFFSETS.json';receipt.write_text(json.dumps(dict(synthetic_only=True,pack_manifest_sha256=sha(pack/'manifest.json'),init_checkpoint_sha256=sha(init),offsets_cp={str(k):30+k*4 for k in range(8)},production_gate_approved=False,champion_approved=False)))
def run(name,trainer,anchor=False,stop=1):
 out=P/name;cmd=[sys.executable,str(trainer),'--pack',str(pack),'--out',str(out),'--arch','2','--bucket-scheme','1','--hidden','512','--epochs','4','--batch','64','--lr','.001','--lr-final-ratio','.1','--wdl-lambda','0','--seed','79','--device','cpu','--threads','2','--qat','--init-checkpoint',str(init),'--checkpoint-every','1','--log-every','1','--stop-after-steps',str(stop)]
 if anchor:cmd+=['--bucket-anchor-receipt',str(receipt)]
 with (P/f'{name}-step{stop}.log').open('wb')as f:r=subprocess.run(cmd,stdout=f,stderr=subprocess.STDOUT);assert r.returncode==0
 return torch.load(out/'checkpoint.pt',map_location='cpu',weights_only=True)
def same(a,b):
 if isinstance(a,torch.Tensor):return isinstance(b,torch.Tensor)and torch.equal(a,b)
 if isinstance(a,dict):return a.keys()==b.keys()and all(same(v,b[k])for k,v in a.items())
 if isinstance(a,(list,tuple)):return type(a)==type(b)and len(a)==len(b)and all(same(x,y)for x,y in zip(a,b))
 return a==b
old=run('original',T/'nnue_train.py');new=run('default',P/'nnue_train_anchor.py');assert same(old,new)
x=run('anchor',P/'nnue_train_anchor.py',True);assert x['config']['bucket_anchor_receipt_sha256']==sha(receipt) and not same(old['model'],x['model'])
r=run('anchor',P/'nnue_train_anchor.py',True,stop=4);u=run('anchor-uninterrupted',P/'nnue_train_anchor.py',True,stop=4);assert same(r,u)
rep=dict(scope='Synthetic-only exact default parity and actual distinct anchored target update; no project data or model',original_sha256=sha(T/'nnue_train.py'),candidate_sha256=sha(P/'nnue_train_anchor.py'),default_model_optimizer_config_step_exact=True,actual_nondefault_different=True,resume4_exact_uninterrupted=True)
(P/'SYNTHETIC-RECEIPT.json').write_text(json.dumps(rep,indent=2)+'\n');print(rep)
