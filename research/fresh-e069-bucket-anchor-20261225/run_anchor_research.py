"""E069 isolated train-only bucket probability anchoring of fresh Gen13 20k labels.
Same actual E051 uniform Gen13 control, only frozen target offset; no old data,
no global normbig duplicate, no raw pack rewrite, no protected/production/Champion.
"""
from pathlib import Path
import hashlib,json,sys,os,time,subprocess,concurrent.futures,torch,csv,collections
import numpy as np
P=Path(__file__).resolve().parent;B=P.parents[1];F=P.parent/'fresh-pilot';T=B/'gen17-pipeline-audit-20261225/tools'
sys.path.insert(0,str(T));import nnue_train as nt,nnue_export as ex,nnue_pack as pk
sha=lambda f:hashlib.file_digest(Path(f).open('rb'),'sha256').hexdigest()
def js(p,x):
 t=p.with_suffix(p.suffix+'.tmp');t.write_text(json.dumps(x,indent=2,sort_keys=True)+'\n');os.replace(t,p)
torch.set_num_threads(2)
gf=F/'FRESH-RESEARCH-GATE.json';assert sha(gf)=='6f84457a69642d58bf7f2a8abf437f30c608bf2a364a8b971cdbe0c282653bf4';g=json.load(gf.open());assert g['status']=='FRESH_RESEARCH_ONLY_E050_PASS' and g['fresh_only'] and g['isolated_research_training_authorized'] and not any(g[k]for k in('v10_research_gate_passed','production_gate_approved','champion_approved','global_historical_clearance'))
for f,k in [('FRESH-CONTRACT.json','source_contract_sha256'),('DATA-REPORT.json','data_report_sha256'),('MATCHED-ROWS.jsonl','matched_sha256'),('OPENINGS-PLAN.json','opening_plan_sha256')]:assert sha(F/f)==g[k]
pack=F/g['packs']['20000']['directory'];assert sha(pack/'manifest.json')=='c83e5df96b5418b421e5dfb499f5238ba859e5ec4ee328459f595d072e583234' and pk.verify_pack(pack)['rows']==g['matched_rows']
base=B/'gen17-recovery/gen13-c0.bnn';assert sha(base)=='134fc41cd6585f69e22526b54495b3f47343e2b4539fcc48efaaaae1072d2f96'
init=P.parent/'true20k-pilot-preflight/warmstart-check/start.pt';assert sha(init)=='864a4da005f1c06396519f22e6cbaa62f48cb6e0744cc6c6ab987c6ebc23893a'
engine=B/'compute-coordinator-20261225/BT-A-018/package/engines/00-REFERENCE-MAX-A2-Gen13/blackthink';assert sha(engine)=='d1053f581b9d88a910c86172b848a2da629ddf691c78d63e18450aca0782ea7b'
anchor=P/'TARGET-OFFSETS.json';assert sha(anchor)=='34e7f7659d0ee9645d58969f9d193197c620283beb05c45207561ad7f3f108b3';a=json.load(anchor.open());assert a['gate_sha256']==sha(gf) and a['pack_manifest_sha256']==sha(pack/'manifest.json') and a['init_checkpoint_sha256']==sha(init) and a['original_gen13_sha256']==sha(base)
assert all(abs(x['centered_target_mean_prob']-x['original_static_mean_prob'])<1e-10 for x in a['bucket_stats'].values())
s=json.load((P/'SYNTHETIC-RECEIPT.json').open());assert s['default_model_optimizer_config_step_exact']and s['actual_nondefault_different']and s['resume4_exact_uninterrupted']and s['original_sha256']==sha(T/'nnue_train.py')and s['candidate_sha256']==sha(P/'nnue_train_anchor.py')
R0=F/'RESEARCH-ONLY-E051-runs';ctrl=json.load((R0/'RESULT.json').open());assert sha(R0/'RESULT.json')=='d00b7b3dadadfb29b96f250b39d6964a43350a4f7b03c65a38c44aafab50a0d0'
controls={}
for x in ctrl['results']:
 if x['arm']==20000:
  f=R0/x['bnn'];assert sha(f)==x['bnn_sha256'] and x['matched_steps']==368;controls[x['seed']]=f
