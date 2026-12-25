#!/usr/bin/env python3
"""Read-only preflight proposal: separate fresh pilot; never launches a job."""
import argparse,hashlib,json,math,os,re
from pathlib import Path
from storage_preflight import evaluate
TRAINER_RESERVE=512*1024**2  # measured E075 dir ~313 MiB; reserve independently rounded up
COORDINATOR_RESERVE=128*1024**2 # separate build/receipt/log growth guard
KNOWN_COMPACT_BYTES=4225948/3483 # E070 lossless raw compact representation, *not* full job cost
RECEIPTS=("own_prior_positions_and_game_paths","claude_actual_full_path_replay","kaggle_external600_prior15_actual",
          "eight_local_sealed_holdout_ids","global_cross_cloud_join","fresh_fixed_node_holdout","fresh_time_holdout",
          "fresh_split_and_quota_contract","pinned_teacher_source_binary_net","writer_actual_filesystem_smoke",
          "e075_finished_and_artifacts_safe","coordinator_exclusive_lease")
def check(ok,msg):
    if not ok: raise ValueError(msg)
def caps(total,free,arms,used_train=0,used_dev=0,other_growth=0):
    check(type(used_train)is int and 0<=used_train<=12000,"bad train count")
    check(type(used_dev)is int and 0<=used_dev<=3000,"bad dev count")
    check(type(other_growth)is int and other_growth>=0,"other growth invalid")
    d=evaluate(12000,3000,total,free,used_train+used_dev,TRAINER_RESERVE+COORDINATOR_RESERVE+other_growth,arms)
    d.update({"trainer_reserve_bytes":TRAINER_RESERVE,"coordinator_reserve_bytes":COORDINATOR_RESERVE,
              "other_pending_growth_bytes":other_growth,"observed_compact_only_bytes_per_row":KNOWN_COMPACT_BYTES,
              "compact_projection_not_full_cost_bytes":math.ceil((15000-used_train-used_dev)*KNOWN_COMPACT_BYTES),
              "train_remaining":12000-used_train,"dev_remaining":3000-used_dev,"headroom_bytes":free-d["required_free_bytes"]})
    return d
def sha(p):
    h=hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda:f.read(65536),b""):h.update(b)
    return h.hexdigest()
def evidence(root,manifest):
    # This proves receipt bytes only; a matching hash is not a substantive gate PASS.
    # No historical or training status can be promoted by this program.
    result={}
    for k in RECEIPTS:
        rec=manifest.get(k)
        if not isinstance(rec,dict) or set(rec)!={"path","sha256"}:result[k]="MISSING";continue
        rel=Path(rec["path"]); digest=rec["sha256"]
        if rel.is_absolute() or ".." in rel.parts or not isinstance(digest,str) or not re.fullmatch("[0-9a-f]{64}",digest):
            result[k]="BAD_REFERENCE";continue
        p=root/rel
        try:
            if any((root/Path(*rel.parts[:i])).is_symlink() for i in range(1,len(rel.parts)+1)) or not p.is_file():
                result[k]="INVALID_FILE";continue
            if p.stat().st_size>8*1024**2: result[k]="RECEIPT_TOO_LARGE";continue
            result[k]="BYTE_HASH_OK_NOT_GATE_PASS" if sha(p)==digest else "SHA_MISMATCH"
        except OSError:result[k]="UNREADABLE"
    return result
def result(total,free,arms,used_train=0,used_dev=0,other_growth=0,receipt_results=None):
    d=caps(total,free,arms,used_train,used_dev,other_growth)
    e=receipt_results or {k:"MISSING" for k in RECEIPTS}
    check(set(e)==set(RECEIPTS),"receipt coverage incomplete")
    d.update({"run_id":"AG05-FRESH-PILOT-PREFLIGHT-20261225T1953Z","receipts":e,
              "status":"BLOCK_STORAGE" if d["status"]=="BLOCK_STORAGE" else
                "BLOCK_MISSING_RECEIPTS" if any(v!="BYTE_HASH_OK_NOT_GATE_PASS" for v in e.values()) else "BLOCK_PENDING_SUBSTANTIVE_REVIEW",
              "generation_permitted":False,"training_authorized":False,
              "historical_gate_weakened":False,"new_stage_only":True})
    return d
def selftest():
    t=20*1024**3; f=4*1024**3
    assert result(t,f,2)["status"]=="BLOCK_MISSING_RECEIPTS"
    assert result(t,2*1024**3,2)["status"]=="BLOCK_STORAGE"
    assert result(t,f,3)["required_free_bytes"]>result(t,f,2)["required_free_bytes"]
    assert result(t,f,2,4000,1000)["train_remaining"]==8000
    assert result(t,f,2,other_growth=2*1024**3)["status"]=="BLOCK_STORAGE"
    assert result(t,f,2,receipt_results={k:"BYTE_HASH_OK_NOT_GATE_PASS" for k in RECEIPTS})["status"]=="BLOCK_PENDING_SUBSTANTIVE_REVIEW"
    for a,b in [(-1,0),(12001,0),(0,3001)]:
        try:result(t,f,2,a,b)
        except ValueError:pass
        else:raise RuntimeError("invalid counters accepted")
    return {"tests":9,"status":"PASS","training_authorized":False}
def main():
    p=argparse.ArgumentParser();p.add_argument("--root",type=Path);p.add_argument("--manifest",type=Path);p.add_argument("--arms",type=int,choices=(2,3),default=2)
    p.add_argument("--sealed-train",type=int,default=0);p.add_argument("--sealed-dev",type=int,default=0);p.add_argument("--other-growth",type=int,default=0)
    p.add_argument("--selftest",action="store_true");a=p.parse_args()
    if a.selftest:print(json.dumps(selftest(),sort_keys=True));return
    check(a.root is not None,"root required");root=a.root.resolve(strict=True)
    s=os.statvfs(root);e=None
    if a.manifest:
        m=a.manifest.resolve(strict=True);check(m.is_file() and m.stat().st_size<=1024**2,"manifest invalid")
        e=evidence(m.parent,json.loads(m.read_text()))
    print(json.dumps(result(s.f_blocks*s.f_frsize,s.f_bavail*s.f_frsize,a.arms,a.sealed_train,a.sealed_dev,a.other_growth,e),sort_keys=True))
    raise SystemExit(2) # fail closed: preflight alone never authorizes fresh job
if __name__=="__main__":main()
