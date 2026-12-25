#!/usr/bin/env python3
"""Prospective differential-target lease and immutable-provenance checks.
No I/O on import; no grant generators; no model/tensor loading in this module.
"""
from pathlib import Path
import datetime,hashlib,json,math,os,re,shutil,struct,sys,stat
BASE=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(BASE))
sys.path.insert(0,str(BASE/'differential-metric-pin'))
import matched_common as mc
import differential_metric_contract as metric
from night_plan import GEN13,INIT,TRAINER,ENGINE
RUN='AG05-V3-DIFF-FRESH-DEVREF-20261225'
MODELS='AG01-V3-DIFF-H512-20261225'
SEEDS=(79,83);NTRAIN=11392;NDEV=2876;STEPS=712;EXPOSURES=91136;BATCH=128;EPOCHS=8
CACHE_CAP=16*2**20  # actual post-cache floor remains mc.required_start(2)
METRIC='f5a6340d5c6c066ca2f23aad1ccd07b7ca56ce2f330fa3529f90967522746f24'
TARGET='ffd1ab769a37ab3acb125b974ae6edc89f4b0a3e049312cbfe22a91769dfe397'
ADMISSION='c42ebc4eac2e7db769005dfc537849d0a53d3e7f60df9143a1822c502bebd412'
PAIR='25187ccf57837fda57dd0759fc32dd2474af1f16a2b72c90acd6cf7a727b259f'
PLAN='004c926e4d2fd4dd95f822e59579e7f7fffc61cf95226d51e8bfdd0f79d395b3'
PACK40='e6423968f9f0812e801fbb72960bbe35cea99f8862819d49ae12aba88fa3c89b'
PACK20='44f9d0649addef0a2468c42a802187f37d7bfdf082d782d54ae299e5ad1e578f'
OLDREF='b15199f98c45dc4ab7ab43bbd9eb7fac4dd434b28bc0ef687bac35d90a7fcb7f'
OLD20='b9ea753efd403204606ea0bfaec92fb53906e0a54d78d14545947ecf1d32ee19'
TORCH_VERSION='2.7.1+cpu'
CONTROL_CFG={79:'722ccf3486fbbc3b433d493c3b3b3a941ddc47c1ddfa2db9952b31a878dfe58a',83:'89fe2005bc06346b0799852b34188a09067e9d10d407d450af8d05154e302891'}
TRAINER_DEPS={'n6_stream_data.py':'d06253b40a4062ff63873f03f868fb11abcc34b47ba01155d473c6b89602f741','n6_wdl_policy.py':'9959e3c2d8640219c72a4cc42ec900914354263c6f2c419a51c5b81240dd1080','n7_overfit.py':'729f099f838d8de26ae4bf924fce3710ff954d16402c55cde3c3b7c968066597','nnue_features.py':'2b4105af37487fd2d201485072c73bcbe22af0a40289049b7378da8f950c5f63','nnue_data.py':'245c0d4c46c121b5607221a51c3ac36a0e4eb51f3c2b605da04016afce022df1'}
CTRL={79:('90d50e7417258575a8829e95e884e9be28db3dfc99a9a1fdb1cc3058da7ca9ba','ab9f7923d14605648f2d8b7fb39addce0cd460f7f450ce1014e6f61ac0645d9e','088e06f509da356436c71c77efb263f9ded50f904bfc3ab7c060715513f2fafe'),83:('bf98ab203de606624d9ac34b9f63abf8c4027dda6ebe89dab4bc25c0389571a8','5034eda06858e39d4404bb115e7b1a842ae65ebd6dd1d80ec859bda273c5051c','e66970572d62d4076a7c5fa395fbc02803b518f027d963009cc9be299b584e7e')}
REVIEW_CODES={'matched_common.py':'0cc13d0216648879afd8a729f46902263f888b68532fb93818736818d66a0ef3','matched_run.py':'ad56544ca9a7bc1250dec913e2ea7f3659d6d933e7098c796404f684c701b169','matched_dev_gate.py':'cc0e7a44929e7d53043f1eb1c1cdfbf0031b1073c0377f94a75642c5866b0d44'}
ROW_FIELDS={'id','ordinal','game_id','game_index','game_moves_sha256','canonical_sha256','history_sha256','true_fen','history_moves','raw_cp20','raw_cp40','raw_cp200','actual_nodes20','actual_nodes40','actual_nodes200','depth20','depth40','depth200'}