assert set(controls)=={79,83}
fens=R0/'NEW-DEVVAL-Q3-FENS.txt';assert len(fens.read_text().splitlines())==16
plan=dict(scope='E069 distinct fresh-only Gen13 A2 H512 training research, train-only bucket sigmoid probability mean anchored to exact original Gen13 static, not Claude normbig or global affine. Same E051 control and pack/weights/LR/order/seed/368 actual steps; only targets differ.',owner_fresh_gate=g['owner_authorization'],gate_sha=sha(gf),pack_sha=sha(pack/'manifest.json'),original_gen13=sha(base),init_sha=sha(init),engine_sha=sha(engine),matched_control_sha=sha(R0/'RESULT.json'),anchor_receipt_sha=sha(anchor),synthetic_gate_sha=sha(P/'SYNTHETIC-RECEIPT.json'),seeds=[79,83],batch=128,epochs=16,lr=3e-5,lr_final_ratio=.1,wdl_lambda=0,qat=True,steps=368,exposures=47104,export_gate='Both seeds real Q3/16 C++ parity, >=50/499 actual dev integer changes; centered 200k reference residual (subtract within-bucket mean purely diagnostic) MAE <=Gen13 both seeds and at least one improves .25cp, average centered MAE delta vs matched E051 <=0; no matched game before gate, new panel excludes all E062/E066 paths. No raw target MSE promotion.',unknown_historical_overlap=g['unknown_historical_overlap'],production_gate_approved=False,champion_approved=False)
js(P/'PLAN.json',plan)
root=P/'RESEARCH-ONLY-E069-runs';root.mkdir(exist_ok=False)
def run(seed):
 d=root/f'seed{seed}';d.mkdir();out=d/'trainer'
 cmd=[sys.executable,str(P/'nnue_train_anchor.py'),'--pack',str(pack),'--out',str(out),'--arch','2','--bucket-scheme','1','--hidden','512','--epochs','16','--batch','128','--lr','3e-5','--lr-final-ratio','.1','--wdl-lambda','0','--seed',str(seed),'--device','cpu','--threads','4','--qat','--init-checkpoint',str(init),'--bucket-anchor-receipt',str(anchor),'--save-best','--checkpoint-every','23','--log-every','23','--stop-after-steps','368']
 start=time.monotonic()
 with (d/'TRAIN.log').open('wb')as f:
  proc=subprocess.Popen(cmd,stdout=f,stderr=subprocess.STDOUT);js(d/'PID.json',dict(pid=proc.pid,cmd=cmd));print('ACTUAL CPU TRAIN START',seed,proc.pid,flush=True);code=proc.wait()
 assert code==0
 ck=torch.load(out/'checkpoint.pt',map_location='cpu',weights_only=True);assert ck['step']==368 and 'optimizer'in ck
 cfg=json.load((out/'config.json').open());assert cfg==ck['config'] and cfg['bucket_anchor_receipt_sha256']==sha(anchor)
 cc=json.load((R0/f'seed{seed}-arm20000'/'trainer/config.json').open());assert {k:v for k,v in cfg.items()if k!='bucket_anchor_receipt_sha256'}==cc
 rec=dict(seed=seed,step=368,visits=47104,checkpoint_sha256=sha(out/'checkpoint.pt'),config_sha256=sha(out/'config.json'),wall_s=time.monotonic()-start,exit=code);js(d/'TRAIN-RECEIPT.json',rec);print('ACTUAL CPU TRAIN DONE',seed,flush=True);return rec
with concurrent.futures.ThreadPoolExecutor(max_workers=2)as pool:results=list(pool.map(run,(79,83)))
# Existing dev-only correlated deeper reference, same actual row identities/labels and pack order. No new training labels.
q0=ex.read_btnn(base);val=nt.load_split(pack,'validation')
if not isinstance(val,np.ndarray):val=val.read(0,val.shape[0])
dval=nt.decode(torch.from_numpy(val),2,1,need_classical=False)
def pred(q):
 ans=[]
 for i in range(0,len(val),128):ans.append(ex.quantised_cp_batch(q,{k:v[i:i+128]for k,v in dval.items()}).numpy())
 return np.concatenate(ans)
