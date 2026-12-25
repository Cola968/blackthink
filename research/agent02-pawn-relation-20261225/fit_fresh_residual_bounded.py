#!/usr/bin/env python3
"""Small isolated residual head, exact E070 fresh scope; no engine integration/data export."""
from pathlib import Path
import collections,csv,hashlib,json,math,subprocess,sys
import numpy as np
import torch,chess
from oracle import extract,score
P=Path(__file__).resolve().parent
B=P.parents[1]; F=P.parent/'fresh80k'; P0=P.parent/'fresh-pilot'; T=B/'gen17-pipeline-audit-20261225/tools'
sys.path.insert(0,str(T))
import nnue_train as nt, nnue_export as ex, nnue_pack as pk
sha=lambda f:hashlib.file_digest(Path(f).open('rb'),'sha256').hexdigest()
torch.set_num_threads(1);torch.set_num_interop_threads(1)
PLAN=P/'RESIDUAL-BOUNDED-PLAN.json'; assert sha(PLAN)=='ec0c843872ae6fe570a571c62759fe116d8874f5547d09826261bd3e4386b518'
G=F/'FRESH80K-GATE.json';assert sha(G)=='f2c741c5085365c2d9d2206b5a3d78cbe5556b629103ca00feddee88bf692d5b';g=json.load(G.open())
assert g['status']=='FRESH_ONLY_E070_MATCHED_LABEL_GATE_PASS' and g['quality_gate'] and g['matched_rows']=={'train':2987,'validation':496}
assert not any(g[k] for k in ('global_historical_clearance','v10_research_gate_passed','production_gate_approved','champion_approved'))
S=F/'MATCHED-FRESH80K-ROWS.jsonl';assert sha(S)==g['matched_sha256']
oldgate=P0/'FRESH-RESEARCH-GATE.json';assert sha(oldgate)==g['source_gate_sha256']=='6f84457a69642d58bf7f2a8abf437f30c608bf2a364a8b971cdbe0c282653bf4'
old=json.load(oldgate.open());assert g['unknown_historical_overlap']==old['unknown_historical_overlap'] and len(g['unknown_historical_overlap'])==4 and old['isolated_research_training_authorized']
orig=B/'gen17-recovery/gen13-c0.bnn';assert sha(orig)=='134fc41cd6585f69e22526b54495b3f47343e2b4539fcc48efaaaae1072d2f96'
q=ex.read_btnn(orig)
rows=list(map(json.loads,S.open()));assert len(rows)==3483 and len({r['canonical_sha256']for r in rows})==3483
splitrows={s:[r for r in rows if r['split']==s] for s in ('train','validation')}
assert not {r['game_id']for r in splitrows['train']}&{r['game_id']for r in splitrows['validation']}
packs={}
for arm in (20000,80000):
 m=g['packs'][str(arm)];p=F/m['directory'];assert sha(p/'manifest.json')==m['manifest_sha256'] and pk.verify_pack(p)['rows']==g['matched_rows'];packs[arm]=p
assert g['packs']['20000']['ordered_ids']==g['packs']['80000']['ordered_ids']
for split in splitrows:
 a=(packs[20000]/f'{split}-000.btd').read_bytes();b=(packs[80000]/f'{split}-000.btd').read_bytes()
 assert len(a)==len(b)==32*len(splitrows[split]) and all(a[i:i+24]==b[i:i+24] and a[i+26:i+32]==b[i+26:i+32] for i in range(0,len(a),32))
def decode_pack(p,split):
 a=nt.load_split(p,split)
 if not isinstance(a,np.ndarray):a=a.read(0,a.shape[0])
 return nt.decode(torch.from_numpy(a),2,1,need_classical=False)
