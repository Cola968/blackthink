"""Post-hoc direct target mapping audit on existing disjoint diagnostic cohorts. No training."""
import json,csv,pathlib,hashlib,numpy as np
P=pathlib.Path(__file__).resolve().parent; B=P.parents[1]
sha=lambda p: hashlib.file_digest(p.open('rb'),'sha256').hexdigest()
D={};inputs={}
for name,folder in [('old','gen17-teacher-strategy-20261225'),('new','gen17-teacher-strategy-confirm-20261225')]:
 root=B/folder; f=root/'FROZEN-COHORT.jsonl'; r=[json.loads(l)for l in f.open()]; stat=P/f'{name}-static.tsv';a=list(csv.DictReader(stat.open(),delimiter='\t'));assert len(a)==len(r) and all(int(t['id'])==i and z['pilot_id']==i for i,(t,z) in enumerate(zip(a,r)))
 inputs[f'{name}_cohort']=sha(f);inputs[f'{name}_static']=sha(stat)
 s=np.array([int(t['gen13'])for t in a]); g=np.array([t.get('stratum','representative') for t in r]);p=np.array([t['phase'] for t in r]);m=np.array([t['pieces'] for t in r]);w=np.ones(len(r));Y={};N={}
 if name=='new':
  f=root/'FROZEN-POPULATION.json';z=json.loads(f.read_text())['population_game_weight'];w=np.array([z[t]/sum(g==t) for t in g])*len(r);inputs['population']=sha(f)
 for k in (40,80,160,400,800):
  f=root/f'RAW-G13-{k}K.jsonl'
  if f.exists():
   q=[json.loads(l) for l in f.open()];assert len(q)==len(r) and all(t['idx']==i for i,t in enumerate(q));Y[k]=np.array([t['cp'] for t in q]);N[k]=np.array([t['nodes']==k*1000 for t in q]);inputs[f'{name}_{k}']=sha(f)
  else:Y[k]=np.array([t['teacher_cp_stm'] for t in r]);N[k]=np.array([t['actual_nodes']==40000 for t in r])
 ids={t['game_id'] for t in r};keys={t['network_symmetry_sha256'] for t in r};assert len(ids)==len(keys)==len(r)
 D[name]=dict(s=s,g=g,p=p,m=m,w=w,y=Y,n=N,ids=ids,keys=keys)
assert not D['old']['ids']&D['new']['ids'] and not D['old']['keys']&D['new']['keys']
# A new diagnostic only: predict start-net static score directly from teacher. Same fixed
# phase shrinkage as earlier forward audit. Mean target regression can regress tails toward zero;
# report sigmoid-target MAE, 90th percentile CP error, and sign discordance to expose that tradeoff.
def X(d,k,model):
 z=d['y'][k]/400.;a=[np.ones(len(z)),z]
 if model=='phase':
  for p in ('endgame','opening'):
   h=(d['p']==p)*1.;a +=[h,h*z]
 if model=='material':
  h=(d['m']-20)/12.;a +=[h,h*z]
 return np.stack(a,1)
def avg(v,w):return float(np.average(v,weights=w))
def quant(v,w,q):
 i=np.argsort(v);return float(v[i][np.searchsorted(np.cumsum(w[i]),q*w.sum())])
def sig(a):return 1/(1+np.exp(-np.clip(a/400.,-60,60)))
def mask(d,k):return d['n'][k]&(abs(d['s'])<29000)&(abs(d['y'][k])<29000)
def fit(d,k,model):
 i=mask(d,k);x=X(d,k,model)[i];y=d['s'][i];w=d['w'][i];w=w/w.mean();lam=np.zeros(x.shape[1]);lam[2:]=50
 return np.linalg.solve((x*w[:,None]).T@x+np.diag(lam),x.T@(w*y))
def ci(v,w,g):
 rng=np.random.default_rng(202612251446);ix=np.concatenate([rng.choice(np.flatnonzero(g==x),(4000,sum(g==x)),replace=True) for x in np.unique(g)],axis=1);return np.quantile((v[ix]*w[ix]).sum(1)/w[ix].sum(1),[.025,.975]).tolist()
report={'scope':'post-hoc direct inverse shrinkage technical diagnosis, not training; same start-net score is similarity proxy, not game strength. Sigmoid scale 400 matches verified pinned own nnue_train.py WDL0 target mapping; reported MAE/MSE is static-target discrepancy, not trained validation loss','training_authorized':False,'inputs_sha256':{**inputs,'pinned_trainer':sha(B/'compute-coordinator-20261225/BT-A-009/pinned-claude/nnue_train.py')},'cohorts':{k:len(v['s'])for k,v in D.items()},'cross_game_overlap':0,'cross_symmetry_overlap':0,'comparisons':{}}
for aa,bb in [('old','new'),('new','old')]:
 a,b=D[aa],D[bb]
 for k in (40,80,160,400,800):
  m=mask(b,k);t=b['s'][m];w=b['w'][m];g=b['g'][m];phase=b['p'][m];q={'fit_n':int(mask(a,k).sum()),'test_n':len(t),'models':{}};base=None
  for model in ('global','phase','material','claude_fixed'):
   if model=='claude_fixed':beta=np.array([-28.5/1.134,400/1.134]);pred=(b['y'][k][m]-28.5)/1.134
   else:beta=fit(a,k,model);pred=X(b,k,model)[m]@beta
   e=abs(pred-t);se=abs(sig(pred)-sig(t));tail=abs(t)>=400;near=abs(t)<100
   if base is None:base=(e,se)
   res={'beta':beta.tolist(),'cp_mae':avg(e,w),'cp_mae_delta_vs_direct_global':avg(e-base[0],w),'cp_delta_ci':ci(e-base[0],w,g),'p90_cp_abs_error':quant(e,w,.90),'generic_sigmoid_target_mae':avg(se,w),'sigmoid_target_mse':avg(se**2,w),'sigmoid_mse_delta_ci':ci(se**2-base[1]**2,w,g),'sigmoid_delta_ci':ci(se-base[1],w,g),'sign_disagreement_all':avg((np.sign(pred)!=np.sign(t)).astype(float),w),'tail_n':int(tail.sum()),'tail_cp_mae':avg(e[tail],w[tail]),'tail_signed_magnitude_bias':avg(np.sign(t[tail])*(pred[tail]-t[tail]),w[tail]),'near_n':int(near.sum()),'near_cp_mae':avg(e[near],w[near]),'phase':{}}
   for p in np.unique(phase):
    z=phase==p;res['phase'][p]={'n':int(z.sum()),'mae':avg(e[z],w[z]),'bias':avg((pred-t)[z],w[z])}
   q['models'][model]=res
  report['comparisons'][f'{aa}_to_{bb}_{k}k']=q
(P/'INVERSE-SHRINKAGE.json').write_text(json.dumps(report,indent=2)+'\n')
for k,v in report['comparisons'].items():print(k, {m:[round(z['cp_mae'],2),[round(x,2)for x in z['cp_delta_ci']],round(z['generic_sigmoid_target_mae'],4),round(z['tail_cp_mae'],2)] for m,z in v['models'].items()})
