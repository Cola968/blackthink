#!/usr/bin/env python3
"""Future isolated differential probability candidate wrapper; no grants generated.
Requires independent fresh feasibility/cache approvals and exclusive coordinator
lease at EACH stage. No command executed on import. Existing E096 never written.
"""
from pathlib import Path
import argparse,fcntl,hashlib,json,math,os,struct,sys,stat
import diffq_guard as g
import trainq_adapter as adapter

COMMON=('bundle','original-plan','old-gate','label-gate','devref-gate','refdata','receipt','admission','label20','history','trainer','packer','exporter','gen13','init','engine','control-root','fresh-rows','fresh-independent','fresh-contract','fresh-source-receipt','fresh-label-receipt','fresh-exclusions','fresh-plan','conceptual-review','original-block-review','claude-comment-body','raw-terminal-manifest','raw-terminal-producer','raw-terminal-receipt','historical-scope-manifest','gen17-join-receipt','all-scope-receipt-manifest','collision-join-receipt','collision-join-independent','cpu-duty','run-root','shared-lock','lease')
OPTIONAL=('feasibility','feasibility-review','cache','cache-receipt','cache-independent','new-admission')
MODES=('feasibility','prepare','train','export','dev')


def parse():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--mode',choices=MODES,required=True);p.add_argument('--seed',type=int,choices=g.SEEDS);p.add_argument('--lease-sha',required=True)
 for k in COMMON:p.add_argument('--'+k,type=Path,required=True)
 for k in OPTIONAL:p.add_argument('--'+k,type=Path)
 a=p.parse_args();required=set()if a.mode=='feasibility' else set(OPTIONAL[:2])if a.mode=='prepare' else set(OPTIONAL)
 g.need({k for k in OPTIONAL if getattr(a,k.replace('-','_')) is not None}==required,'mode-specific independent proofs incomplete or extraneous')
 g.need((a.seed is not None)==(a.mode in ('train','export')),'seed only required for train/export');return a


def replay(row):
 import chess
 b=chess.Board()
 for u in row['history_moves']:
  g.need(not b.is_game_over(claim_draw=False),'continued after terminal');b.push_uci(u)
 g.need(b.is_valid() and not b.is_game_over(claim_draw=False) and not b.is_check() and b.fen(en_passant='fen')==row['true_fen'],'true state differs')
 # Existing AG05 source/history canonical JSON hashing excludes final LF.
 g.need(hashlib.sha256(g.canon(row['history_moves'])[:-1]).hexdigest()==row['history_sha256'],'history digest differs')
 return b


def load_tools(a):
 sys.path.insert(0,str(g.BASE.parents[0]/'e077-data-scale'))
 from bnn_adapter import load_tools
 import importlib,bnn_adapter,scale_plan
 g.need(Path(bnn_adapter.__file__).resolve()==(g.BASE.parents[0]/'e077-data-scale/bnn_adapter.py').resolve() and Path(scale_plan.__file__).resolve()==(g.BASE.parents[0]/'e077-data-scale/scale_plan.py').resolve(),'wrong imported bnn/scale helper')
 nt,ex,pk=load_tools(a.trainer,a.exporter,a.packer)
 for name,want in g.TRAINER_DEPS.items():
  mod=importlib.import_module(Path(name).stem);g.need(Path(mod.__file__).resolve()==(a.trainer.parent/name).resolve() and g.sha(Path(mod.__file__))==want,'wrong imported trainer dependency '+name)
 import numpy as np,torch
 torch.set_num_threads(1);torch.set_num_interop_threads(1)
 g.need(str(torch.__version__)==g.TORCH_VERSION,'exact E096 Torch version changed')
 q=ex.read_btnn(a.gen13);g.need(q.arch==2 and q.hidden==512 and q.scheme==1 and not q.mirrored,'Gen13 architecture differs');return nt,ex,pk,np,torch,q


def fresh_static(rows,q,ex,check):
 out=[]
 for i,r in enumerate(rows):
  if i%16==0:check()
  replay(r);out.append(int(ex.ref_cp_fen(q,r['true_fen'])))
 check();return out


