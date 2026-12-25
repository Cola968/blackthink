"""E071 fresh 20k vs 80k label depth, identical actual matched subset.
Pure original Gen13 H512, two seeds, unchanged trainer/recipe. No old corpora,
no protected/official claims or production/Champion approval.
"""
from pathlib import Path
import numpy as np,torch,sys,json,hashlib,subprocess,concurrent.futures,os,time,csv,collections
P=Path(__file__).resolve().parent;B=P.parents[1];F=P.parent/'fresh-pilot';T=B/'gen17-pipeline-audit-20261225/tools'
sys.path.insert(0,str(T));import nnue_train as nt,nnue_export as ex,nnue_pack as pk
sha=lambda f:hashlib.file_digest(Path(f).open('rb'),'sha256').hexdigest()
def js(p,x):
 t=p.with_suffix(p.suffix+'.tmp');t.write_text(json.dumps(x,indent=2,sort_keys=True)+'\n');os.replace(t,p)
torch.set_num_threads(2)
gf=F/'FRESH-RESEARCH-GATE.json';assert sha(gf)=='6f84457a69642d58bf7f2a8abf437f30c608bf2a364a8b971cdbe0c282653bf4';g=json.load(gf.open());assert g['status']=='FRESH_RESEARCH_ONLY_E050_PASS' and g['fresh_only'] and g['isolated_research_training_authorized']
ng=P/'FRESH80K-GATE.json';assert sha(ng)=='f2c741c5085365c2d9d2206b5a3d78cbe5556b629103ca00feddee88bf692d5b';n=json.load(ng.open());assert n['status']=='FRESH_ONLY_E070_MATCHED_LABEL_GATE_PASS'and n['source_gate_sha256']==sha(gf)and n['quality_gate']and n['label_quality']['cluster95'][1]<0 and not any(n[k]for k in('global_historical_clearance','v10_research_gate_passed','production_gate_approved','champion_approved'))
assert n['unknown_historical_overlap']==g['unknown_historical_overlap'] and n['contract_sha256']==sha(P/'FRESH80K-CONTRACT.json') and n['matched_sha256']==sha(P/'MATCHED-FRESH80K-ROWS.jsonl') and n['matched_rows']=={'train':2987,'validation':496}
packs={}
for arm in (20000,80000):
 m=n['packs'][str(arm)];p=P/m['directory'];assert sha(p/'manifest.json')==m['manifest_sha256'] and pk.verify_pack(p)['rows']==n['matched_rows'];packs[arm]=p
assert n['packs']['20000']['ordered_ids']==n['packs']['80000']['ordered_ids']
for split in ('train','validation'):
 a=(packs[20000]/f'{split}-000.btd').read_bytes();b=(packs[80000]/f'{split}-000.btd').read_bytes();assert len(a)==len(b) and all(a[i:i+24]==b[i:i+24]and a[i+26:i+32]==b[i+26:i+32]for i in range(0,len(a),32))
