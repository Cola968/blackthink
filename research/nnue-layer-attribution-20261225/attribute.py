"""Read-only causal arithmetic of existing quantized scores, not training, no hybrid BNN written."""
from pathlib import Path
import numpy as np,sys,json,csv,hashlib,itertools,subprocess
P=Path('.').resolve();B=P.parents[1]
sys.path.insert(0,str(B/'gen17-pipeline-audit-20261225'));from grid_delta_audit import read
sha=lambda f:hashlib.file_digest(f.open('rb'),'sha256').hexdigest()
base=B/'gen17-recovery/gen13-c0.bnn';assert sha(base)=='134fc41cd6585f69e22526b54495b3f47343e2b4539fcc48efaaaae1072d2f96'
h,original=read(base.read_bytes());assert h[2:6]==(2,2,6144,512)
A=B/'compute-coordinator-20261225/BT-A-012';C=B/'compute-coordinator-20261225/BT-A-019/raw';S=B/'gen17-teacher-strategy-confirm-20261225'
feature_file=A/'MAX-b500-lr1e5-s1.local.tsv'
fs=list(csv.DictReader(feature_file.open(),delimiter='\t'));rows=[json.loads(l)for l in (S/'FROZEN-COHORT.jsonl').open()]
N=len(fs);assert N==len(rows)==704
assert all(int(z['id'])==i and r['pilot_id']==i and r['split']=='devval' for i,(z,r) in enumerate(zip(fs,rows)))
phase=np.array([r['phase'] for r in rows]);bucket=np.array([int(z['bucket']) for z in fs]);features=[[np.array([int(f)for f in z[k].split(',')]) for k in ('stm_features','nstm_features')] for z in fs]
def accum(net):
 q=np.array([[net['b0'].astype(np.int64)+net['w0'][x].astype(np.int64).sum(axis=0) for x in z]for z in features])
 assert q.min()>=-32768 and q.max()<=32767
 return np.clip(q,0,255)**2
def cp(a,w,b):
 z=(a.reshape(N,1024)*w[bucket].astype(np.int64)).sum(axis=1)+b[bucket].astype(np.int64)
 return np.clip(np.sign(z)*(np.abs(z)*400//(255*255*64)),-20000,20000)
def sigmoid(z):return 1/(1+np.exp(-np.clip(z,-20000,20000)/400))
oa=accum(original);origin=cp(oa,original['w1'],original['b1'])
baseline=list(csv.DictReader((B/'compute-coordinator-20261225/BT-A-007/static.local.tsv').open(),delimiter='\t'))
assert all(v==int(r['gen13']) and bucket[i]==int(r['bucket']) for i,(v,r) in enumerate(zip(origin,baseline))) and len(baseline)==N
targets={};targetmask={}
for n in (40,800):
 f=S/f'RAW-G13-{n}K.jsonl';r=[json.loads(l)for l in f.open()];assert len(r)==N and all(row['idx']==i for i,row in enumerate(r))
 targets[n]=np.array([row['cp'] for row in r]);targetmask[n]=(np.abs(targets[n])<29000)&np.array([row['nodes']==n*1000 for row in r])
valid=targetmask[40]&targetmask[800]
P.joinpath('FIXTURES.tsv').write_text(''.join(r['fen']+'\n' for r in rows))
report=dict(scope='read-only virtual tensor factorization of existing quarantined own networks; repeated technical devval, no training or new network, no objective Elo or independent holdout claim',training_authorized=False,base_sha256=sha(base),feature_receipt_sha256=sha(feature_file),common_exact_nonmate=int(valid.sum()),cohort_sha256=sha(S/'FROZEN-COHORT.jsonl'),arms={})
allraw={}
for f in sorted([*A.glob('b500-lr*.bnn'),*C.glob('norm-s*.bnn')]):
 name=f.stem;hh,net=read(f.read_bytes());assert h==hh
 a=accum(net);ks={}
 for mask in range(8):
  ks[mask]=cp(a if mask&1 else oa,net['w1'] if mask&2 else original['w1'],net['b1'] if mask&4 else original['b1'])
 assert np.array_equal(ks[0],origin)
 # Exact independently executed existing C++ evaluator on same frozen FENs, no hybrid files.
 out=P/f'{name}-actual.tsv';subprocess.run([str(B/'day25-expansion/nnue/static_eval'),str(P/'FIXTURES.tsv'),str(f),str(out)],check=True)
 actual=list(csv.DictReader(out.open(),delimiter='\t'));assert len(actual)==N and all(int(r['gen13'])==v and int(r['bucket'])==bucket[i] for i,(r,v) in enumerate(zip(actual,ks[7])))
 shap=np.zeros((3,N))
 for order in itertools.permutations(range(3)):
  mask=0
  for component in order:
   next_mask=mask|(1<<component);shap[component]+=(ks[next_mask]-ks[mask])/6;mask=next_mask
 assert np.max(np.abs(shap.sum(axis=0)-(ks[7]-ks[0])))<1e-8
 def summarize(sel):
  y=ks[7];absx=np.abs(shap[:,sel]);result=dict(n=int(sel.sum()),total_mae_cp=float(np.mean(abs(y[sel]-origin[sel]))),component_shapley_mean_abs_cp=absx.mean(axis=1).tolist(),component_shapley_mean_signed_cp=shap[:,sel].mean(axis=1).tolist(),component_share_abs=float(0) if not absx.sum() else (absx.sum(axis=1)/absx.sum()).tolist(),mse={})
  for n,t in targets.items():
   m=sel&valid
   if not m.any():continue
   target=sigmoid(t[m]);loss={k:float(np.mean((sigmoid(v[m])-target)**2))for k,v in ks.items()};phi=np.zeros(3)
   for order in itertools.permutations(range(3)):
    mask=0
    for component in order:
     nxt=mask|(1<<component);phi[component]+=(loss[nxt]-loss[mask])/6;mask=nxt
   assert abs(phi.sum()-(loss[7]-loss[0]))<1e-12
   result['mse'][str(n)]=dict(n=int(m.sum()),original=loss[0],candidate=loss[7],delta=loss[7]-loss[0],component_shapley_delta=phi.tolist())
  return result
 report['arms'][name]=dict(net_sha256=sha(f),cpp_receipt_sha256=sha(out),cpp_exact=N,all=summarize(np.ones(N,bool)),phase={k:summarize(phase==k)for k in sorted(set(phase))},bucket={str(k):summarize(bucket==k)for k in sorted(set(bucket))},component_order=['feature_transform','output_weights','output_bias'])
 allraw[name]={'mode_scores':{str(k):v.tolist() for k,v in ks.items()},'cp_shapley':shap.tolist()}
 print(name,report['arms'][name]['all'],flush=True)
(P/'RAW.json').write_text(json.dumps(allraw,separators=(',',':'))+'\n');(P/'REPORT.json').write_text(json.dumps(report,indent=2)+'\n')
