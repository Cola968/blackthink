"""Fail closed unless this isolated trainer is in exact synthetic smoke or
explicit coordinator-leased fresh E070 research. No production path."""
import hashlib,json,math,shutil
from datetime import datetime,timezone
from pathlib import Path
import torch
from rank_objective import game_indices,eligible,VERSION
E070_GATE_SHA='f2c741c5085365c2d9d2206b5a3d78cbe5556b629103ca00feddee88bf692d5b'
PACK80_SHA='e5f14c54fea5d9b60267939b05a348a581395e359eb32fc57ffdbe98781e9852'
GEN13_INIT_SHA='864a4da005f1c06396519f22e6cbaa62f48cb6e0744cc6c6ab987c6ebc23893a'
def sha(p):
 with open(p,'rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def fail(msg):raise SystemExit("AG01 rank research gate rejects: "+msg)
def guard(args):
 m=Path(args.pack)/'manifest.json'
 if not m.exists():fail("pack manifest absent")
 manifest=json.loads(m.read_text())
 if args.rank_weight not in (0.,.25) or args.device!='cpu' or args.threads!=1 or args.arch!=2 or args.bucket_scheme!=1 or not args.qat or args.wdl_lambda!=0:
  fail("unsupported rank research config; CPU1, A2 scheme1 QAT/WDL0, weight 0 or fixed .25")
 if any([args.residual,args.freeze_teacher_hidden,args.teacher_bnn,args.load_init_optimizer,args.virtual_features,args.ema,args.warmup_steps,args.stream_chunk_rows,args.resident_chunk_shuffle,args.train_shard_limit,args.lr_plateau_patience,args.early_stop_patience]):
  fail("unmatched nondefault recipe")
 if args.rank_synthetic_only:
  if args.rank_lease_receipt or not manifest.get('synthetic_only') or not manifest.get('not_project_data') or args.init_checkpoint or args.hidden!=16 or args.epochs>4 or manifest['rows']['train']>128:
   fail("synthetic smoke requires known synthetic pack, no initial project weights, H16 <=4ep")
  return
 # This branch is never exercised by AG01 without an actual current lease.
 if not args.rank_lease_receipt:fail("coordinator-issued current lease absent")
 if args.hidden!=512 or args.batch!=128 or args.epochs!=16 or args.seed not in (79,83) or args.lr!=3e-5 or args.lr_final_ratio!=.1 or args.weight_decay!=0 or not args.init_checkpoint:
  fail("only exact matched E070 candidate recipe")
 receipt=Path(args.rank_lease_receipt)
 if not receipt.exists():fail("lease file absent")
 lease=json.loads(receipt.read_text())
 required={'agent_id':'BT-AG01','scope':'E070_FRESH_ONLY_RANK_RESEARCH','coordinator':'Ram Dotman','research_training_authorized':True,'production_approved':False,'champion_approved':False,'global_historical_clearance':False,'gate_sha256':E070_GATE_SHA,'pack_manifest_sha256':PACK80_SHA,'init_checkpoint_sha256':GEN13_INIT_SHA,'steps':368,'max_threads':1,'rank_weight':args.rank_weight}
 if any(lease.get(k)!=v for k,v in required.items()) or not lease.get('run_id') or not lease.get('machine_lease_id') or lease.get('seed')!=args.seed:fail("lease scope mismatch")
 try:
  now=datetime.now(timezone.utc);exp=datetime.fromisoformat(lease['expires_utc'].replace('Z','+00:00'))
  if exp<=now:fail("lease expired")
 except (KeyError,ValueError,TypeError):fail("lease expiry invalid")
 gate=Path(lease.get('gate_path',''))
 if not gate.is_file() or sha(gate)!=E070_GATE_SHA or sha(m)!=PACK80_SHA or sha(args.init_checkpoint)!=GEN13_INIT_SHA:fail("exact bound source/gate/init mismatch")
 g=json.loads(gate.read_text())
 if not g.get('quality_gate') or g.get('production_gate_approved') or g.get('champion_approved') or g.get('global_historical_clearance') or manifest.get('production_gate_approved') is not False or manifest.get('champion_approved') is not False or not manifest.get('isolated_fresh_E070'):fail("research gate flags mismatch")
 if shutil.disk_usage(Path(args.out).parent).free<1536*1024**2:fail("free storage below conservative 1.5 GiB guard")

def preflight(args,train_data,decode):
 if args.rank_weight==0:return {'rank_weight':0}
 # All completed batches predicted with EXACT original torch permutation.
 n=train_data.shape[0];buckets=decode(train_data,args.arch,args.bucket_scheme,need_classical=False)['bucket'];games=game_indices(train_data)
 total=peers=minimum=0;single=0
 for ep in range(args.epochs):
  g=torch.Generator().manual_seed(args.seed*1000003+ep)
  perm=torch.randperm(n,generator=g)
  for off in range(0,(n//args.batch)*args.batch,args.batch):
   ix=perm[off:off+args.batch];bb=buckets[ix];gg=games[ix];count=((bb[:,None]==bb[None,:])&(gg[:,None]!=gg[None,:])).sum(1)
   ok=int((count>0).sum());total+=len(ix);peers+=ok;single+=len(ix)-ok
   if ok*20<len(ix)*19:fail("actual shuffle encounters batch below 95% peer coverage")
 if total<1 or peers*100<total*99:fail("actual shuffle total peer coverage below 99%")
 return dict(rank_weight=args.rank_weight,objective_version=VERSION,planned_anchor_exposures=total,pairable_anchors=peers,unpaired_anchors=single)