def canonical_prob(base,t20,t40,np):
 import differential_target as dt
 g.need(Path(dt.__file__).resolve()==(g.BASE/'differential_target.py').resolve() and g.sha(Path(dt.__file__))==g.TARGET,'wrong imported canonical differential target')
 pr=dt.differential_target(base,t20,t40);ind=np.asarray([g.metric.target(int(b),int(a),int(c))[1]for b,a,c in zip(base,t20,t40)],dtype=np.float64)
 g.need(np.isfinite(pr).all() and np.max(np.abs(pr-ind))<=5e-16 and np.array_equal(pr.astype('<f4'),ind.astype('<f4')),'canonical target/independent FP parity mismatch')
 return pr


def feasibility(a,rows,q,ex,np,check):
 g.ensure_space(a.run_root,2);z=fresh_static(rows,q,ex,check);u=[r['raw_cp20']for r in rows];v=[r['raw_cp40']for r in rows];r=[r['raw_cp200']for r in rows];ids=[x['id']for x in rows];games=[x['game_id']for x in rows];pr=canonical_prob(z,u,v,np)
 result=g.metric.algebraic_feasibility(ids,games,z,u,v,r);check()
 out=dict(schema='BT-DIFF-QUARANTINE-ALGEBRAIC-FEASIBILITY-v1',n=len(rows),fresh_rows_sha256=g.sha(a.fresh_rows),fresh_independent_sha256=g.sha(a.fresh_independent),metric_sha256=g.METRIC,target_sha256=g.TARGET,gen13_sha256=g.GEN13,ordered_static_cp_sha256=g.digest(z),ordered_common_ids_sha256=g.digest(ids),metrics=result,scope='fresh quarantine development-only, unlearned algebraic target; never Elo or training release',training_authorized=False,champion_approved=False,production_approved=False)
 g.write_once(a.run_root/'FEASIBILITY.json',g.canon(out),256*1024);print(json.dumps(out,sort_keys=True));return result['pass_algebraic_only']


def prepare(a,P,R,packs,pair,nt,ex,pk,np,torch,q,check):
 g.ensure_space(a.run_root,2,cache_pending=True)
 H=g.readj(a.history);A=g.readj(a.label20);C=g.readj(Path(a.bundle)/'LABELS40.jsonl')
 def mapid(v):
  g.need(len({r['id']for r in v})==len(v),'duplicate old label/history IDs');return {r['id']:r for r in v}
 H,A,C=map(mapid,(H,A,C));T=[r for r in pair if r['split']=='train'];g.need([r['id']for r in T]==P['train'],'train-only scope/order differs')
 p20=Path(packs[20000])/'train-000.btd';p40=Path(packs[40000])/'train-000.btd';b20=p20.read_bytes();b40=p40.read_bytes();g.need(len(b20)==len(b40)==32*g.NTRAIN,'exact byte count')
 # Use original frozen raw labels, not clipped labels as provenance or a new estimate.
 base=[];t20=[];t40=[];d=[]
 for i,p in enumerate(T):
  if i%16==0:check()
  id=p['id'];h,u,v=H[id],A[id],C[id];r20=b20[i*32:(i+1)*32];r40=b40[i*32:(i+1)*32]
  g.need(h['split']=='train' and h['game_sha256']==p['game_id'] and h['history_sha256']==p['state_id'] and h['canonical_sha256']==p['canonical_id'] and h['game_index']==p['game_index'] and u['status']==v['status']=='accepted' and u['actual_nodes']==20000 and v['actual_nodes']==40000 and u['depth']>=2 and v['depth']>=2 and h['raw_cp']==u['score'] and type(u['score'])is int and type(v['score'])is int and abs(u['score'])<31872 and abs(v['score'])<31872,'raw train-label/state binding differs')
  g.need(hashlib.sha256(r20).hexdigest()==p['record20_sha256'] and hashlib.sha256(r40).hexdigest()==p['record40_sha256'] and r20[26]==r40[26]==255,'frozen train record/WDL mismatch')
  board=replay(h)
  for rec,raw in ((r20,u['score']),(r40,v['score'])):
   score=int.from_bytes(rec[24:26],'little',signed=True);gid=int.from_bytes(rec[28:32],'little');g.need(int(g.metric.clip(raw,1000))==score and gid==p['game_index'] and pk.pack_board(board,score,255,gid)==rec,'exact FEN and clipped-label packed parity differs')
  t20.append(u['score']);t40.append(v['score']);base.append(int(ex.ref_cp_fen(q,h['true_fen'])));d.append(dict(id=id,game_id=p['game_id'],record20_sha256=p['record20_sha256'],record40_sha256=p['record40_sha256'],base_integer_cp=base[-1],raw_cp20=t20[-1],raw_cp40=t40[-1]))
 # Compare separate packed batched integer path with true-FEN path, full train.
 for start in range(0,len(T),128):
  check();rec=torch.from_numpy(np.frombuffer(b40[start*32:min(start+128,len(T))*32],dtype=np.uint8).copy().reshape(-1,32));dec=nt.decode(rec,2,1,need_classical=False);got=ex.quantised_cp_batch(q,dec).tolist();g.need(got==base[start:start+len(got)],'packed-vs-FEN integer parity differs')
 pr=canonical_prob(base,t20,t40,np)
 for r,v in zip(d,pr):r.update(target_f64_hex=float(v).hex(),target_f32_le_hex=g.fp32(v))
 g.check_cache_rows(d,T);data=b''.join(g.canon(r)for r in d);check();g.ensure_space(a.run_root,2,cache_pending=True)
 cache=a.run_root/'TRAIN-PROBABILITIES.jsonl';g.write_once(cache,data,g.CACHE_CAP)
 receipt=dict(schema='BT-DIFF-QUARANTINE-TRAIN-CACHE-v1',scope='TRAIN_ONLY',rows=g.NTRAIN,cache_sha256=g.sha(cache),byte_count=len(data),old_admission_sha256=g.ADMISSION,matched_plan_sha256=g.PLAN,paired_order_sha256=g.PAIR,pack20_manifest_sha256=g.PACK20,pack40_manifest_sha256=g.PACK40,metric_sha256=g.METRIC,target_sha256=g.TARGET,gen13_sha256=g.GEN13,feasibility_sha256=g.sha(a.feasibility),feasibility_review_sha256=g.sha(a.feasibility_review),fresh_independent_sha256=g.sha(a.fresh_independent),ordered_train_ids_sha256=g.digest(P['train']),no_fresh_rows_in_cache=True,no_model_feedback=True,train_only=True,training_authorized=False,champion_approved=False,production_approved=False,full_integer_static_fen_packed_parity=g.NTRAIN,ordered_static_cp_sha256=g.digest(base))
 g.write_once(a.run_root/'TRAIN-CACHE-RECEIPT.json',g.canon(receipt),256*1024);g.ensure_space(a.run_root,2);print(json.dumps(receipt,sort_keys=True))