def need(ok,msg):
 if not ok: raise ValueError(msg)
def sha(p):
 p=Path(p);need(p.is_file()and not p.is_symlink()and stat.S_ISREG(p.lstat().st_mode),'nonregular/missing artifact '+str(p))
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def checked_path(p):
 p=Path(p);need(p.is_file()and not p.is_symlink()and stat.S_ISREG(p.lstat().st_mode),'nonregular/missing artifact '+str(p));return p
def read(p):return json.loads(checked_path(p).read_text())
def readj(p):
 with checked_path(p).open() as f:return [json.loads(l)for l in f]
def canon(v):return (json.dumps(v,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
def digest(v):return hashlib.sha256(canon(v)).hexdigest()
def issha(x):return isinstance(x,str) and re.fullmatch('[a-f0-9]{64}',x)is not None
def exact(obj, expected, what):need(obj==expected,what)
def keys(obj,expected,what):need(set(obj)==set(expected),what)
def fp32(v):return struct.pack('<f',float(v)).hex()
def write_once(path,data,cap):
 p=Path(path);need(not p.exists()and not p.is_symlink()and len(data)<=cap and p.parent.is_dir()and not p.parent.is_symlink(),'immutable bounded output required');
 with p.open('xb') as f:f.write(data);f.flush();os.fsync(f.fileno())
 fd=os.open(p.parent,os.O_RDONLY|os.O_DIRECTORY)
 try:os.fsync(fd)
 finally:os.close(fd)
 need(sha(p)==hashlib.sha256(data).hexdigest(),'readback mismatch')
 return sha(p)

def code_pins():
 for name,want in REVIEW_CODES.items():need(sha(BASE/name)==want,'old matched wrapper changed')
 need(sha(BASE/'differential_target.py')==TARGET and sha(BASE/'differential-metric-pin/differential_metric_contract.py')==METRIC,'metric/target changed')
 paths=[Path(__file__),Path(__file__).with_name('diff_run.py'),Path(__file__).with_name('train_adapter.py'),BASE/'differential_target.py',BASE/'differential-metric-pin/differential_metric_contract.py',BASE/'run_night_train.py',*(BASE/k for k in REVIEW_CODES),BASE.parents[0]/'e077-data-scale/bnn_adapter.py',BASE.parents[0]/'e077-storage-guard/checkpoint_store.py',BASE.parents[0]/'e077-storage-guard/torch_adapter.py']
 return {p.name:sha(p)for p in paths}

def verify_old(a):
 need(sha(a.admission)==ADMISSION and sha(a.refdata)==OLDREF and sha(a.label20)==OLD20,'exact old E096 admission/716/20k label pin')
 P,R,packs,pair,refs=mc.verify_inputs(a.bundle,a.original_plan,a.old_gate,a.label_gate,a.devref_gate,a.refdata,a.receipt,a.admission)
 need(P['train_count']==NTRAIN and P['dev_count']==NDEV and P['steps']==STEPS and P['exposures']==EXPOSURES and sha(Path(a.bundle)/'MATCHED-CONTROL-PLAN.json')==PLAN and sha(Path(a.bundle)/'PAIRED-ORDER.jsonl')==PAIR and R['pack_manifest_sha256']=={'20000':PACK20,'40000':PACK40},'exact E096 fixed matched pack only')
 need(sha(a.history)==R['pins']['old_history_sha256'] and sha(a.label_gate)==R['pins']['label_verify_sha256'] and read(a.label_gate)['label_artifact_hashes']['LABELS.jsonl']==OLD20,'old raw label/full state pin mismatch')
 need(sha(a.gen13)==GEN13 and sha(a.init)==INIT and sha(a.engine)==ENGINE and sha(a.trainer)==TRAINER and sha(a.packer)==mc.PACKER and sha(a.exporter)==mc.EXPORTER,'old assets changed')
 for k,v in TRAINER_DEPS.items():need(sha(a.trainer.parent/k)==v,'original trainer dependency changed '+k)
 for seed,(b,c,e) in CTRL.items():
  p=Path(a.control_root)/f'seed{seed}-teacher40000';q=p/'FINAL-EXPORT-RECEIPT.json';r=read(q)
  need(not p.is_symlink() and (sha(p/'final-research.bnn'),sha(p/'checkpoint.pt'),sha(q))==(b,c,e) and sha(p/'config.json')==CONTROL_CFG[seed] and read(p/'config.json')['torch']==TORCH_VERSION,'exact E096 control BNN/checkpoint/receipt/config missing')
  need(r['seed']==seed and r['arm']==40000 and r['trained_steps']==STEPS and r['plan_sha256']==PLAN and r['admission_sha256']==ADMISSION and r['pack_manifest_sha256']==PACK40 and r['fidelity_export_grid']['positions']==NDEV and r['fidelity_export_grid']['max_abs_cp']<=1.1 and r['engine_cross_check']['positions']==16 and r['engine_cross_check']['mismatches']==0,'old control evidence mismatch')
 return P,R,packs,pair,refs

def verify_rows(rows, oldrows, oldrefs):
 """Only a local schema/identity check; full legal path exclusions remain AG07 responsibility."""
 n=len(rows);need(512<=n<=768,'fresh common reference count incompatible')
 for r in rows:
  keys(r,ROW_FIELDS,'fresh row schema mismatch; source static must be absent until after freeze')
  need(all(issha(r[k])for k in ('id','game_id','game_moves_sha256','canonical_sha256','history_sha256')),'unbound identity digest')
  need(type(r['ordinal'])is int and 0<=r['ordinal']<768 and type(r['game_index'])is int and 2600650000<=r['game_index']<2600656000,'fresh ordinal/seed namespace')
  need(isinstance(r['true_fen'],str)and len(r['true_fen'].split())==6 and isinstance(r['history_moves'],list)and all(isinstance(m,str)for m in r['history_moves']),'true state missing')
  for arm,nodes in ((20,20000),(40,40000),(200,200000)):
   need(type(r[f'actual_nodes{arm}'])is int and r[f'actual_nodes{arm}']==nodes and type(r[f'depth{arm}'])is int and r[f'depth{arm}']>=2 and type(r[f'raw_cp{arm}'])is int and abs(r[f'raw_cp{arm}'])<(30000 if arm==200 else 31872),'incompatible exact/nonmate label; block WHOLE reference, no post-outcome row removal')
 need([r['ordinal']for r in rows]==sorted(r['ordinal']for r in rows),'frozen common order changed')
 for k in ('id','ordinal','game_id','game_index','game_moves_sha256','canonical_sha256','history_sha256'):need(len({r[k]for r in rows})==n,'nonunique fresh identity '+k)
 for k,z in [('id','id'),('game_id','game_id'),('canonical_sha256','canonical_id'),('history_sha256','state_id'),('game_index','game_index')]:
  need(not({r[k]for r in rows}&{r[z]for r in oldrows}),'old matched overlap '+k)
 need(not({r['id']for r in rows}&{r['id']for r in oldrefs}) and not({r['game_id']for r in rows}&{r['game_id']for r in oldrefs}),'old E087/E096/E097 716 overlap')
 return n

def verify_fresh(a,oldrows,oldrefs):
 """AG05 normalized common rows plus separately produced actual AG07 receipt."""
 rows=readj(a.fresh_rows);n=verify_rows(rows,oldrows,oldrefs);ids=[r['id']for r in rows];R=read(a.fresh_independent)
 expected=dict(schema='BT-AG07-DIFF-FRESH-REF-v1',agent='AG07',source_run=RUN,gen13_sha256=GEN13,frozen_requested=768,common_exact=n,ordered_common_ids_sha256=digest(ids),common_rows_sha256=sha(a.fresh_rows),source_contract_sha256=sha(a.fresh_contract),source_receipt_sha256=sha(a.fresh_source_receipt),label_receipt_sha256=sha(a.fresh_label_receipt),full_prior_exclusion_manifest_sha256=sha(a.fresh_exclusions),source_plan_sha256=sha(a.fresh_plan),score_blind_freeze_before_labels=True,all_768_same_order_each_budget=True,full_legal_history_replay=True,all_available_prior_whole_paths_excluded=True,all_prior_heldout_and_old_716_excluded=True,no_replacements=True,no_test_used=True,no_old_ref_reuse=True,global_historical_clearance=False,champion_approved=False,production_approved=False,training_authorized=False,independent_replay=True,reference_only=True)
 need({k:R.get(k)for k in expected}==expected and issha(R.get('independent_verifier_sha256')) and bool(R.get('exclusive_verification_lease')),'missing exact independent fresh source/label/path receipt')
 # Frozen plan must contain 768 ordered identity records, no teacher output fields.
 frozen=readj(a.fresh_plan);need(len(frozen)==768 and [r.get('ordinal')for r in frozen]==list(range(768)) and len({r.get('id')for r in frozen})==768,'frozen 768 source plan incomplete')
 for row in rows:
  f=frozen[row['ordinal']];need(all(f.get(k)==row[k]for k in ('id','ordinal','game_id','game_index','game_moves_sha256','canonical_sha256','history_sha256','true_fen','history_moves')) and not(any(k.startswith(('raw_cp','depth','actual_nodes','static_gen13','score','result','outcome'))for k in f)),'fresh plan identity differs or label-aware freeze')
 return rows

def lease_bind(a,codes):
 # Bind all supplied inputs, including exact source-plan receipts and mode-specific artifacts.
 paths=('bundle','original_plan','old_gate','label_gate','devref_gate','refdata','receipt','admission','label20','history','trainer','packer','exporter','gen13','init','engine','fresh_rows','fresh_independent','fresh_contract','fresh_source_receipt','fresh_label_receipt','fresh_exclusions','fresh_plan','conceptual_review')
 files={k:sha(getattr(a,k)) for k in paths if k!='bundle'}
 files['matched_plan']=PLAN;files['paired_order']=PAIR
 for k in ('feasibility','feasibility_review','cache','cache_receipt','cache_independent','new_admission'):
  p=getattr(a,k,None)
  if p is not None:files[k]=sha(p)
 return dict(files=files,code=codes,trainer_dependencies=TRAINER_DEPS,control_configs={str(k):v for k,v in CONTROL_CFG.items()},controls={str(k):list(v)for k,v in CTRL.items()})

def verify_lease(a,expected_bind):
 L=read(a.lease);mc.check_live(L,a.lease,a.lease_sha)
 expected=dict(schema='BT-DIFF-H512-LEASE-v1',run=MODELS,agent_id='BT-AG01',coordinator='Ram Dotman',mode=a.mode,budget_eur=0,local_only=True,production_approved=False,champion_approved=False,global_historical_clearance=False,seed=a.seed,threads=1,steps=STEPS,train_count=NTRAIN,dev_count=NDEV,exposures=EXPOSURES,run_root=str(a.run_root.resolve()),shared_lock=str(a.shared_lock.resolve()),control_root=str(a.control_root.resolve()),dataforge_active=False,no_other_heavy_job=True,checkpoint_cap_bytes=mc.CHECKPOINT_CAP,export_cap_bytes=mc.EXPORT_CAP,other_reserved_bytes=mc.BASE_RESERVE,final_full_checkpoint_only=True,claude_conceptual_review_resolved=True,bind=expected_bind)
 need({k:L.get(k)for k in expected}==expected and L.get('research_'+a.mode+'_authorized')is True and bool(L.get('machine_lease_id')) and bool(L.get('run_id')),'exact exclusive coordinator lease absent')
 return L

def require_new_roots(a):
 r=a.run_root;need(r.is_dir()and not r.is_symlink(),'pre-created isolated research run root required')
 rr=r.resolve(); protected=[a.bundle,a.control_root,a.original_plan.parent,a.history.parent,a.fresh_rows.parent,a.refdata.parent,a.gen13.parent,a.init.parent,a.trainer.parent]
 need(all(rr!=p.resolve() and p.resolve()not in rr.parents and rr not in p.resolve().parents for p in protected),'new output root overlaps source/control/reference tree')
 need(a.shared_lock.parent.is_dir()and not a.shared_lock.is_symlink() and a.shared_lock.parent.stat().st_dev==rr.stat().st_dev,'exclusive lock volume mismatch')

def verify_feasibility(a,bind,n):
 F=read(a.feasibility);need(F.get('schema')=='BT-DIFF-ALGEBRAIC-FEASIBILITY-v1' and F.get('fresh_rows_sha256')==sha(a.fresh_rows) and F.get('fresh_independent_sha256')==sha(a.fresh_independent) and F.get('metric_sha256')==METRIC and F.get('target_sha256')==TARGET and F.get('training_authorized')is False and F.get('champion_approved')is False and F.get('production_approved')is False and F.get('gen13_sha256')==GEN13 and F.get('n')==n and issha(F.get('ordered_static_cp_sha256')),'actual feasibility receipt not bound')
 m=F['metrics'];need(m['n']==n and m['pass_algebraic_only']is True and m['raw_mae_delta_cp']<=-1 and m['paired_game_bootstrap95'][1]<0 and m['prospective_sigmoid01_mse_delta']<=0 and all(math.isfinite(x)for x in [m['raw_mae_delta_cp'],*m['paired_game_bootstrap95'],m['prospective_sigmoid01_mse_delta']]),'failed algebraic gate/no new reference rescue')
 V=read(a.feasibility_review);E=dict(schema='BT-AG07-DIFF-FEASIBILITY-REVIEW-v1',agent='AG07',fresh_independent_sha256=sha(a.fresh_independent),feasibility_sha256=sha(a.feasibility),metric_sha256=METRIC,independent_exact_static_and_math_recompute_pass=True,ordered_static_cp_sha256=F['ordered_static_cp_sha256'],no_ref_replacement=True,training_authorized=False,champion_approved=False,production_approved=False)
 need({k:V.get(k)for k in E}==E and issha(V.get('independent_verifier_sha256')) and bool(V.get('exclusive_verification_lease')),'separate independent feasibility math/static review missing');return F

def verify_cache(a,pair,P):
 C=read(a.cache_receipt);X=read(a.cache_independent);T=read(a.new_admission)
 N=list(r for r in pair if r['split']=='train');need(len(N)==NTRAIN and [r['id']for r in N]==P['train'],'original exact order missing')
 need(checked_path(a.cache).stat().st_size<=CACHE_CAP,'cache cap exceeded');rows=readj(a.cache);need(len(rows)==NTRAIN,'cache train-only count')
 check_cache_rows(rows,N)
 # Recheck original raw label IDs/scores on every consuming lease without tensors.
 old20=readj(a.label20);old40=readj(Path(a.bundle)/'LABELS40.jsonl')
 need(len({r['id']for r in old20})==len(old20) and len({r['id']for r in old40})==len(old40),'raw old label duplicate')
 A={r['id']:r for r in old20};B={r['id']:r for r in old40}
 b20=(Path(a.bundle)/'pack20000/train-000.btd').read_bytes();b40=(Path(a.bundle)/'pack40000/train-000.btd').read_bytes();need(len(b20)==len(b40)==32*NTRAIN,'old train bytes changed')
 for i,r in enumerate(rows):
  u,v=A[r['id']],B[r['id']];need(u['status']==v['status']=='accepted' and u['actual_nodes']==20000 and v['actual_nodes']==40000 and u['score']==r['raw_cp20'] and v['score']==r['raw_cp40'],'cache raw labels differ from admitted originals')
  need(int.from_bytes(b20[32*i+24:32*i+26],'little',signed=True)==metric.clip(r['raw_cp20'],1000) and int.from_bytes(b40[32*i+24:32*i+26],'little',signed=True)==metric.clip(r['raw_cp40'],1000),'cache raw labels no longer match frozen clipped scores')
 expected=dict(schema='BT-DIFF-TRAIN-CACHE-v1',scope='TRAIN_ONLY',rows=NTRAIN,byte_count=Path(a.cache).stat().st_size,full_integer_static_fen_packed_parity=NTRAIN,ordered_static_cp_sha256=digest([r['base_integer_cp']for r in rows]),cache_sha256=sha(a.cache),old_admission_sha256=ADMISSION,matched_plan_sha256=PLAN,paired_order_sha256=PAIR,pack20_manifest_sha256=PACK20,pack40_manifest_sha256=PACK40,metric_sha256=METRIC,target_sha256=TARGET,gen13_sha256=GEN13,feasibility_sha256=sha(a.feasibility),feasibility_review_sha256=sha(a.feasibility_review),fresh_independent_sha256=sha(a.fresh_independent),ordered_train_ids_sha256=digest(P['train']),no_fresh_rows_in_cache=True,no_model_feedback=True,train_only=True,training_authorized=False,champion_approved=False,production_approved=False)
 need({k:C.get(k)for k in expected}==expected,'cache receipt lacks exact train-only bindings')
 V=dict(schema='BT-AG07-DIFF-CACHE-REVIEW-v1',agent='AG07',cache_sha256=sha(a.cache),cache_receipt_sha256=sha(a.cache_receipt),ordered_train_ids_sha256=digest(P['train']),matched_plan_sha256=PLAN,gen13_sha256=GEN13,metric_sha256=METRIC,target_sha256=TARGET,full_packed_and_true_fen_integer_static_parity=True,full_order_fp_parity=True,original_raw_label_and_record_proof=True,train_only=True,independent_replay=True,training_authorized=False,champion_approved=False,production_approved=False)
 need({k:X.get(k)for k in V}==V and issha(X.get('independent_verifier_sha256')) and bool(X.get('exclusive_verification_lease')),'separate independent target cache receipt absent')
 A=dict(schema='BT-DIFF-H512-ADMISSION-v1',coordinator='Ram Dotman',run=MODELS,old_admission_sha256=ADMISSION,feasibility_sha256=sha(a.feasibility),feasibility_review_sha256=sha(a.feasibility_review),fresh_independent_sha256=sha(a.fresh_independent),cache_sha256=sha(a.cache),cache_receipt_sha256=sha(a.cache_receipt),cache_independent_sha256=sha(a.cache_independent),code_sha256=code_pins(),seeds=list(SEEDS),steps=STEPS,exposures=EXPOSURES,recipe=mc.RECIPE,conceptual_review_sha256=sha(a.conceptual_review),research_training_authorized=True,champion_approved=False,production_approved=False,global_historical_clearance=False,budget_eur=0,local_only=True,final_full_checkpoint_only=True)
 exact(T,A,'new independent/coordinator training admission absent/mutated')
 return rows

def check_cache_rows(rows,pair_train):
 need(len(rows)==len(pair_train),'cache count mismatch')
 for r,p in zip(rows,pair_train):
  keys(r,('id','game_id','record20_sha256','record40_sha256','base_integer_cp','raw_cp20','raw_cp40','target_f64_hex','target_f32_le_hex'),'cache fields mismatch')
  need(all(r[k]==p[k]for k in ('id','game_id','record20_sha256','record40_sha256')) and all(type(r[k])is int for k in ('base_integer_cp','raw_cp20','raw_cp40')),'cache identity/type differs')
  # Independent scalar parity to canonical NumPy; tolerance here is FP audit, NOT gate.
  v=float.fromhex(r['target_f64_hex']);w=metric.target(r['base_integer_cp'],r['raw_cp20'],r['raw_cp40'])[1]
  need(metric.EPS<=v<=1-metric.EPS and abs(v-w)<=5e-16 and fp32(v)==r['target_f32_le_hex'] and fp32(w)==r['target_f32_le_hex'],'cache probability target mismatch')
 return True

def required_start(remaining):return mc.required_start(remaining)

def ensure_space(root,remaining,cache_pending=False):
 required=required_start(remaining)+(CACHE_CAP if cache_pending else 0)
 need(shutil.disk_usage(root).free>=required,'storage hard BLOCK; no new cleanup/permission inferred');return required

def ensure_dev_space(root):
 required=mc.IDLE_FLOOR+mc.BASE_RESERVE+mc.CUSHION+256*1024
 need(shutil.disk_usage(root).free>=required,'dev receipt storage reserve hard BLOCK');return required
