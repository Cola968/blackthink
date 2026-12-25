"""E067: actual E066 extra-channel contribution decomposition vs fresh train-only bucket calibration.
No new training labels, no protected tests, no opponent data, no Elo claim.
"""
from pathlib import Path
import numpy as np,json,hashlib,sys,csv,torch,collections
P=Path(__file__).resolve().parent;V=P.parent;B=V.parents[1];F=V.parent/'fresh-pilot';A=V/'active-width';C=V/'real-pilot';sys.path.insert(0,str(V/'tools'));import nnue_train as nt,nnue_export as ex
sha=lambda f:hashlib.file_digest(Path(f).open('rb'),'sha256').hexdigest()
torch.set_num_threads(2)
g=json.load((F/'FRESH-RESEARCH-GATE.json').open());assert sha(F/'FRESH-RESEARCH-GATE.json')=='6f84457a69642d58bf7f2a8abf437f30c608bf2a364a8b971cdbe0c282653bf4' and g['fresh_only'] and not g['global_historical_clearance']
pack=F/g['packs']['20000']['directory'];assert sha(pack/'manifest.json')==g['packs']['20000']['manifest_sha256']
R=json.load((P/'RESULT.json').open());assert sha(P/'RESULT.json')=='1e986baeb7174a6ccc9dd3f1607cb57bbc1a37c0f30e8f0ba4126590c5941895'
R0=json.load((C/'RESULT.json').open());assert sha(C/'RESULT.json')=='c9f5baebc10e1c12b5b1b120ceff53c7329936f7c233de27be7efb0f8c4f95a4'
R1=json.load((A/'RESULT.json').open());assert sha(A/'RESULT.json')=='c1281e28ee3cf76c366263413e6094c232d2cae6558c86756eb2dd424e146a7a'
def model(r,root,seed,H):
 x=next(x for x in r['results']if x['seed']==seed and x['width']==H);f=root/x['bnn'];assert sha(f)==x['bnn_sha256'];return ex.read_btnn(f)
# Full original matched-row order may not equal pack order; verify labels and STM/bucket via pack records exactly.
tr=nt.decode(torch.from_numpy(nt.load_split(pack,'train')),3,1);de=nt.decode(torch.from_numpy(nt.load_split(pack,'validation')),3,1)
rows=[q for q in map(json.loads,(F/'MATCHED-ROWS.jsonl').open())if q['split']=='validation'];assert len(rows)==len(de['score'])==499
# E050 gate pack ordered row IDs recorded; check actual true FEN eval for each row below against BTDATA reference predictions.
ref={}
for i in range(6):
 d=F/'dev-reference'/f'worker{i}';rec=json.load((d/'RECEIPT.json').open());raw=d/'RAW.tsv';assert sha(raw)==rec['raw_sha256']
 for x in csv.DictReader(raw.open(),delimiter='\t'):
  id=int(x['position']);assert id not in ref
  if int(x['actual_nodes'])==200000 and int(x['depth'])>=2 and abs(int(x['score']))<31872:ref[id]=int(x['score'])
assert len(ref)==493
# use exact actual rows order from pack writing: FRESH gate pack order follows matched_rows sorted id per split, verify all scores.
assert all(int(de['score'][i])==max(-1000,min(1000,int(x['label20000']))) for i,x in enumerate(rows))
groups=collections.defaultdict(list);ii=[];yy=[]
for i,x in enumerate(rows):
 if x['id'] in ref:groups[x['game_id']].append(len(ii));ii.append(i);yy.append(ref[x['id']])
assert len(ii)==493 and len(groups)==232
idx=np.array(ii);deep=np.array(yy);game_groups=list(groups.values())
def pred(q,d):
 # bound memory on training data
 vals=[]
 for i in range(0,len(d['score']),128):
  z={k:v[i:i+128]for k,v in d.items()};vals.append(ex.quantised_cp_batch(q,z).numpy())
 return np.concatenate(vals)
def abl(q):
 H=q.hidden;w=q.w1.copy();w[:,512:H]=0;w[:,H+512:]=0
 return ex.QNet(q.w0[:q.nf],q.b0,w,q.b1,scheme=1,arch=3)
def stats(a):
 a=np.asarray(a,dtype='float64');return dict(mean=float(a.mean()),mae=float(np.abs(a).mean()),std=float(a.std()),rms=float(np.mean(a*a)**.5),min=float(a.min()),max=float(a.max()))
def sig(x):return 1/(1+np.exp(-np.asarray(x,dtype='float64')/400))
def mse(a,y):return float(np.square(sig(a)-sig(y)).mean())
def metric(a,y):return dict(mse=mse(a,y),mae=float(np.abs(a-y).mean()))
def ci(a):
 rng=np.random.default_rng(202612251922);v=[]
 for _ in range(2000):
  rnd=rng.integers(0,len(game_groups),len(game_groups));v.append(float(np.mean(a[np.concatenate([game_groups[j]for j in rnd])])))
 return [float(x)for x in np.quantile(v,[.025,.975])]