def arm_paths(a,seed):
 return a.run_root/f'seed{seed}-differential'

def cfg_extra(a):return dict(differential_target_kind='AG01_QUARANTINE_PAIRED_PROBABILITY_DELTA_V1',differential_cache_sha256=g.sha(a.cache),differential_metric_sha256=g.METRIC,differential_admission_sha256=g.sha(a.new_admission))
def full_cfg(a,torch,seed):
 return dict(hidden=512,seed=seed,batch=128,epochs=8,lr=3e-5,lr_final_ratio=.1,weight_decay=0.0,**{'lambda':0.0},qat=True,bucket_scheme=1,init_checkpoint_sha256=g.INIT,pack_manifest_sha256=g.PACK40,train_shard_limit=0,arch='BT-A2',device_type='cpu',torch=str(torch.__version__),**cfg_extra(a))
def check_final(a,seed,torch,L=None):
 o=arm_paths(a,seed);f=o/'FINAL-TRAIN-RECEIPT.json';r=g.read(f);cfg=full_cfg(a,torch,seed);ck=o/'checkpoint.pt'
 g.need(not o.is_symlink() and g.sha(ck)==r['checkpoint_sha256'] and g.read(o/'config.json')==cfg and r['seed']==seed and r['steps']==g.STEPS and r['exposures']==g.EXPOSURES and len(r['epoch_order_sha256'])==g.EPOCHS and r['cache_sha256']==g.sha(a.cache) and r['new_admission_sha256']==g.sha(a.new_admission) and r['metric_sha256']==g.METRIC and set(p.name for p in o.glob('*.pt'))=={'checkpoint.pt'},'new final optimizer receipt invalid')
 if L is not None:g.need(L.get('checkpoint_sha256')==g.sha(ck) and L.get('train_receipt_sha256')==g.sha(f),'export lease not pinned to final checkpoint')
 return r