base=B/'gen17-recovery/gen13-c0.bnn';assert sha(base)=='134fc41cd6585f69e22526b54495b3f47343e2b4539fcc48efaaaae1072d2f96'
init=P.parent/'true20k-pilot-preflight/warmstart-check/start.pt';assert sha(init)=='864a4da005f1c06396519f22e6cbaa62f48cb6e0744cc6c6ab987c6ebc23893a'
engine=B/'compute-coordinator-20261225/BT-A-018/package/engines/00-REFERENCE-MAX-A2-Gen13/blackthink';assert sha(engine)=='d1053f581b9d88a910c86172b848a2da629ddf691c78d63e18450aca0782ea7b' and sha(T/'nnue_train.py')=='9124618d4aef50fb2e74b1912df9ebd114775e4d8b9f0b0c3e5777fe6c6e9505'
R0=F/'RESEARCH-ONLY-E051-runs';ctrl=json.load((R0/'RESULT.json').open());assert sha(R0/'RESULT.json')=='d00b7b3dadadfb29b96f250b39d6964a43350a4f7b03c65a38c44aafab50a0d0'
rows=[r for r in map(json.loads,(P/'MATCHED-FRESH80K-ROWS.jsonl').open())if r['split']=='validation'];assert len(rows)==496
fens=P/'NEW-DEVVAL-Q3-FENS.txt';fens.write_text(''.join(r['true_fen']+'\n'for r in rows[:16]))
plan=dict(scope='E071 actual matched fresh-only label depth 20k/80k; exact same Gen13 init, original trainer and equal budget, two seeds and all 4 arms newly trained due 28 matched exclusions; WDL0, no old data or official claim.',source_E050_gate_sha=sha(gf),E070_actual_label_gate_sha=sha(ng),matched_sha=sha(P/'MATCHED-FRESH80K-ROWS.jsonl'),packs={str(arm):sha(p/'manifest.json')for arm,p in packs.items()},original_gen13=sha(base),init_sha=sha(init),engine_sha=sha(engine),seeds=[79,83],arms=[20000,80000],batch=128,epochs=16,lr=3e-5,lr_final_ratio=.1,wdl_lambda=0,qat=True,steps=368,exposures=47104,export_gate='All 4 actual Q3 and16/16 C++ parity. Each 80k vs matched20k >=50/496 actual integer eval differences, >=1cp mean abs; actual deeper Gen13 200k reference proxy raw or within-bucket centered MAE nonworse both seeds and at least one improves .25cp in same metric. If pass, separate new paired20k-node screens vs actual Gen13 and matched20k, no previous paths or protected tests; time confirmation only consistent positive direction, no Champion.',unknown_historical_overlap=g['unknown_historical_overlap'],production_gate_approved=False,champion_approved=False)
js(P/'PLAN.json',plan)
root=P/'RESEARCH-ONLY-E071-runs';root.mkdir(exist_ok=False)
def run(arg):
 seed,arm=arg;d=root/f'seed{seed}-arm{arm}';d.mkdir();out=d/'trainer';pack=packs[arm]
 cmd=[sys.executable,str(T/'nnue_train.py'),'--pack',str(pack),'--out',str(out),'--arch','2','--bucket-scheme','1','--hidden','512','--epochs','16','--batch','128','--lr','3e-5','--lr-final-ratio','.1','--wdl-lambda','0','--seed',str(seed),'--device','cpu','--threads','4','--qat','--init-checkpoint',str(init),'--save-best','--checkpoint-every','23','--log-every','23','--stop-after-steps','368']
 start=time.monotonic()
 with (d/'TRAIN.log').open('wb')as f:
  proc=subprocess.Popen(cmd,stdout=f,stderr=subprocess.STDOUT);js(d/'PID.json',dict(pid=proc.pid,cmd=cmd));print('ACTUAL CPU TRAIN START',seed,arm,proc.pid,flush=True);code=proc.wait()
 assert code==0
 ck=torch.load(out/'checkpoint.pt',map_location='cpu',weights_only=True);assert ck['step']==368 and 'optimizer'in ck
 cfg=json.load((out/'config.json').open());assert cfg==ck['config'] and cfg['pack_manifest_sha256']==sha(pack/'manifest.json')
 cc=json.load((R0/f'seed{seed}-arm20000'/'trainer/config.json').open());assert {k:v for k,v in cfg.items()if k!='pack_manifest_sha256'}=={k:v for k,v in cc.items()if k!='pack_manifest_sha256'}
 rec=dict(seed=seed,arm=arm,step=368,visits=47104,checkpoint_sha256=sha(out/'checkpoint.pt'),config_sha256=sha(out/'config.json'),wall_s=time.monotonic()-start,exit=code);js(d/'TRAIN-RECEIPT.json',rec);print('ACTUAL CPU TRAIN DONE',seed,arm,flush=True);return rec
with concurrent.futures.ThreadPoolExecutor(max_workers=2)as pool:results=list(pool.map(run,[(79,20000),(79,80000),(83,20000),(83,80000)]))
q0=ex.read_btnn(base);val=nt.load_split(packs[20000],'validation')
if not isinstance(val,np.ndarray):val=val.read(0,val.shape[0])
dval=nt.decode(torch.from_numpy(val),2,1,need_classical=False)
def pred(q):
 ans=[]
 for i in range(0,len(val),128):ans.append(ex.quantised_cp_batch(q,{k:v[i:i+128]for k,v in dval.items()}).numpy())
 return np.concatenate(ans)
p0=pred(q0);assert all(int(p0[i])==ex.ref_cp_fen(q0,q['true_fen']) for i,q in enumerate(rows))
ref={}
for i in range(6):
 d=F/'dev-reference'/f'worker{i}';rec=json.load((d/'RECEIPT.json').open());raw=d/'RAW.tsv';assert sha(raw)==rec['raw_sha256']
 for x in csv.DictReader(raw.open(),delimiter='\t'):
  k=int(x['position']);assert k not in ref
  if int(x['actual_nodes'])==200000 and int(x['depth'])>=2 and abs(int(x['score']))<31872:ref[k]=int(x['score'])
