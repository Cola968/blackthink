"""Actual synthetic-only test of added-output-column learning-rate multiplier.
No project BNN, no project data, no training release. Confirm default exact parity,
1-step old parts and all optimizer moments equal, new columns exact scaled AdamW
update, and exact checkpoint resume with 2x.
"""
from pathlib import Path
import sys,hashlib,json,torch,subprocess
P=Path(__file__).resolve().parent;V=P.parent;B=V.parents[1];T=V/'tools'
sha=lambda p:hashlib.file_digest(Path(p).open('rb'),'sha256').hexdigest()
torch.set_num_threads(2)
pack=B/'day25-expansion/true20k-pilot-preflight/cli-smoke/synthetic-pack'
assert json.load((pack/'manifest.json').open())['synthetic_only']
init=V/'SYNTHETIC-H512-RUN/checkpoint.pt';ck=torch.load(init,map_location='cpu',weights_only=True);assert ck['config']['arch']=='BT-A3' and ck['config']['hidden']==512
def run(name,trainer,mul=None,stop=1):
 out=P/name;cmd=[sys.executable,str(trainer),'--pack',str(pack),'--out',str(out),'--arch','3','--bucket-scheme','1','--hidden','768','--epochs','4','--batch','64','--lr','.001','--lr-final-ratio','.1','--wdl-lambda','0','--seed','79','--device','cpu','--threads','2','--qat','--init-checkpoint',str(init),'--widen-init','--checkpoint-every','1','--log-every','1','--stop-after-steps',str(stop)]
 if mul is not None:cmd+=['--new-output-lr-multiplier',str(mul)]
 with (P/f'{name}-step{stop}.log').open('wb')as f:r=subprocess.run(cmd,stdout=f,stderr=subprocess.STDOUT);assert r.returncode==0
 return torch.load(out/'checkpoint.pt',map_location='cpu',weights_only=True)
def same(a,b):
 if isinstance(a,torch.Tensor):return isinstance(b,torch.Tensor)and torch.equal(a,b)
 if isinstance(a,dict):return a.keys()==b.keys()and all(same(v,b[k])for k,v in a.items())
 if isinstance(a,(list,tuple)):return type(a)==type(b)and len(a)==len(b)and all(same(x,y)for x,y in zip(a,b))
 return a==b
old=run('original',T/'nnue_train.py');new=run('default',P/'nnue_train_new_output.py',1)
assert same(old,new)
x=run('new2x',P/'nnue_train_new_output.py',2)
assert x['config']['new_output_lr_multiplier']==2 and x['step']==1
n=old['model']['w1'];w=x['model']['w1'];H=768
mask=torch.zeros_like(n,dtype=torch.bool);mask[:,512:H]=True;mask[:,H+512:]=True
assert torch.equal(w[~mask],n[~mask]) and torch.equal(w[mask],2*n[mask]) and int(torch.count_nonzero(n[mask]))>0
for k in old['model']:
 if k!='w1':assert same(old['model'][k],x['model'][k])
assert same(old['optimizer'],x['optimizer'])
r=run('new2x',P/'nnue_train_new_output.py',2,stop=4);u=run('new2x-uninterrupted',P/'nnue_train_new_output.py',2,stop=4);assert same(r,u)
rep=dict(scope='Synthetic-only exact isolated post-Adam extra output update test; no real train/release',original_sha256=sha(T/'nnue_train.py'),candidate_sha256=sha(P/'nnue_train_new_output.py'),default_model_optimizer_config_step_exact=True,one_step_old_parts_and_moments_exact=True,one_step_new_output_exact_2x=True,one_step_new_output_nonzero=int(torch.count_nonzero(n[mask])),resume4_exact_uninterrupted=True)
(P/'SYNTHETIC-RECEIPT.json').write_text(json.dumps(rep,indent=2)+'\n');print(rep)