def check_export(a,seed,torch):
 r=check_final(a,seed,torch);o=arm_paths(a,seed);f=o/'FINAL-EXPORT-RECEIPT.json';x=g.read(f);b=o/'final-research.bnn'
 g.need(x['seed']==seed and x['file_sha256']==g.sha(b) and x['checkpoint_sha256']==r['checkpoint_sha256'] and x['trained_steps']==g.STEPS and x['cache_sha256']==g.sha(a.cache) and x['new_admission_sha256']==g.sha(a.new_admission) and x['metric_sha256']==g.METRIC and x['train_receipt_sha256']==g.sha(o/'FINAL-TRAIN-RECEIPT.json') and x['fidelity_export_grid']['positions']==g.NDEV and x['fidelity_export_grid']['max_abs_cp']<=1.1 and x['engine_cross_check']['positions']==16 and x['engine_cross_check']['mismatches']==0 and x['champion_approved']is False and x['production_approved']is False,'candidate export proof mismatch')
 return b,g.sha(f)

def storage(a,which,torch):
 sys.path.insert(0,str(g.BASE.parents[0]/'e077-storage-guard'))
 import checkpoint_store
 g.need(Path(checkpoint_store.__file__).resolve()==(g.BASE.parents[0]/'e077-storage-guard/checkpoint_store.py').resolve(),'wrong imported storage guard')
 return checkpoint_store.Store(arm_paths(a,which),a.shared_lock,g.mc.CHECKPOINT_CAP,(),dataforge_active=False,export_cap=g.mc.EXPORT_CAP,other_reserved_bytes=g.mc.BASE_RESERVE+(g.SEEDS.index(83)-g.SEEDS.index(which))*(g.mc.CHECKPOINT_CAP+g.mc.EXPORT_CAP)+g.mc.CUSHION)