rows=[r for r in map(json.loads,(F/'MATCHED-ROWS.jsonl').open())if r['split']=='validation'];assert len(rows)==len(val)==499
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
base_err=center_res(p0)
def ci(a):
 rng=np.random.default_rng(202612251928);q=list(groups.values());v=[]
 for _ in range(2000):
  rnd=rng.integers(0,len(q),len(q));v.append(float(np.mean(a[np.concatenate([q[j]for j in rnd])])))
 return [float(x)for x in np.quantile(v,[.025,.975])]
def mse(a,y):return float(np.square(1/(1+np.exp(-a/400))-1/(1+np.exp(-y/400))).mean())
r=[]
for rec in results:
 seed=rec['seed'];d=root/f'seed{seed}';out=d/'trainer';bn=d/f'RESEARCH-ONLY-E069-Gen13-seed{seed}.bnn';er=d/'EXPORT.json'
 with (d/'EXPORT.log').open('wb')as f:res=subprocess.run([sys.executable,str(T/'nnue_export.py'),'--run',str(out),'--pack',str(pack),'--out',str(bn),'--report',str(er),'--engine',str(engine),'--check-fens',str(fens)],stdout=f,stderr=subprocess.STDOUT)
 assert res.returncode==0
 z=json.load(er.open());assert z['trained_steps']==368 and z['q3_gates']['Q3_FID_max_abs_cp_le_1.1']and z['engine_cross_check']=={'positions':16,'mismatches':0}
 q=ex.read_btnn(bn);control=ex.read_btnn(controls[seed]);p=pred(q);pc=pred(control);delta=p-p0
 e=center_res(p);ec=center_res(pc);diff=np.abs(e)-np.abs(base_err);diffc=np.abs(e)-np.abs(ec)
 changes={k:int(np.count_nonzero(getattr(q,k)!=getattr(q0,k)))for k in ('w0','b0','w1','b1')}
 buck=dval['bucket'].numpy();shift={str(k):float(delta[buck==k].mean())for k in range(8)if (buck==k).any()}
 err=dict(base_centered_mae=float(np.abs(base_err).mean()),candidate_centered_mae=float(np.abs(e).mean()),control_E051_centered_mae=float(np.abs(ec).mean()),delta_centered_vs_Gen13=float(diff.mean()),delta_centered_vs_Gen13_ci=ci(diff),delta_centered_vs_E051=float(diffc.mean()),delta_centered_vs_E051_ci=ci(diffc),raw_200k_mae=float(np.abs(p[idx]-deep).mean()),raw_200k_Gen13_mae=float(np.abs(p0[idx]-deep).mean()))
 rec.update(bnn=str(bn.relative_to(root)),bnn_sha256=sha(bn),q3_max_cp=z['fidelity_export_grid']['max_abs_cp'],engine_parity=z['engine_cross_check'],integer_weight_changes=changes,dev_eval_changed=int(np.count_nonzero(delta)),dev_eval_mae=float(np.abs(delta).mean()),dev_bucket_mean_shift=shift,raw_20k_mse=mse(p,dval['score'].numpy()),centered_200k_proxy=err)
 js(d/'MATCHED-RESULT.json',rec);r.append(rec);print('ACTUAL E069 EXPORT',seed,rec['bnn_sha256'],rec['integer_weight_changes'],rec['dev_eval_changed'],err,flush=True)
gate=all(x['dev_eval_changed']>=50 and x['centered_200k_proxy']['delta_centered_vs_Gen13']<=0 for x in r) and any(x['centered_200k_proxy']['delta_centered_vs_Gen13']<=-.25 for x in r) and np.mean([x['centered_200k_proxy']['delta_centered_vs_E051']for x in r])<=0
js(P/'RESULT.json',dict(status='FRESH_ONLY_BUCKET_ANCHOR_TRAINED_EXPORTED',plan_sha256=sha(P/'PLAN.json'),matched_steps=368,results=r,match_gate=bool(gate),production_gate_approved=False,champion_approved=False,official_rating_claim=False,unknown_historical_overlap=g['unknown_historical_overlap']))
