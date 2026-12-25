"""Actual patched isolated CLI: default bitwise parity, resume determinism, gate rejections."""
import subprocess,sys,os,json,hashlib
from pathlib import Path
import torch
P=Path(__file__).resolve().parent;ROOT=P.parents[1]
src=ROOT/'gen17-pipeline-audit-20261225/tools/nnue_train.py'
patched=P/'nnue_train_rank.py';pack=ROOT/'day25-expansion/true20k-pilot-preflight/cli-smoke/synthetic-pack'
RUN=P/'cli-verified-final';RUN.mkdir(exist_ok=False)
real=ROOT/'day25-expansion/fresh80k/RESEARCH-ONLY-E070-pack-80000'
torch.set_num_threads(1);torch.set_num_interop_threads(1)
def cmd(file,out,stop,extra=(),pack=pack):
 return [sys.executable,str(file),'--pack',str(pack),'--out',str(RUN/out),'--hidden','16','--arch','2','--bucket-scheme','1','--qat','--wdl-lambda','0','--seed','79','--device','cpu','--threads','1','--batch','64','--epochs','2','--lr','3e-4','--lr-final-ratio','.1','--checkpoint-every','1','--log-every','1','--stop-after-steps',str(stop),*extra]
def run(name,c,ret=0):
 with (RUN/(name+'.log')).open('wb')as f:r=subprocess.run(c,stdout=f,stderr=subprocess.STDOUT,env=os.environ)
 assert (r.returncode==0)==(ret==0),(name,r.returncode)
def load(q):
 return torch.load(RUN/q/'checkpoint.pt',map_location='cpu',weights_only=True)
def same(a,b):
 if isinstance(a,torch.Tensor):return isinstance(b,torch.Tensor) and torch.equal(a,b)
 if isinstance(a,dict):return a.keys()==b.keys() and all(same(v,b[k])for k,v in a.items())
 if isinstance(a,(list,tuple)):return type(a)==type(b)and len(a)==len(b)and all(same(x,y)for x,y in zip(a,b))
 return a==b
run('original',cmd(src,'original',4))
run('default',cmd(patched,'default',4,['--rank-synthetic-only']))
assert same(load('original'),load('default'))
run('candidate-step2',cmd(patched,'candidate',2,['--rank-synthetic-only','--rank-weight','.25']))
run('candidate-resume4',cmd(patched,'candidate',4,['--rank-synthetic-only','--rank-weight','.25']))
run('candidate-full4',cmd(patched,'candidate-full',4,['--rank-synthetic-only','--rank-weight','.25']))
assert same(load('candidate'),load('candidate-full'))
assert not same(load('candidate')['model'],load('original')['model'])
run('no-lease-negative',cmd(patched,'reject-no-lease',1,['--rank-weight','.25'],real),1)
assert not (RUN/'reject-no-lease').exists()
run('real-synthetic-negative',cmd(patched,'reject-real-as-synthetic',1,['--rank-weight','.25','--rank-synthetic-only'],real),1)
assert not (RUN/'reject-real-as-synthetic').exists()
r={'scope':'synthetic H16 CPU1 four steps CLI; no private project training','default_full_state_exact':True,'candidate_resume_full_state_exact':True,'candidate_differs':True,'current_gateless_project_training_rejected_before_output':True,'synthetic_flag_project_pack_rejected_before_output':True,'rank_coverage':json.load((RUN/'candidate/RANK-COVERAGE.json').open())}
print(json.dumps(r,indent=2))
