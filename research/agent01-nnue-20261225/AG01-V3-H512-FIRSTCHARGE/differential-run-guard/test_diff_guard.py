#!/usr/bin/env python3
"""Synthetic-only guards + exact pinned source adapter tests; no project models or data."""
from pathlib import Path
import copy,datetime,hashlib,inspect,json,os,struct,sys,tempfile,types
import diff_guard as g
import train_adapter as t
import diff_run as run

def main():
 checks=[]
 def ck(name,ok):assert ok,name;checks.append(name)
 def reject(name,fn):
  try:fn()
  except (ValueError,TypeError,KeyError,FileNotFoundError):checks.append(name+' rejected')
  else:raise AssertionError(name+' accepted')
 def dg(prefix,i):return hashlib.sha256(f'SYNTHETIC:{prefix}:{i}'.encode()).hexdigest()
 def row(i):return dict(id=dg('id',i),ordinal=i,game_id=dg('game',i),game_index=2600650000+i,game_moves_sha256=dg('moves',i),canonical_sha256=dg('canonical',i),history_sha256=dg('history',i),true_fen='8/8/8/8/8/8/8/8 w - - 0 1',history_moves=[],raw_cp20=0,raw_cp40=100,raw_cp200=100,actual_nodes20=20000,actual_nodes40=40000,actual_nodes200=200000,depth20=2,depth40=3,depth200=4)
 # This synthetic identity-only panel is intentionally not a legal position panel.
 # No actual model/ref replay is invoked; separate AG07 proof is required.
 rows=[row(i)for i in range(512)];ck('fresh identity and exact node guard accepts synthetic-shaped 512 unique rows only',g.verify_rows(rows,[],[])==512)
 for name,key,val in [('duplicate_game','game_id',rows[1]['game_id']),('nonexact20','actual_nodes20',19999),('overrun40','actual_nodes40',40001),('depth200','depth200',1),('reference_metric_guard','raw_cp200',30000),('new_seed_outside','game_index',2600450000),('static_not_yet_admitted','static_gen13_cp',0),('raw20_mate','raw_cp20',31872)]:
  z=copy.deepcopy(rows);z[0][key]=val;reject(name,lambda z=z:g.verify_rows(z,[],[]))
 reject('short511',lambda:g.verify_rows(rows[:-1],[],[]));reject('old716_game',lambda:g.verify_rows(rows,[],[{'id':dg('oldid',0),'game_id':rows[0]['game_id']}]))
 old={'id':dg('oldid',0),'game_id':dg('oldgame',0),'game_index':1,'canonical_id':rows[0]['canonical_sha256'],'state_id':dg('oldhist',0)};reject('old_matched_canonical',lambda:g.verify_rows(rows,[old],[]))
 z=rows[::-1];reject('reordered_common',lambda:g.verify_rows(z,[],[]))
 p=[dict(id=dg('cacheid',i),game_id=dg('cachegame',i),record20_sha256=dg('rec20',i),record40_sha256=dg('rec40',i))for i in range(2)]
 cache=[]
 for i,x in enumerate(p):
  v=g.metric.target(0,0,100+i)[1];cache.append(dict(**x,base_integer_cp=0,raw_cp20=0,raw_cp40=100+i,target_f64_hex=v.hex(),target_f32_le_hex=g.fp32(v)))
 ck('cache probability f64 and f32 bound to original order',g.check_cache_rows(cache,p))
 reject('cache_reordered',lambda:g.check_cache_rows(cache[::-1],p));z=copy.deepcopy(cache);z[0]['target_f32_le_hex']='00000000';reject('cache_rounded_cp_substitute',lambda:g.check_cache_rows(z,p))
 z=copy.deepcopy(cache);z[0]['raw_cp40']=101;reject('cache_label_drift',lambda:g.check_cache_rows(z,p))
 ck('post-artifact exact inherited storage thresholds',g.required_start(2)==3017867264 and g.required_start(1)==2968584192)
 oldusage=g.shutil.disk_usage
 try:
  g.shutil.disk_usage=lambda p:types.SimpleNamespace(free=g.required_start(2)-1);reject('storage_one_byte_below_floor',lambda:g.ensure_space(Path('.'),2));g.shutil.disk_usage=lambda p:types.SimpleNamespace(free=g.required_start(2));ck('storage_exact_postcache_floor',g.ensure_space(Path('.'),2)==g.required_start(2));reject('cache_pending_extra_reserve',lambda:g.ensure_space(Path('.'),2,True))
 finally:g.shutil.disk_usage=oldusage
 # Tiny synthetic temporary paths only, no project lease or result is created.
 with tempfile.TemporaryDirectory(prefix='BT-DIFF-SYNTHETIC-')as tmp:
  d=Path(tmp);path=d/'data';g.write_once(path,b'synthetic',64);reject('immutable_overwrite',lambda:g.write_once(path,b'new',64));reject('write_cap',lambda:g.write_once(d/'cap',b'long',1));
  a=types.SimpleNamespace(mode='feasibility',seed=None,run_root=d,shared_lock=d/'lock',control_root=d/'fixture-controls',lease=d/'TEST-ONLY-lease.json')
  now=datetime.datetime.now(datetime.timezone.utc);binding={'dummy_synthetic':True};L=dict(schema='BT-DIFF-H512-LEASE-v1',run=g.MODELS,agent_id='BT-AG01',coordinator='Ram Dotman',mode=a.mode,budget_eur=0,local_only=True,production_approved=False,champion_approved=False,global_historical_clearance=False,seed=a.seed,threads=1,steps=g.STEPS,train_count=g.NTRAIN,dev_count=g.NDEV,exposures=g.EXPOSURES,run_root=str(a.run_root.resolve()),shared_lock=str(a.shared_lock.resolve()),control_root=str(a.control_root.resolve()),dataforge_active=False,no_other_heavy_job=True,checkpoint_cap_bytes=g.mc.CHECKPOINT_CAP,export_cap_bytes=g.mc.EXPORT_CAP,other_reserved_bytes=g.mc.BASE_RESERVE,final_full_checkpoint_only=True,claude_conceptual_review_resolved=True,bind=binding,research_feasibility_authorized=True,machine_lease_id='TEST-ONLY-NOT-ACTUAL',run_id='TEST-ONLY-NOT-ACTUAL',expires_utc=(now+datetime.timedelta(minutes=1)).isoformat())
  def wr(v):a.lease.write_bytes(g.canon(v));a.lease_sha=g.sha(a.lease)
  wr(L);ck('synthetic-shaped mode lease binding passes pure guard only',g.verify_lease(a,binding)==L)
  reject('lease_wrong_binding',lambda:g.verify_lease(a,{'other':True}))
  for name,k,v in [('lease_missing_independent_concept','claude_conceptual_review_resolved',False),('lease_dataforge','dataforge_active',True),('lease_money','budget_eur',1),('lease_expired','expires_utc',(now-datetime.timedelta(minutes=1)).isoformat())]:
   z=dict(L);z[k]=v;wr(z);reject(name,lambda:g.verify_lease(a,binding))
  wr(L);a.lease.write_text('{}');reject('lease_hash_mutation',lambda:g.verify_lease(a,binding))
  # Complete 768 planned ordinal/identity proof; 512 artificial common rows.
  a.fresh_rows=d/'fixture-fresh';a.fresh_independent=d/'fixture-independent';a.fresh_contract=d/'fixture-contract';a.fresh_source_receipt=d/'fixture-source';a.fresh_label_receipt=d/'fixture-label';a.fresh_exclusions=d/'fixture-exclusions';a.fresh_plan=d/'fixture-plan'
  for f in (a.fresh_contract,a.fresh_source_receipt,a.fresh_label_receipt,a.fresh_exclusions):f.write_text('SYNTHETIC-ONLY')
  a.fresh_rows.write_bytes(b''.join(g.canon(r)for r in rows));pl=[{k:v for k,v in row(i).items()if not k.startswith(('raw_cp','actual_nodes','depth'))}for i in range(768)];a.fresh_plan.write_bytes(b''.join(g.canon(r)for r in pl))
  R=dict(schema='BT-AG07-DIFF-FRESH-REF-v1',agent='AG07',source_run=g.RUN,gen13_sha256=g.GEN13,frozen_requested=768,common_exact=512,ordered_common_ids_sha256=g.digest([x['id']for x in rows]),common_rows_sha256=g.sha(a.fresh_rows),source_contract_sha256=g.sha(a.fresh_contract),source_receipt_sha256=g.sha(a.fresh_source_receipt),label_receipt_sha256=g.sha(a.fresh_label_receipt),full_prior_exclusion_manifest_sha256=g.sha(a.fresh_exclusions),source_plan_sha256=g.sha(a.fresh_plan),score_blind_freeze_before_labels=True,all_768_same_order_each_budget=True,full_legal_history_replay=True,all_available_prior_whole_paths_excluded=True,all_prior_heldout_and_old_716_excluded=True,no_replacements=True,no_test_used=True,no_old_ref_reuse=True,global_historical_clearance=False,champion_approved=False,production_approved=False,training_authorized=False,independent_replay=True,reference_only=True,independent_verifier_sha256=dg('ind',0),exclusive_verification_lease='TEST-ONLY')
  a.fresh_independent.write_bytes(g.canon(R));ck('fresh normalized receipt and exactly ordered frozen 768 bind synthetic identity contract',g.verify_fresh(a,[],[])==rows)
  for k in ('full_legal_history_replay','all_available_prior_whole_paths_excluded','no_old_ref_reuse','score_blind_freeze_before_labels'):
   bad=dict(R);bad[k]=False;a.fresh_independent.write_bytes(g.canon(bad));reject('fresh_missing_'+k,lambda:g.verify_fresh(a,[],[]))
  a.fresh_independent.write_bytes(g.canon(R));pl[0]['raw_cp20']=20;a.fresh_plan.write_bytes(b''.join(g.canon(r)for r in pl));bad=dict(R);bad['source_plan_sha256']=g.sha(a.fresh_plan);a.fresh_independent.write_bytes(g.canon(bad));reject('label_aware_frozen_plan',lambda:g.verify_fresh(a,[],[]))
  # A separate exact independent proof is required even if feasibility is favorable.
  a.feasibility=d/'F.json';a.fresh_rows=d/'fixture-fresh';a.fresh_independent=d/'fixture-independent';a.feasibility_review=d/'review';a.fresh_rows.write_text('fixture');a.fresh_independent.write_text('fixture')
  F=dict(schema='BT-DIFF-ALGEBRAIC-FEASIBILITY-v1',fresh_rows_sha256=g.sha(a.fresh_rows),fresh_independent_sha256=g.sha(a.fresh_independent),metric_sha256=g.METRIC,target_sha256=g.TARGET,training_authorized=False,champion_approved=False,production_approved=False,gen13_sha256=g.GEN13,n=512,ordered_static_cp_sha256=dg('s',0),metrics=dict(n=512,pass_algebraic_only=True,raw_mae_delta_cp=-2,paired_game_bootstrap95=[-3,-1],prospective_sigmoid01_mse_delta=-.001));a.feasibility.write_bytes(g.canon(F));reject('feasibility_missing_independent_review',lambda:g.verify_feasibility(a,{},512));
  V=dict(schema='BT-AG07-DIFF-FEASIBILITY-REVIEW-v1',agent='AG07',fresh_independent_sha256=g.sha(a.fresh_independent),feasibility_sha256=g.sha(a.feasibility),metric_sha256=g.METRIC,independent_exact_static_and_math_recompute_pass=True,ordered_static_cp_sha256=F['ordered_static_cp_sha256'],no_ref_replacement=True,training_authorized=False,champion_approved=False,production_approved=False,independent_verifier_sha256=dg('v',0),exclusive_verification_lease='TEST-ONLY');a.feasibility_review.write_bytes(g.canon(V));ck('pure algebraic guard requires separate synthetic-shaped review',g.verify_feasibility(a,{},512)==F)
  z=copy.deepcopy(F);z['metrics']['prospective_sigmoid01_mse_delta']=.001;a.feasibility.write_bytes(g.canon(z));reject('feasibility_soft_regression',lambda:g.verify_feasibility(a,{},512));
 tracker=t.ExposureTracker(4,2,2);tracker.take(0,0,[2,0]);tracker.take(0,1,[1,3]);tracker.take(1,0,[0,3]);tracker.take(1,1,[1,2]);ck('exact 2 epoch exposure membership',tracker.finish()['exposures']==8 and len(tracker.finish()['epoch_order_sha256'])==2)
 tracker2=t.ExposureTracker(4,2,1);tracker2.take(0,0,[0,1]);reject('repeat_minibatch_index',lambda:tracker2.take(0,1,[1,2]));reject('incomplete_final_exposure',tracker2.finish)
 # Import pinned original source ONLY; allocate no project/model tensors.
 source=Path('gen17-pipeline-audit-20261225/tools/nnue_train.py').resolve();ck('actual source pinned before synthetic adapter test',g.sha(source)==g.TRAINER);sys.path.insert(0,str(source.parent));import nnue_train as nt,torch
 torch.set_num_threads(1);torch.set_num_interop_threads(1);ck('exact E096 Torch runtime',str(torch.__version__)==g.TORCH_VERSION)
 oldtrain=inspect.getsource(nt.train);oldtargets=inspect.getsource(nt.targets);patched_train,patched_target=t.source_adapter(oldtrain,oldtargets);ck('target injection does not alter original permutation or optimizer', 'perm = torch.randperm(n, generator=g)' in patched_train and 'opt = torch.optim.AdamW' in patched_train and 'evaluate_split(net, val_data, args.wdl_lambda, device)' in patched_train and patched_target.count(t.TARGET_INSERT)==1)
 reject('changed_pinned_adapter_point',lambda:t.source_adapter(oldtrain.replace(t.DECODE_INSERT,'        d = OTHER_DECODE(rec)'),oldtargets))
 # 128 fake records, no board decode, no model, no train call. Exact shuffled
 # sidecar index and float32 gradient/loss arithmetic tested independently.
 fake=b''.join(bytes([i])+b'\x00'*31 for i in range(128));pr=[g.fp32(.1+.8*i/127)for i in range(128)];cfg=dict(differential_target_kind='SYNTHETIC_ONLY',differential_cache_sha256=dg('c',0),differential_metric_sha256=g.METRIC,differential_admission_sha256=dg('a',0));tr=t.install(nt,torch,fake,pr,cfg,79,128,8,lambda:None)
 ix=torch.randperm(128,generator=torch.Generator().manual_seed(7));rec=torch.tensor([list(fake[i*32:(i+1)*32])for i in ix.tolist()],dtype=torch.uint8);dec={'score':torch.zeros(128),'wdl':torch.full((128,),255,dtype=torch.int64)}
 y=nt._bt_diff_batch(0,0,ix,rec,dec,0,False,None);expect=torch.tensor([struct.unpack('<f',bytes.fromhex(pr[i]))[0]for i in ix.tolist()],dtype=torch.float32);ck('frozen probability follows exact original batch indices and bytes',torch.equal(y,expect) and not y.requires_grad)
 ck('validation telemetry without sidecar stays original absolute score sigmoid',torch.equal(nt.targets(dec,0.0),torch.sigmoid(dec['score']/400)))
 dec[t.TARGET_KEY]=y;ck('training objective consumes direct float32 probability not inverse-logit score',torch.equal(nt.targets(dec,0.0),expect));reject('nonzero_WDL_weight',lambda:nt.targets(dec,.25))
 out=torch.linspace(-1,1,128,requires_grad=True);loss=((torch.sigmoid(out)-nt.targets(dec,0.0))**2).mean();loss.backward();mathgrad=2*(torch.sigmoid(out.detach())-expect)*torch.sigmoid(out.detach())*(1-torch.sigmoid(out.detach()))/128;ck('synthetic probability-only loss gradient matches analytic',torch.max(abs(out.grad-mathgrad)).item()<1e-8)
 full=t.ExposureTracker(g.NTRAIN,128,8);expected_hashes=[]
 for ep in range(8):
  vals=torch.randperm(g.NTRAIN,generator=torch.Generator().manual_seed(79*1000003+ep)).tolist();expected_hashes.append(hashlib.sha256(b''.join(struct.pack('<I',i)for i in vals)).hexdigest())
  for k in range(g.NTRAIN//128):full.take(ep,k,vals[k*128:(k+1)*128])
 done=full.finish();ck('all 712 synthetic index-only updates cover 91136 exposures exactly, no project records',done['steps']==712 and done['exposures']==91136 and done['epoch_order_sha256']==expected_hashes)
 ck('old dev telemetry path not target-attached',patched_train.count('_bt_diff_batch')==1 and patched_train.count('d["'+t.TARGET_KEY+'"]')==1)
 print(json.dumps(dict(scope='SYNTHETIC ONLY; no actual panel, no project tensors, no training or production permission',passed=len(checks),checks=checks,code_sha256=g.code_pins()),sort_keys=True,indent=2))

if __name__=='__main__':main()