def fit_bias(base,y,buck):
 offsets={}
 for bucket in range(8):
  sel=buck==bucket
  if np.sum(sel)<20: offsets[bucket]=0;continue
  # predeclared train-only integer cp shift in [-200,+200], regularizer 0.00005*(shift/100)^2.
  cand=np.arange(-200,201);loss=np.mean(np.square(sig(base[sel,None]+cand[None,:])-sig(y[sel,None])),axis=0)+.00005*np.square(cand/100)
  offsets[bucket]=int(cand[np.argmin(loss)])
 return offsets
recs=[];tb=tr['bucket'].numpy();db=de['bucket'].numpy();ty=tr['score'].numpy();dy=de['score'].numpy()
for seed in (79,83):
 q=model(R,P/'RESEARCH-ONLY-E066-runs',seed,768);q0=model(R0,C/'RESEARCH-ONLY-E062-runs',seed,512);q1=model(R1,A/'RESEARCH-ONLY-E065-runs',seed,768);qa=abl(q)
 qs={'H512':q0,'E065':q1,'E066':q,'E066_ablated':qa}
 tp={k:pred(z,tr)for k,z in qs.items()};dp={k:pred(z,de)for k,z in qs.items()}
 # verify pack order by raw true FEN vs model integer reference on entire devval
 assert all(int(dp['H512'][i])==ex.ref_cp_fen(q0,row['true_fen']) for i,row in enumerate(rows))
 ctrain=tp['E066']-tp['E066_ablated'];cdev=dp['E066']-dp['E066_ablated'];old=dp['E066_ablated']-dp['E065']
 # Match mean added-channel output by material bucket on train only; quantify residual signal on dev.
 means={b:float(ctrain[tb==b].mean())if np.any(tb==b)else 0. for b in range(8)}
 cfit=np.array([means[b]for b in db]);center=cdev-cfit
 rtrain=ty-tp['H512'];rdev=dy-dp['H512']
 bfit=fit_bias(tp['H512'],ty,tb);bfit2=fit_bias(tp['E066_ablated'],ty,tb)
 bias_only=dp['H512']+np.array([bfit[b]for b in db]);ab_bias=dp['E066_ablated']+np.array([bfit2[b]for b in db])
 # Pure train-estimated contribution mean applied to ablated prediction.
 approx=dp['E066_ablated']+np.rint(cfit).astype(int)
 preddev={**dp,'H512_trainfit_bias':bias_only,'E066_ablated_trainfit_bias':ab_bias,'E066_bucket_mean_only':approx}
 met={k:dict(fresh20k=metric(x,dy),same_Gen13_200k=metric(x[idx],deep),paired_200k_MAE_delta_vs_H512=float(np.mean(np.abs(x[idx]-deep)-np.abs(dp['H512'][idx]-deep))),paired_200k_ci_vs_H512=ci(np.abs(x[idx]-deep)-np.abs(dp['H512'][idx]-deep))) for k,x in preddev.items()}
 by_bucket={str(b):dict(train_n=int((tb==b).sum()),dev_n=int((db==b).sum()),train_mean_contribution=means[b],dev_contribution=stats(cdev[db==b])if (db==b).any()else None,trainfit_H512_offset=bfit[b],trainfit_ablated_offset=bfit2[b])for b in range(8)}
 corr=float(np.corrcoef(center,rdev)[0,1])if center.std()>0 and rdev.std()>0 else None
 variance=float(np.mean((cdev-cdev.mean())**2));remain=float(np.mean(center**2))
 rec=dict(seed=seed,dev_contribution=stats(cdev),old_channel_effect=stats(old),dev_residual_after_train_bucket_mean=stats(center),bucket_mean_prediction_R2=1-remain/variance if variance>0 else None,centered_contribution_correlation_with_H512_20k_residual=corr,by_bucket=by_bucket,metrics=met,fit_rule='Train-only 3012 fresh rows, 8 material buckets, offsets grid -200..200 cp, >=20 rows, mild penalty .00005*(shift/100)^2; no dev tuning or game result selection.',reference_scope='493 existing fresh dev only Gen13 200k same-engine correlated proxy.')
 recs.append(rec);print('SEED',seed,'common mode',rec['bucket_mean_prediction_R2'],'center',stats(center),'metrics', {k:v['fresh20k']['mse']for k,v in met.items()},flush=True)
(P/'CONTRIBUTION-DIAGNOSIS.json').write_text(json.dumps(dict(scope='Fresh E066 contribution anatomy and train-only calibration comparison; analytic diagnostic, no BNN trained/exported, no Elo, no protected data.',result_sha=sha(P/'RESULT.json'),reference_receipt_sha=sha(F/'dev-reference/REPORT.json'),results=recs,production_gate_approved=False,champion_approved=False),indent=2)+'\n')