def data(split):
 rr=splitrows[split];boards=[chess.Board(r['true_fen']) for r in rr];assert all(b.is_valid()for b in boards)
 masks=[(int(b.pieces(chess.PAWN,chess.WHITE)),int(b.pieces(chess.PAWN,chess.BLACK)),int(not b.turn))for b in boards]
 x=np.array([np.array(extract(a,b))*(-1 if stm else 1)for a,b,stm in masks],dtype=float)
 ds={arm:decode_pack(p,split)for arm,p in packs.items()}
 for arm in ds:assert all(int(z)==max(-1000,min(1000,int(r[f'label{arm}']))) for z,r in zip(ds[arm]['score'],rr))
 assert torch.equal(ds[20000]['bucket'],ds[80000]['bucket'])
 bucket=ds[20000]['bucket'].numpy()
 # Cross-check material bucket independently, no assumptions about row order.
 def mat(b):
  return min(7,sum(w*len(b.pieces(t,c)) for c in (chess.WHITE,chess.BLACK)for t,w in ((chess.KNIGHT,3),(chess.BISHOP,3),(chess.ROOK,5),(chess.QUEEN,9)))//8)
 assert all(mat(b)==int(k)for b,k in zip(boards,bucket))
 d=ds[20000];pred=[]
 for i in range(0,len(rr),64):pred.append(ex.quantised_cp_batch(q,{k:v[i:i+64]for k,v in d.items()}).numpy())
 static=np.concatenate(pred).astype(float)
 # Independent reference from exact supplied FENs at fixed distributed rows.
 indexes=np.linspace(0,len(rr)-1,32,dtype=int)
 assert all(int(static[i])==ex.ref_cp_fen(q,rr[i]['true_fen']) for i in indexes)
 y={arm:ds[arm]['score'].numpy().astype(float) for arm in ds}
 return dict(rows=rr,masks=masks,x=x,bucket=bucket,static=static,y=y,game=np.array([r['game_id']for r in rr]))
train,dev=data('train'),data('validation')
def means(x,b):
 return np.array([x[b==k].mean(axis=0) if np.any(b==k) else np.zeros(x.shape[1:]) for k in range(8)])
def fit(x,b,r):
 m=means(x,b);rm=means(r,b);xc=x-m[b];rc=r-rm[b]
 _,sv,Vt=np.linalg.svd(m,full_matrices=True)
 tol=max(m.shape)*sv[0]*np.finfo(float).eps if len(sv) else 0
 rank=int(np.count_nonzero(sv>tol));N=Vt[rank:].T;z=xc@N
 w=N@np.linalg.solve(z.T@z/len(x)+.25*np.eye(N.shape[1]),z.T@rc/len(x))
 assert np.max(np.abs(m@w))<1e-8
 maxw=float(np.max(np.abs(w))); scale=min(1.,63.875/maxw) if maxw>0 else 1.
 w*=scale; assert np.max(np.abs(m@w))<1e-8
 wq=np.rint(w*8).astype(int);assert np.max(np.abs(wq))<=512
 return wq,rm,rank,scale,maxw
def infer(x,wq):
 dot=x@wq
 assert np.max(np.abs(dot))<2**31
 return np.clip(np.trunc(dot/8),-128,128).astype(int)
def ci(diff,game):
 groups=collections.defaultdict(list)
 for i,k in enumerate(game):groups[k].append(i)
 arr=list(groups.values());rng=np.random.default_rng(202612251937);vals=[]
 for _ in range(2000):
  pick=rng.integers(0,len(arr),len(arr));sel=np.concatenate([arr[i]for i in pick]);vals.append(np.mean(diff[sel]))
 return [float(x)for x in np.quantile(vals,[.025,.975])]
def metric(y,p,base,game):
 d=np.abs(y-p)-np.abs(y-base)
 return dict(baseline_mae=float(np.mean(np.abs(y-base))),candidate_mae=float(np.mean(np.abs(y-p))),delta_mae=float(d.mean()),paired_game_cluster95=ci(d,game))
ref={}
for i in range(6):
 d=P0/'dev-reference'/f'worker{i}';r=json.load((d/'RECEIPT.json').open());raw=d/'RAW.tsv';assert sha(raw)==r['raw_sha256']
 for z in csv.DictReader(raw.open(),delimiter='\t'):
  if int(z['actual_nodes'])==200000 and int(z['depth'])>=2 and abs(int(z['score']))<31872:ref[int(z['position'])]=int(z['score'])
assert len(ref)==493
idx=np.array([i for i,r in enumerate(dev['rows'])if r['id']in ref]);assert len(idx)==493
deep=np.array([ref[dev['rows'][i]['id']]for i in idx],float);db=dev['bucket'][idx]
fold=np.array([int.from_bytes(hashlib.sha256(('AG02-FOLD-V1:'+k).encode()).digest()[:8],'little')%5 for k in train['game']])
assert len(set(fold))==5 and all(len(set(fold[train['game']==k]))==1 for k in set(train['game']))
results=[]
for arm in (20000,80000):
 r=train['y'][arm]-train['static']; dr=dev['y'][arm]-dev['static']
 oof_pred=np.zeros(len(r));oof_target=np.zeros(len(r));foldstats=[]
 for f in range(5):
  take=fold!=f;hold=~take;wq,rm,rk,scale,maxw=fit(train['x'][take],train['bucket'][take],r[take])
  oof_pred[hold]=infer(train['x'][hold],wq);oof_target[hold]=r[hold]-rm[train['bucket'][hold]]
  foldstats.append(dict(fold=f,train_rows=int(take.sum()),hold_rows=int(hold.sum()),train_games=len(set(train['game'][take])),hold_games=len(set(train['game'][hold])),constraint_rank=rk,deterministic_safety_scale=scale,unbounded_max_abs_weight_cp=maxw))
 oof=metric(oof_target,oof_pred,np.zeros_like(oof_target),train['game'])
 wq,rm,rk,scale,maxw=fit(train['x'],train['bucket'],r);p_train=infer(train['x'],wq);p_dev=infer(dev['x'],wq);head_mean=means(p_train,train['bucket']);center_dev=p_dev-head_mean[dev['bucket']]
 pos=float(np.mean(np.abs(center_dev)));active=int(np.count_nonzero(p_dev))
 # Actual C++ side-head parity: input stays local + in memory. No raw export.
 all_masks=train['masks']+dev['masks'];expected=np.concatenate([p_train,p_dev])
 proc=subprocess.run([str(P/'prototype')],input=' '.join(map(str,wq))+'\n'+'\n'.join(f'{a} {b} {s}'for a,b,s in all_masks)+'\n',text=True,capture_output=True,check=True)
 lines=proc.stdout.splitlines();assert len(lines)==len(expected)
 assert all(int(z.split()[32])==int(e)for z,e in zip(lines,expected))
 wfile=P/f'RESEARCH-ONLY-RELHEAD-{arm}.i16le';wfile.write_bytes(wq.astype('<i2').tobytes());assert wfile.stat().st_size==64
 # Held-out target residual centered by training label mean (same arm).
 dtarget=dr-rm[dev['bucket']]
 target_dev=metric(dtarget,p_dev,np.zeros_like(dtarget),dev['game'])
 # Existing deep reference, raw and centered deep diagnostic only.
 s0=dev['static'][idx]; s1=s0+p_dev[idx]; game=dev['game'][idx]
 raw_deep=metric(deep,s1,s0,game)
 e0=s0-deep;e1=s1-deep
 e0-=means(e0,db)[db];e1-=means(e1,db)[db]
 d=np.abs(e1)-np.abs(e0)
 centered_deep=dict(baseline_mae=float(np.abs(e0).mean()),candidate_mae=float(np.abs(e1).mean()),delta_mae=float(d.mean()),paired_game_cluster95=ci(d,game))
 var=float(np.var(p_dev))
 effect=dict(nonzero_dev=active,raw_mean_abs_cp=float(np.abs(p_dev).mean()),centered_mean_abs_cp=pos,raw_mean_cp=float(p_dev.mean()),train_bucket_means_cp=head_mean.tolist(),
             dev_bucket_means_cp=means(p_dev,dev['bucket']).tolist(),bucket_mean_prediction_R2=float(1-np.mean(center_dev**2)/max(var,1e-20)),max_abs_cp=int(np.abs(p_dev).max()),clamped_dev=int(np.count_nonzero(np.abs(p_dev)==128)))
 res=dict(arm=arm,weight_file=wfile.name,weight_sha256=sha(wfile),weights_integer=wq.tolist(),weights_nonzero=int(np.count_nonzero(wq)),constraints_rank=rk,deterministic_safety_scale=scale,unbounded_max_abs_weight_cp=maxw,cpp_parity_rows=len(lines),actual_feature_coverage=int(np.count_nonzero(np.any(train['x'],axis=0))),actual_features_matrix_rank=int(np.linalg.matrix_rank(train['x'])),oof=oof,oof_folds=foldstats,heldout_target=target_dev,raw_deep200k=raw_deep,centered_deep200k=centered_deep,effect=effect)
 results.append(res);print("ACTUAL",arm, json.dumps({k:v for k,v in res.items()if k in ('arm','weight_sha256','effect','oof','heldout_target','centered_deep200k')},sort_keys=True),flush=True)
gate=all(x['cpp_parity_rows']==3483 and x['effect']['nonzero_dev']>=50 and x['effect']['centered_mean_abs_cp']>=2 and x['oof']['delta_mae']<=0 and x['heldout_target']['delta_mae']<=0 and x['centered_deep200k']['delta_mae']<=0 for x in results) and any(x['oof']['delta_mae']<=-.25 for x in results) and any(x['centered_deep200k']['delta_mae']<=-.25 for x in results)
report=dict(run_id="DOT-AG02-REL-HEAD-FRESH-E070-BOUNDED-20261225T1938Z",scope='actual local small residual fit only, frozen Gen13, exact same new fresh-only rows; no BNN integration, no games, no Elo',plan_sha256=sha(PLAN),gate_sha256=sha(G),matched_sha256=sha(S),original_gen13_sha256=sha(orig),source_sha256=sha(P/'fit_fresh_residual.py'),train_rows=2987,dev_rows=496,deep_dev_reference_rows=493,train_game_disjoint=len(set(train['game'])),dev_game_disjoint=len(set(dev['game'])),fit_gate=bool(gate),results=results,unknown_historical_overlap=g['unknown_historical_overlap'],production_approved=False,champion_approved=False,engine_integrated=False)
(P/'RESIDUAL-BOUNDED-REPORT.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n')
print('FIT_GATE',gate,flush=True)
