"""Exploratory equal actual-node budget using already-replayed devval labels; selection rule post hoc, no training or Elo."""
import json,hashlib,pathlib,numpy as np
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
assert all(dct[cap][i]['nodes']==cap for cap in dct for i in idx)
n=len(idx);q=(80000*n-40000*n)//160000
assert n==1250 and q==312
# Charge every scout node and the full independent deep search; no imaginary incremental resume.
actual=40000*n+160000*q;uniform=80000*n;assert abs(actual-uniform)/uniform<=.005
picks=sorted(idx,key=lambda i:(-abs(dct[40000][i]['cp']),co[i]['network_symmetry_sha256']))[:q]
mask=np.array([i in set(picks) for i in idx])
c={cap:np.array([dct[cap][i]['cp'] for i in idx]) for cap in dct}
ref=c[400000];base=c[80000];adapt=np.where(mask,c[160000],c[40000]);err=np.abs(adapt-ref);d=err-np.abs(base-ref)
rng=np.random.default_rng(2026122551);boot=[]
for _ in range(50):
 s=rng.integers(0,n,size=(100,n));boot.extend(d[s].mean(axis=1).tolist())
# Random depth assignment repeated, preserving actual node budget.
random_mae=[]
for _ in range(1000):
 m=np.zeros(n,dtype=bool);m[rng.choice(n,size=q,replace=False)]=True
 random_mae.append(float(np.abs(np.where(m,c[160000],c[40000])-ref).mean()))
y=np.array([co[i]['outcome_stm'] for i in idx]);sig=lambda cp:1/(1+np.exp(-cp/400.0))
r={'status':'TECHNICAL_POST_HOC_DEVVAL_ADAPTIVE_NOT_ELO','training_authorized':False,'source_report_sha256':h(rp),'rows':n,'selected_for_fresh160k':q,'scout_nodes':40000*n,'deeper_actual_nodes':160000*q,'adaptive_total':actual,'uniform80k_total':uniform,'budget_mismatch_fraction':abs(actual-uniform)/uniform,'adaptive_policy':'fresh40k on all, rank abs(40k CP) descending, run independent fresh160k on top312; charge both searches','uniform80k_MAE_cp':float(np.abs(base-ref).mean()),'adaptive_MAE_cp':float(err.mean()),'paired_delta_cp':float(d.mean()),'paired95':np.quantile(boot,[.025,.975]).tolist(),'random_adaptive_MAE_mean':float(np.mean(random_mae)),'random_adaptive_MAE_95_range':np.quantile(random_mae,[.025,.975]).tolist(),'adaptive_brier':float(np.mean((sig(adapt)-y)**2)),'uniform80k_brier':float(np.mean((sig(base)-y)**2)),'selected_indices':picks,'warning':'Rule was suggested after viewing development bins, no independent test. Simulated policy using actual labels/actual nodes, not a measured runtime improvement. Same-engine depth reference correlated, results are descriptive.'}
f=R/'POSTHOC-ADAPTIVE-80K.json';f.write_text(json.dumps(r,indent=2));print(h(f),json.dumps({k:v for k,v in r.items() if k!='selected_indices'}))
