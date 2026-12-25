#!/usr/bin/env python3
"""Read-only preflight for a proposed, NOT released/leased, fresh-only DataForge stage.
A positive storage result is never a training gate or a job lease.
Use before coordinator start and at every shard boundary; generation must stop if BLOCK.
"""
import argparse,json,os,math
from pathlib import Path
ROW_BYTES=8192 # Conservative round-up E050+E070 observed 5803.23 B/retained row x1.3
THIRD_ARM_BYTES=3072 # Additional conservative intermediate 40k evidence allowance; actual new cost unmeasured
SHARD_ROWS=4096
MIN_FLOOR=2*1024**3 # 2 GiB conservative reserve; never shrink to enable a run
RECEIPT_RESERVE=16*1024**2
STAGES={"pilot":(12000,3000),"100k":(100000,25000),"500k":(500000,125000),"1m":(1000000,250000)}
def require(ok, msg):
    if not ok: raise ValueError(msg)
def evaluate(train,dev,total,free,already=0,staged_extra=0,arms=2):
    for n in (train,dev,total,free,already,staged_extra):
        require(type(n) is int and n>=0,"non-integer/negative resource value")
    require(train>0 and dev>0 and total>0 and free<=total,"invalid target/filesystem")
    require(type(arms) is int and arms in (2,3),"matched label-arm count must be 2 or 3")
    row_bytes=ROW_BYTES+(THIRD_ARM_BYTES if arms==3 else 0)
    require(already<=train+dev,"accepted exceeds target")
    require(dev>=math.ceil(train/4),"insufficient held-out dev target")
    floor=max(MIN_FLOOR,math.ceil(total*0.10))
    remaining=train+dev-already
    # Include one incoming shard + independent verified archive temp and receipt slack.
    cap=remaining*row_bytes+2*SHARD_ROWS*row_bytes+RECEIPT_RESERVE+staged_extra
    required=floor+cap
    ok=free>=required
    return dict(status="STORAGE_PRECHECK_OK_NOT_LEASE" if ok else "BLOCK_STORAGE",
        generation_permitted=False,training_authorized=False,free_bytes=free,total_bytes=total,
        floor_bytes=floor,remaining_rows=remaining,planned_increment_cap_bytes=cap,
        required_free_bytes=required,shortfall_bytes=max(0,required-free),
        train_target=train,validation_target=dev,max_shard_rows=SHARD_ROWS,
        estimated_budget_bytes_per_row=row_bytes,arms=arms,estimates_not_guarantees=True)
def selftest():
    t=20*1024**3
    assert evaluate(12000,3000,t,968*1024**2)["status"]=="BLOCK_STORAGE"
    assert evaluate(12000,3000,t,3*1024**3)["status"]=="STORAGE_PRECHECK_OK_NOT_LEASE"
    assert evaluate(100000,25000,t,3*1024**3)["status"]=="BLOCK_STORAGE"
    assert evaluate(12000,3000,t,3*1024**3,already=4096)["remaining_rows"]==10904
    assert evaluate(12000,3000,t,3*1024**3,staged_extra=2*1024**3)["status"]=="BLOCK_STORAGE"
    for args in [(12000,1,t,t),(0,3000,t,t),(12000,3000,t,t+1),(12000,3000,t,t,15001)]:
        try:evaluate(*args)
        except ValueError:pass
        else:raise RuntimeError("negative input accepted")
    assert evaluate(12000,3000,t,3*1024**3,arms=3)["planned_increment_cap_bytes"] > evaluate(12000,3000,t,3*1024**3)["planned_increment_cap_bytes"]
    return {"status":"PASS","tests":10,"generation_permitted":False,"training_authorized":False}
def main():
    p=argparse.ArgumentParser()
    p.add_argument("--root",type=Path)
    p.add_argument("--stage",choices=STAGES)
    p.add_argument("--already",type=int,default=0,help="verified sealed rows only, not attempted/partial")
    p.add_argument("--staged-extra",type=int,default=0,help="other pending file growth, bytes")
    p.add_argument("--arms",type=int,choices=(2,3),default=2)
    p.add_argument("--selftest",action="store_true");a=p.parse_args()
    if a.selftest:print(json.dumps(selftest(),sort_keys=True));return
    require(a.root is not None and a.stage is not None,"root and stage required")
    sv=os.statvfs(a.root); train,dev=STAGES[a.stage]
    result=evaluate(train,dev,sv.f_blocks*sv.f_frsize,sv.f_bavail*sv.f_frsize,a.already,a.staged_extra,a.arms)
    print(json.dumps(result,sort_keys=True))
    raise SystemExit(2 if result["status"]=="BLOCK_STORAGE" else 0)
if __name__=="__main__":main()
