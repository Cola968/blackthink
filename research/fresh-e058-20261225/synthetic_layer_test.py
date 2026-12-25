"""Actual CPU synthetic default bit parity + grouped optimizer resume; no project data or model/weights."""
from pathlib import Path
import hashlib,json,subprocess,sys,torch,time
P=Path(__file__).resolve().parent;B=P.parents[2]
orig=B/'gen17-pipeline-audit-20261225/tools/nnue_train.py';patched=P/'tools/nnue_train.py';pack=B/'day25-expansion/true20k-pilot-preflight/cli-smoke/synthetic-pack'
old=B/'day25-expansion/true20k-pilot-preflight/cli-smoke/synthetic-run'
assert json.load((pack/'manifest.json').open())['synthetic_only']
sha=lambda f:hashlib.file_digest(f.open('rb'),'sha256').hexdigest()
assert sha(orig)=='9124618d4aef50fb2e74b1912df9ebd114775e4d8b9f0b0c3e5777fe6c6e9505'
def equal(a,b):
 if isinstance(a,torch.Tensor):return isinstance(b,torch.Tensor)and torch.equal(a,b)
 if isinstance(a,dict):return isinstance(b,dict)and a.keys()==b.keys()and all(equal(a[k],b[k])for k in a)
 if isinstance(a,(list,tuple)):return len(a)==len(b)and all(equal(x,y)for x,y in zip(a,b))
 return a==b
def run(out,extra):
 cmd=[sys.executable,str(patched),'--pack',str(pack),'--out',str(out),'--arch','2','--bucket-scheme','1','--hidden','512','--epochs','1','--batch','64','--lr','1e-5','--lr-final-ratio','.1','--wdl-lambda','0','--seed','79','--device','cpu','--threads','4','--qat','--save-best','--checkpoint-every','1','--save-every-epoch','--log-every','1']+extra
 for n in (1,2):
  with (P/f'{out.name}-step{n}.log').open('wb')as f:r=subprocess.run(cmd+['--stop-after-steps',str(n)],stdout=f,stderr=subprocess.STDOUT)
  assert r.returncode==0
  z=torch.load(out/'checkpoint.pt',map_location='cpu',weights_only=True);assert z['step']==n
 return z,json.load((out/'config.json').open())
t=time.monotonic();z,c=run(P/'default-synthetic',[]);a=torch.load(old/'checkpoint.pt',map_location='cpu',weights_only=True);assert c==a['config'] and z['config']==a['config'] and equal(z['model'],a['model']) and equal(z['optimizer'],a['optimizer'])
# Only random synthetic prior checkpoint as initial weights. Nondefault actual group state survives resume.
z2,c2=run(P/'grouped-synthetic',['--init-checkpoint',str(old/'checkpoint.pt'),'--output-weight-lr-multiplier','2.0'])
groups=z2['optimizer']['param_groups'];assert c2['output_weight_lr_multiplier']==2.0 and [(len(x['params']),x['bt_output_lr_multiplier'])for x in groups]==[(3,1.0),(1,2.0)]and abs(groups[1]['lr']/groups[0]['lr']-2)<1e-10
for v in z2['model'].values():assert torch.isfinite(v).all()
r=dict(synthetic_only=True,no_project_data=True,no_project_weights=True,default_exact_model_optimizer_config_parity=True,default_steps=2,grouped_steps=2,grouped_checkpoint_resume=True,grouped_layout=[(len(x['params']),x['bt_output_lr_multiplier'])for x in groups],lr_ratio=groups[1]['lr']/groups[0]['lr'],original_train_sha256=sha(orig),patched_train_sha256=sha(patched),default_checkpoint_sha256=sha(P/'default-synthetic/checkpoint.pt'),nondefault_checkpoint_sha256=sha(P/'grouped-synthetic/checkpoint.pt'),wall_s=time.monotonic()-t,production_or_historical_gate_changed=False)
(P/'SYNTHETIC-RECEIPT.json').write_text(json.dumps(r,indent=2)+'\n');print(json.dumps(r,indent=2))
