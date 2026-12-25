"""Derive a newer training/schedule wrapper; original V9 gate remains AST-identical."""
from pathlib import Path
import hashlib
P=Path(__file__).resolve().parent;V=P.parent/'gen17-gpu-prep';src=V/'gen17_warmtrain_v9.py';sha=lambda p: hashlib.file_digest(p.open('rb'),'sha256').hexdigest();assert sha(src)=='ca313058199d5706a2d0bd582bac9ca22b97376bf73f9ebab885a067eec1195d'
s=src.read_text()
def replace(old,new):
 global s
 assert s.count(old)==1,old;s=s.replace(old,new)
replace('def milestones(steps_per_epoch,epochs):\n need(steps_per_epoch>=8 and epochs==1,\'first screen limited to one epoch\')\n return sorted({max(1,(steps_per_epoch+3)//4),max(1,(steps_per_epoch+1)//2),steps_per_epoch})','''def checkpoint_plan(steps_per_epoch,epochs):
 need(steps_per_epoch>=8 and epochs in (1,2,4,8),'bounded schedule')
 # The last five predeclared evenly spaced targets (integer rounding by <1 step).
 # Extra half and whole epochs provide 0.5/1/2/4/8 comparison points.
 total=steps_per_epoch*epochs
 average5=[(total*i+4)//5 for i in range(1,6)]
 need(len(set(average5))==5 and average5[-1]==total,'distinct averaging checkpoints')
 targets=sorted(set(average5+[(steps_per_epoch+1)//2]+[steps_per_epoch*i for i in (1,2,4,8) if i<=epochs]))
 return {'targets':targets,'avg3':average5[-3:],'avg5':average5,'total':total,'design':'same-run predeclared checkpoints, no averaging cross seeds/restarts; missing early-stop members skip average'}

def milestones(steps_per_epoch,epochs):
 return checkpoint_plan(steps_per_epoch,epochs)['targets']

def averaged_weights(states,expected_config,steps,torch):
 need(len(states)==len(steps) and len(steps) in (3,5) and steps==sorted(set(steps)),'invalid average members')
 keys={'ft.weight','b0','w1','b1'}
 need(all(s.get('config')==expected_config and s.get('step')==i and set(s.get('model',{}))==keys for s,i in zip(states,steps)),'incompatible checkpoint config, step or architecture')
 model={}
 for k in sorted(keys):
  t0=states[0]['model'][k];need(t0.dtype==torch.float32 and t0.device.type=='cpu','unexpected checkpoint dtype/device')
  acc=torch.zeros_like(t0,dtype=torch.float64)
  for s in states:
   t=s['model'][k];need(t.shape==t0.shape and t.dtype==t0.dtype and t.device.type=='cpu' and bool(torch.isfinite(t).all()),'invalid checkpoint tensor')
   acc.add_(t.to(torch.float64))
  avg=(acc/len(states)).to(t0.dtype);need(bool(torch.isfinite(avg).all()),'nonfinite average')
  model[k]=avg
 return {'model':model,'step':steps[-1],'config':expected_config,'averaged_steps':steps,'research_only':True,'optimizer_resume_allowed':False}

def save_averages(run,achieved,plan,torch):
 # Gate and training completion validated before invocation; never average unapproved data/outputs.
 cfg=read(run/'config.json'); members={x['step']:x for x in achieved};result=[]
 for name in ('avg3','avg5'):
  steps=plan[name]
  if any(k not in members for k in steps):
   result.append({'name':name,'status':'SKIPPED_MISSING_PREDECLARED_MEMBER','required_steps':steps});continue
  sources=[members[k] for k in steps];paths=[run/x['file'] for x in sources]
  need(all(sha(f)==x['sha256'] for f,x in zip(paths,sources)),'milestone content changed')
  dest=run/(name+'.pt');need(not dest.exists(),'fresh average destination required')
  weights=averaged_weights([torch.load(f,map_location='cpu',weights_only=True) for f in paths],cfg,steps,torch)
  tmp=dest.with_suffix('.tmp');need(not tmp.exists(),'stale average temporary');torch.save(weights,tmp)
  restored=torch.load(tmp,map_location='cpu',weights_only=True);need(restored['config']==cfg and restored['averaged_steps']==steps and all(torch.equal(restored['model'][k],v) for k,v in weights['model'].items()) and 'optimizer' not in restored,'average readback mismatch');os.replace(tmp,dest)
  result.append({'name':name,'status':'AVG_CREATED_NOT_Q3_VALIDATED','file':dest.name,'sha256':sha(dest),'source_members':sources,'required_steps':steps,'optimizer_resume_allowed':False})
 return result''')
replace("total=steps_per_epoch*z.epochs;need(z.epochs==1,'first screen limited to one epoch');warmup=", "total=steps_per_epoch*z.epochs;plan=checkpoint_plan(steps_per_epoch,z.epochs);warmup=")
replace("stages=milestones(steps_per_epoch,z.epochs);cmd+=", "stages=plan['targets'];cmd+=")
replace("'milestones':stages,'matched_seed'", "'milestones':stages,'averaging_plan':plan,'matched_seed'")
replace("names=[x['file'] for x in achieved]+['best.pt','checkpoint.pt'] + (['ema-last.pt'] if z.ema else [])", "averages=save_averages(run,achieved,plan,torch);write(z.out/'AVERAGING.json',{'research_only':True,'plan':plan,'averages':averages});names=[x['file'] for x in achieved]+['best.pt','checkpoint.pt']+(['ema-last.pt'] if z.ema else [])+[x['file'] for x in averages if x['status']=='AVG_CREATED_NOT_Q3_VALIDATED']")
replace("choices=(1,),default=1);a.add_argument('--batch'", "choices=(1,2,4,8),default=1);a.add_argument('--batch'")
replace("choices=(0.,.2),default=0.);a.add_argument('--lr'", "choices=(0.,.025,.05),default=0.);a.add_argument('--lr'")
replace("choices=(3e-5,2e-5,1e-5));a.add_argument('--warmup'", "choices=(1e-5,2e-5,3e-5,5e-5));a.add_argument('--warmup'")
replace("choices=(0.,.99),default=0.);a.add_argument('--early-stop-patience'", "choices=(0.,.95,.99,.999),default=0.);a.add_argument('--early-stop-patience'")
# At each invocation verify config and previous checkpoint are the genuine exact initialized run state and same schedule.
replace("ck=torch.load(run/'checkpoint.pt',map_location='cpu',weights_only=True);step=ck['step'];need(","ck=torch.load(run/'checkpoint.pt',map_location='cpu',weights_only=True);need(ck.get('config')==read(run/'config.json'),'resume config drift');step=ck['step'];need(")
# Make explicit that a long schedule is not the previous one-epoch schedule extended in place; fresh output only.
(P/'gen17_warmtrain_v10.py').write_text(s)
print('V10',sha(P/'gen17_warmtrain_v10.py'))