def train(a,P,packs,cache,nt,torch,L,check):
 import torch_adapter
 g.need(Path(torch_adapter.__file__).resolve()==(g.BASE.parents[0]/'e077-storage-guard/torch_adapter.py').resolve(),'wrong imported optimizer state adapter');save_full_state=torch_adapter.save_full_state
 seed=a.seed;out=arm_paths(a,seed);index=g.SEEDS.index(seed)
 if index:
  b,r=check_export(a,79,torch);g.need(L.get('prior_seed79_export_receipt_sha256')==r,'second fixed seed needs durable predecessor receipt')
 g.need(not out.exists() and not out.is_symlink(),'existing arm STOP; no deletion/retry overwrite; root separate approved recovery only')
 g.ensure_space(a.run_root,2-index);out.mkdir(mode=0o700,exist_ok=False);st=storage(a,seed,torch)
 with st.locked():st.preflight()
 records=(Path(packs[40000])/'train-000.btd').read_bytes();cfg=full_cfg(a,torch,seed);tracker=adapter.install(nt,torch,records,[r['target_f32_le_hex']for r in cache],cfg_extra(a),seed,g.BATCH,g.EPOCHS,check,lambda:g.check_cpu_duty(a))
 # Preserve original E096 fixed compute recipe exactly; not resume, not early/best.
 current=out/'checkpoint.pt';done=False;oldlr=nt.lr_scaled
 def guarded_lr(*args,**kw):check();return oldlr(*args,**kw)
 def guarded_save(obj,path):
  nonlocal done
  check();g.need(Path(path).resolve()==current.resolve(),'extra/model-only save prohibited')
  step=obj['step']
  if step!=g.STEPS or done:return
  g.need(not current.exists(),'final checkpoint already present');tracker.finish();result=save_full_state(st,obj,cfg,lambda n:n==g.STEPS);done=True;g.write_once(out/'FINAL-CHECKPOINT-STORAGE-RECEIPT.json',g.canon(result),256*1024)
 nt.lr_scaled=guarded_lr;nt.atomic_save=guarded_save
 sys.argv=[str(a.trainer),'--pack',str(packs[40000]),'--out',str(out),'--arch','2','--bucket-scheme','1','--hidden','512','--epochs','8','--batch','128','--lr','3e-5','--lr-final-ratio','.1','--weight-decay','0','--wdl-lambda','0','--seed',str(seed),'--device','cpu','--threads','1','--qat','--init-checkpoint',str(a.init),'--log-every',str(g.STEPS//4),'--stop-after-steps',str(g.STEPS)]
 nt.main();check();s=torch.load(current,map_location='cpu',weights_only=True);track=tracker.finish()
 # Independently derive exact original permutation schedule (no model/data reads).
 expected=[]
 for epoch in range(g.EPOCHS):
  ix=torch.randperm(g.NTRAIN,generator=torch.Generator().manual_seed(seed*1000003+epoch)).tolist();expected.append(hashlib.sha256(b''.join(struct.pack('<I',i)for i in ix)).hexdigest())
 g.need(track['epoch_order_sha256']==expected,'actual exposure order differs from exact E096 deterministic recipe')
 g.need(done and s['step']==g.STEPS and s['config']==cfg and bool(s['optimizer']['state']) and all(int(v['step'])==g.STEPS for v in s['optimizer']['state'].values()) and set(x.name for x in out.glob('*.pt'))=={'checkpoint.pt'},'actual final full optimizer proof incomplete')
 r=dict(schema='BT-DIFF-QUARANTINE-FINAL-TRAIN-v1',seed=seed,checkpoint_sha256=g.sha(current),new_admission_sha256=g.sha(a.new_admission),cache_sha256=g.sha(a.cache),metric_sha256=g.METRIC,pack_manifest_sha256=g.PACK40,steps=track['steps'],exposures=track['exposures'],epoch_order_sha256=track['epoch_order_sha256'],validation_telemetry='absolute40k old full dev only, no selection',scope='research only; separate export and dev gates required')
 g.write_once(out/'FINAL-TRAIN-RECEIPT.json',g.canon(r),256*1024);print(json.dumps(r,sort_keys=True))

def export(a,P,packs,pair,nt,ex,pk,torch,L,check):
 from bnn_adapter import export_verified
 seed=a.seed;out=arm_paths(a,seed);r=check_final(a,seed,torch,L);cfg=full_cfg(a,torch,seed);history={r['id']:r for r in g.readj(a.history)};byid={r['id']:r for r in pair};fens=[]
 for id in P['validation'][:16]:
  h=history[id];p=byid[id];g.need(h['split']=='validation' and h['game_sha256']==p['game_id'] and h['game_index']==p['game_index'] and h['canonical_sha256']==p['canonical_id'] and h['history_sha256']==p['state_id'],'original dev FEN proof mismatch');fens.append({'id':id,'fen':h['true_fen']})
 g.need(not (out/'FINAL-EXPORT-RECEIPT.json').exists(),'existing export receipt STOP');val=nt.load_split(packs[40000],'validation');g.need(len(val)==g.NDEV,'full old matched Q3 dev count changed');st=storage(a,seed,torch)
 x=export_verified(st,cfg,g.STEPS,val,fens,a.engine,nt,ex,pk,False,P['validation'],check,r['checkpoint_sha256']);x.update(seed=seed,plan_sha256=g.PLAN,new_admission_sha256=g.sha(a.new_admission),cache_sha256=g.sha(a.cache),metric_sha256=g.METRIC,train_receipt_sha256=g.sha(out/'FINAL-TRAIN-RECEIPT.json'),scope='fixed final candidate research only; header original pack SHA, target cache/lease in checkpoint and export receipt; no Elo/Champion');g.write_once(out/'FINAL-EXPORT-RECEIPT.json',g.canon(x),256*1024);print(json.dumps(x,sort_keys=True))


def dev(a,rows,ex,q,torch,L,check):
 g.ensure_dev_space(a.run_root);exports=[check_export(a,s,torch)for s in g.SEEDS];g.need(L.get('candidate_export_receipt_sha256')==[x[1]for x in exports] and L.get('candidate_bnn_sha256')==[g.sha(x[0])for x in exports],'actual dev lease not pinned to both final candidates')
 z=fresh_static(rows,q,ex,check);F=g.read(a.feasibility);g.need(g.digest(z)==F['ordered_static_cp_sha256'],'fresh Gen13 static scores changed from feasibility')
 def scores(path):
  qnet=ex.read_btnn(path);return fresh_static(rows,qnet,ex,check)
 control=[scores(a.control_root/f'seed{s}-teacher40000'/'final-research.bnn')for s in g.SEEDS];cand=[scores(x[0])for x in exports]
 result=g.metric.candidate_dev_contrasts([r['id']for r in rows],[r['game_id']for r in rows],z,control,cand,[r['raw_cp200']for r in rows]);check()
 output=dict(schema='BT-DIFF-QUARANTINE-RESEARCH-DEV-GATE-v1',fresh_rows_sha256=g.sha(a.fresh_rows),fresh_independent_sha256=g.sha(a.fresh_independent),metric_sha256=g.METRIC,cache_sha256=g.sha(a.cache),new_admission_sha256=g.sha(a.new_admission),candidate_bnn_sha256=[g.sha(x[0])for x in exports],candidate_export_receipt_sha256=[x[1]for x in exports],result=result,scope='fresh developmental proxy only, no actual games/Elo; no matches or promotion automatically authorized',champion_approved=False,production_approved=False,match_authorized=False)
 g.ensure_dev_space(a.run_root);g.write_once(a.run_root/'FRESH-DEV-GATE.json',g.canon(output),256*1024);print(json.dumps(output,sort_keys=True))


def main():
 a=parse();codes=g.code_pins();g.require_new_roots(a);bind=g.lease_bind(a,codes);L=g.verify_lease(a,bind);g.verify_external_timeout(a);g.check_cpu_duty(a)
 def check():
  g.mc.check_live(L,a.lease,a.lease_sha);g.check_cpu_duty(a)
 # Separate nonblocking process lock; Store's existing checkpoint lock handles disk transactions.
 process_lock=a.shared_lock.with_name(a.shared_lock.name+'.diff-process');fd=os.open(process_lock,os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW,0o600)
 try:
  g.need(stat.S_ISREG(os.fstat(fd).st_mode),'nonregular process lock');fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
  P,R,packs,pair,refs=g.verify_old(a);rows=g.verify_fresh(a,pair,refs);check()
  # Freeze output locations across phases; no user-supplied arbitrary alternate cache/result.
  for attr,name in [('feasibility','FEASIBILITY.json'),('cache','TRAIN-PROBABILITIES.jsonl'),('cache_receipt','TRAIN-CACHE-RECEIPT.json')]:
   x=getattr(a,attr,None)
   if x is not None:g.need(x.resolve()==(a.run_root/name).resolve(),'not original immutable stage output')
  if a.mode!='feasibility':g.verify_feasibility(a,bind,rows)
  cache=g.verify_cache(a,pair,P)if a.mode in ('train','export','dev') else None
  # No tensor/model materialization occurs before mode-specific provenance and lease gates.
  if a.mode=='feasibility':g.ensure_space(a.run_root,2);g.need(not (a.run_root/'FEASIBILITY.json').exists(),'prior feasibility result immutable')
  if a.mode=='prepare':g.ensure_space(a.run_root,2,cache_pending=True);g.need(not (a.run_root/'TRAIN-PROBABILITIES.jsonl').exists()and not (a.run_root/'TRAIN-CACHE-RECEIPT.json').exists(),'prior cache immutable')
  if a.mode=='train':g.ensure_space(a.run_root,2-g.SEEDS.index(a.seed));g.need(not arm_paths(a,a.seed).exists(),'prior training arm immutable')
  if a.mode=='export':
   st=storage(a,a.seed,None)
   with st.locked():st.preflight()
  if a.mode=='dev':g.ensure_dev_space(a.run_root);g.need(not (a.run_root/'FRESH-DEV-GATE.json').exists(),'prior dev result immutable')
  nt,ex,pk,np,torch,q=load_tools(a);g.need(all(pk.verify_pack(p)['rows']=={'train':g.NTRAIN,'validation':g.NDEV}for p in packs.values()),'actual BTDATA1 pack verify failed');check()
  if a.mode=='feasibility':return feasibility(a,rows,q,ex,np,check)
  if a.mode=='prepare':return prepare(a,P,R,packs,pair,nt,ex,pk,np,torch,q,check)
  if a.mode=='train':
   sys.path.insert(0,str(g.BASE.parents[0]/'e077-storage-guard'));return train(a,P,packs,cache,nt,torch,L,check)
  if a.mode=='export':return export(a,P,packs,pair,nt,ex,pk,torch,L,check)
  return dev(a,rows,ex,q,torch,L,check)
 finally:os.close(fd)


if __name__=='__main__':
 # Explicit nonzero algebraic stop; immutable FAIL receipt remains for reporting.
 sys.exit(3 if main() is False else 0)