assert len(ref)==493
idx=[];deep=[];groups=collections.defaultdict(list)
for i,x in enumerate(rows):
 if x['id']in ref:groups[x['game_id']].append(len(idx));idx.append(i);deep.append(ref[x['id']])
assert len(idx)==493 and len(groups)==232
idx=np.array(idx);deep=np.array(deep);bucket=dval['bucket'].numpy()[idx]
def center_res(p):
 a=p[idx].astype(float)-deep
 for k in range(8):
  m=bucket==k
  if m.any():a[m]-=a[m].mean()
 return a
def ci(a):
 rng=np.random.default_rng(202612251931);q=list(groups.values());v=[]
 for _ in range(2000):
  rnd=rng.integers(0,len(q),len(q));v.append(float(np.mean(a[np.concatenate([q[j]for j in rnd])])))
 return [float(x)for x in np.quantile(v,[.025,.975])]
r=[];preds={}
for rec in results:
 seed,arm=rec['seed'],rec['arm'];d=root/f'seed{seed}-arm{arm}';out=d/'trainer';bn=d/f'RESEARCH-ONLY-E071-Gen13-seed{seed}-arm{arm}.bnn';er=d/'EXPORT.json'
 with (d/'EXPORT.log').open('wb')as f:res=subprocess.run([sys.executable,str(T/'nnue_export.py'),'--run',str(out),'--pack',str(packs[arm]),'--out',str(bn),'--report',str(er),'--engine',str(engine),'--check-fens',str(fens)],stdout=f,stderr=subprocess.STDOUT)
 assert res.returncode==0
 z=json.load(er.open());assert z['trained_steps']==368 and z['q3_gates']['Q3_FID_max_abs_cp_le_1.1']and z['engine_cross_check']=={'positions':16,'mismatches':0}
 q=ex.read_btnn(bn);p=pred(q);preds[seed,arm]=p;delta=p-p0
 changes={k:int(np.count_nonzero(getattr(q,k)!=getattr(q0,k)))for k in ('w0','b0','w1','b1')}
 rec.update(bnn=str(bn.relative_to(root)),bnn_sha256=sha(bn),q3_max_cp=z['fidelity_export_grid']['max_abs_cp'],engine_parity=z['engine_cross_check'],integer_weight_changes=changes,dev_eval_changed_vs_Gen13=int(np.count_nonzero(delta)),dev_eval_mae_vs_Gen13=float(np.abs(delta).mean()),raw_200k_mae=float(np.abs(p[idx]-deep).mean()),centered_200k_mae=float(np.abs(center_res(p)).mean()))
 js(d/'MATCHED-RESULT.json',rec);r.append(rec);print('ACTUAL E071 EXPORT',seed,arm,rec['bnn_sha256'],changes,rec['raw_200k_mae'],rec['centered_200k_mae'],flush=True)
comparisons=[]
for seed in (79,83):
 a,b=preds[seed,80000],preds[seed,20000];diff=a-b;raw_delta=np.abs(a[idx]-deep)-np.abs(b[idx]-deep);center_delta=np.abs(center_res(a))-np.abs(center_res(b))
 comparisons.append(dict(seed=seed,actual_dev_changed=int(np.count_nonzero(diff)),actual_dev_mae=float(np.abs(diff).mean()),raw_delta_80k_minus20k=float(raw_delta.mean()),raw_ci=ci(raw_delta),centered_delta_80k_minus20k=float(center_delta.mean()),centered_ci=ci(center_delta)))
gate=all(x['actual_dev_changed']>=50 and x['actual_dev_mae']>=1 for x in comparisons)and any(all(x[k]<=0 for x in comparisons)and any(x[k]<=-.25 for x in comparisons)for k in ('raw_delta_80k_minus20k','centered_delta_80k_minus20k'))
js(P/'RESULT.json',dict(status='FRESH_ONLY_MATCHED_TEACHER_DEPTH_EXPORTED',plan_sha256=sha(P/'PLAN.json'),steps=368,results=r,comparisons=comparisons,match_gate=bool(gate),production_gate_approved=False,champion_approved=False,official_rating_claim=False,unknown_historical_overlap=g['unknown_historical_overlap']))
print('ACTUAL E071 COMPARE',comparisons,'gate',gate,flush=True)
