"""Exploratory target-only WDL mixing vs same-engine deep reference; no NNUE training or selection."""
import pathlib,json,hashlib,numpy as np
P=pathlib.Path(__file__).parent.resolve();D=P/'GEN17-DEEP-TEACHER-10K-QUARANTINE';R=P/'GEN17-DEEP-DEVVAL-REFERENCE-1250-TECHNICAL'
h=lambda f:hashlib.file_digest(f.open('rb'),'sha256').hexdigest()
rp=R/'REPORT.json';assert h(rp)=='08be2fb4bd94ea4e2d5b35b31dc3dbd61057126783ef4e697542017069377204'
report=json.loads(rp.read_text());assert report['common_exact_nonmate_games']==1250 and not report['training_authorized']
orig=json.loads((D/'REPORT.json').read_text())
for n in ('FROZEN-COHORT.jsonl','RAW-40000.jsonl','RAW-160000.jsonl'):assert h(D/n)==orig['files'][n]
for n in (80000,400000):assert h(R/f'RAW-{n}.jsonl')==report['actual_new_telemetry'][str(n)]['sha256']
co=[json.loads(l) for l in (D/'FROZEN-COHORT.jsonl').open()];idx=[x['index'] for x in co if x['split']=='devval']
read=lambda f:{row['idx']:row for row in map(json.loads,f.open())}
dct={40000:read(D/'RAW-40000.jsonl'),80000:read(R/'RAW-80000.jsonl'),160000:read(D/'RAW-160000.jsonl'),400000:read(R/'RAW-400000.jsonl')}
assert len(idx)==1250==len({co[i]['game_id'] for i in idx}) and all(dct[cap][i]['nodes']==cap and abs(dct[cap][i]['cp'])<10000 for cap in dct for i in idx)
wdl=np.array([co[i]['outcome_stm'] for i in idx]);assert np.isin(wdl,[0,.5,1]).all()
sig=lambda cp:1/(1+np.exp(-cp/400.0))
ref=sig(np.array([dct[400000][i]['cp'] for i in idx]))
rng=np.random.default_rng(2026122552);results={}
for cap in (40000,80000,160000):
 p=sig(np.array([dct[cap][i]['cp'] for i in idx]));e0=(p-ref)**2
 for phase in ('all','opening','middlegame','endgame'):
  mask=np.array([phase=='all' or co[i]['phase']==phase for i in idx]);n=mask.sum()
  out={'games':int(n),'teacher_reference_MSE':float(e0[mask].mean()),'wdl_reference_MSE':float(((wdl-ref)**2)[mask].mean()),'lambda':{}}
  for lam in (0.,.025,.05,.1,.2):
   # Same fixed SCALE=400 interpolation as pinned nnue_train.targets, no weights fitted.
   mix=(1-lam)*p+lam*wdl;error=(mix-ref)**2;d=(error-e0)[mask];boot=[]
   if lam:
    for _ in range(50):
     draws=rng.integers(0,n,size=(100,n));boot.extend(d[draws].mean(axis=1).tolist())
   else:boot=[0]
   out['lambda'][str(lam)]={'MSE_to_deeper_teacher':float(error[mask].mean()),'paired_delta':float(d.mean()),'paired95':np.quantile(boot,[.025,.975]).tolist(),'mean_abs_target_shift':float(np.abs(mix-p)[mask].mean()),'direction_disagreement_to_400k':int(np.sum((mix[mask]-.5)*(ref[mask]-.5)<0))}
  results[f'{cap}/{phase}']=out
o={'status':'TECHNICAL_DEVVAL_TARGET_ONLY_NO_TRAIN_OR_ELO','training_authorized':False,'source_report_sha256':h(rp),'source_matched_teacher_sha256':h(D/'REPORT.json'),'scale_cp':400,'rows':len(idx),'one_position_per_game':True,'results':results,'warning':'This reuses prior development rows; fixed illustrative lambdas, no fit or NNUE training. Same-engine 400k reference is correlated and NOT truth. Realized own 2500-node WDL is weak and noisier. Do not select or promote a model from this surrogate.'}
f=R/'WDL-LAMBDA-TARGET-DIAGNOSTIC.json';f.write_text(json.dumps(o,indent=2));print(h(f))
for cap in (40000,80000,160000):
 print(cap,results[f'{cap}/all'])
