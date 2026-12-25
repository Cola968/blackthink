#!/usr/bin/env python3
"""Strict narrow adapter for the pinned original trainer. No train on import.
Only train minibatch receives a precomputed immutable probability target by
original permutation indices; all original features/order/optimizer logic and
validation telemetry are unchanged. Existing nt.targets remains default branch.
"""
import ast,hashlib,inspect,math,struct

TARGET_KEY='bt_diff_probability'
CFG_INSERT='    # optional, default-off knobs: keys are added only when used so existing run directories keep an identical config'
DECODE_INSERT='        d = decode(rec, args.arch, args.bucket_scheme, need_classical=args.residual)'
TARGET_INSERT='    soft = torch.sigmoid(d["score"] / SCALE)'
LOSS_INSERT='        loss.backward()'
DUTY_SRC='''    def read_duty():
        try:
            d = json.loads(duty_file.read_text(encoding="utf-8-sig"))
            if time.time() > float(d["valid_until"]): return 1.0
            return min(1.0, max(0.0, float(d["duty"])))
        except Exception:
            return 1.0'''
DUTY_REPLACEMENT='    def read_duty():\n        return _bt_cpu_duty()'

def need(ok,msg):
 if not ok:raise ValueError(msg)

def source_adapter(train_src,target_src):
 need(train_src.count(CFG_INSERT)==1 and train_src.count(DECODE_INSERT)==1 and target_src.count(TARGET_INSERT)==1 and train_src.count(LOSS_INSERT)==1 and train_src.count(DUTY_SRC)==1,'pinned trainer adapter point changed')
 # Unlike replacing BTDATA1 score bytes or inverse-logit rounding, attach p* directly.
 train_src=train_src.replace(CFG_INSERT,'    cfg.update(_bt_diff_cfg)\n'+CFG_INSERT).replace(DECODE_INSERT,DECODE_INSERT+'\n        d["'+TARGET_KEY+'"] = _bt_diff_batch(epoch,k,batch_idx,rec,d,stream_rows,resident,frozen)').replace(LOSS_INSERT,'        if not torch.isfinite(loss):\n            raise RuntimeError("nonfinite differential loss")\n'+LOSS_INSERT).replace(DUTY_SRC,DUTY_REPLACEMENT)
 target_src=target_src.replace(TARGET_INSERT,'    if "'+TARGET_KEY+'" in d:\n        return _bt_diff_targets(d,lam)\n'+TARGET_INSERT)
 ast.parse(train_src);ast.parse(target_src)
 return train_src,target_src

class ExposureTracker:
 """Independent per-epoch permutation membership check, not an RNG replacement."""
 def __init__(self,n,batch,epochs):
  need(n>0 and batch>0 and n%batch==0 and epochs>0,'complete full batch policy');self.n=n;self.batch=batch;self.epochs=epochs;self.steps=n//batch;self.total=0;self.epoch=-1;self.seen=set();self.hashes=[];self._h=None
 def take(self,epoch,k,idx):
  need(epoch==self.total//self.steps and k==self.total%self.steps and len(idx)==self.batch and epoch<self.epochs,'batch schedule mismatch')
  if k==0:
   need(not self.seen or len(self.seen)==self.n,'prior epoch missing exposures');self.seen=set();self._h=hashlib.sha256();self.epoch=epoch
  need(len(set(idx))==len(idx) and all(type(i)is int and 0<=i<self.n and i not in self.seen for i in idx),'duplicate/out-of-range train row exposure')
  for i in idx:self._h.update(struct.pack('<I',i))
  self.seen.update(idx);self.total+=1
  if k==self.steps-1:
   need(len(self.seen)==self.n,'epoch incomplete');self.hashes.append(self._h.hexdigest())
 def finish(self):
  need(self.total==self.steps*self.epochs and len(self.hashes)==self.epochs and len(self.seen)==self.n,'actual full exposures incomplete')
  return dict(steps=self.total,exposures=self.total*self.batch,epoch_order_sha256=list(self.hashes))

def install(nt,torch,records,target_bits,cfg_extra,seed,batch,epochs,check,cpu_duty_check):
 """Install only the exact-source narrow adapter; caller has checked all leases.
 `records` is immutable BTDATA1 original40 in admitted P['train'] order.
 `target_bits` are checked little-endian float32 from independently reviewed cache.
 """
 need(len(records)==32*len(target_bits) and isinstance(records,bytes) and len(target_bits)>0,'immutable record/target binding mismatch')
 need(nt.SCALE==400 and seed in (79,83) and batch==128 and epochs==8,'unsupported recipe')
 train_src,target_src=source_adapter(inspect.getsource(nt.train),inspect.getsource(nt.targets));tracker=ExposureTracker(len(target_bits),batch,epochs)
 probs=[struct.unpack('<f',bytes.fromhex(z))[0]for z in target_bits];need(all(math.isfinite(x)and 0<x<1 for x in probs),'nonfinite/invalid cached target probability')
 targets=torch.tensor(probs,dtype=torch.float32,device='cpu')
 def guarded_batch(epoch,k,idx,rec,d,stream_rows,resident,frozen):
  check();need(not stream_rows and not resident and frozen is None and idx.device.type=='cpu' and rec.device.type=='cpu' and idx.dtype==torch.int64 and rec.dtype==torch.uint8 and tuple(rec.shape)==(batch,32) and d['score'].dtype==torch.float32 and bool(torch.all(d['wdl']==255)),'unexpected alternate shuffle/data/decoded type')
  indices=idx.tolist();tracker.take(epoch,k,indices)
  need(rec.numpy().tobytes()==b''.join(records[i*32:(i+1)*32]for i in indices),'actual batch record bytes do not match frozen permutation indices')
  return targets.index_select(0,idx)
 def guarded_targets(d,lam):
  v=d[TARGET_KEY];need(lam==0.0 and v.dtype==torch.float32 and v.device.type=='cpu' and tuple(v.shape)==tuple(d['score'].shape) and not v.requires_grad and bool(torch.all(torch.isfinite(v))) and bool(torch.all((v>0)&(v<1))),'unexpected target type/shape/WDL/gradient')
  return v
 need(set(cfg_extra)=={'differential_target_kind','differential_cache_sha256','differential_metric_sha256','differential_admission_sha256'},'missing target checkpoint provenance config')
 # Execute in nt original globals so nt.main/validation/loss follow the patched train
 # and targets, without changing any other helper or source file. Lease wrapper is
 # single process; never install twice or call this in an incumbent process.
 ns=nt.__dict__;need(not any(k.startswith('_bt_diff_')for k in ns),'duplicate adapter installation')
 def fixed_cpu_duty():
  check();need(cpu_duty_check()==1.0,'CPU duty override not inert');return 1.0
 ns.update(_bt_diff_cfg=dict(cfg_extra),_bt_diff_batch=guarded_batch,_bt_diff_targets=guarded_targets,_bt_cpu_duty=fixed_cpu_duty)
 exec(compile(target_src,'<pinned-targets-plus-probability-only-branch>','exec'),ns)
 exec(compile(train_src,'<pinned-train-plus-frozen-probability-sidecar>','exec'),ns)
 return tracker
