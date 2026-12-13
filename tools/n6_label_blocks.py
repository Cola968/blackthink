#!/usr/bin/env python3
"""Experimental direct native relabeling, fresh TT per full FEN.
Dynamic work queue, exact input identity and durable immutable block receipts.
Does not pack labels, select training rows, or replace a running campaign.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor, wait, FIRST_COMPLETED
import hashlib
from itertools import islice
import json
import os
from pathlib import Path
import subprocess
import tempfile
import time

def sha(path):
    with open(path,"rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()

def replace_retry(src,dst):
    for attempt in range(8):
        try:
            os.replace(src,dst);return
        except PermissionError:
            if attempt==7:raise
            time.sleep(min(.5,.01*2**attempt))

def durable(path,data):
    fd,tmp=tempfile.mkstemp(prefix=path.name+".",suffix=".tmp",dir=path.parent)
    try:
        with os.fdopen(fd,"wb") as f:
            f.write(data);f.flush();os.fsync(f.fileno())
        replace_retry(tmp,path)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)

def block_iter(path,size):
    previous=-1
    with open(path,"rb") as f:
        for index in range(2**63):
            lines=list(islice(f,size))
            if not lines:return
            ids=[]
            for line in lines:
                if not line.endswith(b"\n"):raise ValueError("input line not newline terminated")
                a,sep,fen=line.rstrip(b"\r\n").partition(b"\t")
                if not sep or not a.isdigit() or int(a)<=previous or not fen:
                    raise ValueError("input IDs must be strictly increasing")
                previous=int(a);ids.append(previous)
            yield index,ids,b"".join(lines)

def validate(raw,ids):
    lines=raw.splitlines()
    if not raw.endswith(b"\n") or len(lines)!=len(ids):
        raise ValueError("incomplete native block")
    for line,expected in zip(lines,ids):
        i,s,d,m,n=line.decode("ascii").split("\t")
        kind,score=s.split()
        if int(i)!=expected or kind not in ("cp","mate") or int(d)<1 or int(n)<1 or len(m) not in (4,5):
            raise ValueError("wrong ID or malformed search result")
        int(score)

def run_block(a,index,ids,job,config_sha):
    path=a.out/f"block-{index:09}.tsv"
    receipt=path.with_suffix(".json")
    job_sha=hashlib.sha256(job).hexdigest()
    if receipt.exists():
        r=json.loads(receipt.read_text())
        data=path.read_bytes()
        if r!={"config_sha256":config_sha,"job_sha256":job_sha,"rows":len(ids),"labels_sha256":hashlib.sha256(data).hexdigest()}:
            raise ValueError(f"receipt mismatch {index}")
        validate(data,ids)
        return len(ids),0
    # A previous interruption may have left uncommitted output; replace only
    # after regenerating the identical immutable jobs with fresh TT per row.
    native=getattr(a,"native_workers",1)
    cmd=[str(a.engine),"label-parallel" if native>1 else "label-batch",str(a.net),
         str(a.nodes),str(a.hash),getattr(a,"policy","fresh")]
    if native>1:cmd.append(str(native))
    proc=subprocess.run(cmd,input=job,capture_output=True,timeout=a.timeout)
    if proc.returncode:
        raise RuntimeError(f"native worker block {index} exit {proc.returncode}: {proc.stderr[-1000:]!r}")
    validate(proc.stdout,ids)
    durable(path,proc.stdout)
    r={"config_sha256":config_sha,"job_sha256":job_sha,"rows":len(ids),
       "labels_sha256":hashlib.sha256(proc.stdout).hexdigest()}
    durable(receipt,(json.dumps(r,sort_keys=True)+"\n").encode())
    return len(ids),len(ids)

def apply_tuning(a):
    report=json.loads(a.tune_report.read_text())
    expected={"engine_sha256":sha(a.engine),"net_sha256":sha(a.net),"input_sha256":sha(a.input),
              "nodes":a.nodes,"hash_per_worker":a.hash,"policy":a.policy}
    if any(report.get(k)!=v for k,v in expected.items()):raise ValueError("tuner configuration mismatch")
    w=report["measured_winner"]
    if w not in report["results"] or w["kind"] not in ("processes","threads") or not 1<=w["workers"]<=16:
        raise ValueError("invalid tuner winner")
    if len(w["rates"])<2 or min(w["rates"])<=0:raise ValueError("insufficient repeated measurement")
    a.workers=w["workers"] if w["kind"]=="processes" else 1
    a.native_workers=w["workers"] if w["kind"]=="threads" else 1
    print(json.dumps({"selected_execution":w}),flush=True)

def campaign(a):
    if getattr(a,"tune_report",None):apply_tuning(a)
    native=getattr(a,"native_workers",1)
    if not 1<=native<=16 or (native>1 and (a.workers!=1 or native*a.hash>4096)):
        raise ValueError("native mode needs one supervisor worker and <=4096 MiB total TT")
    if not 1<=a.workers<=16 or not 1<=a.block<=10000 or not 1<=a.hash<=1024 or not 1<=a.nodes or not 1<=a.timeout:
        raise ValueError("invalid limits")
    a.out.mkdir(parents=True,exist_ok=True)
    lock=a.out/"owner.lock";lock.mkdir()
    try:
        cfg={"schema":"native-fen-fresh-v1","engine_sha256":sha(a.engine),"net_sha256":sha(a.net),
             "input_sha256":sha(a.input),"nodes":a.nodes,"hash":a.hash,"block_rows":a.block,"policy":getattr(a,"policy","fresh")}
        data=(json.dumps(cfg,sort_keys=True)+"\n").encode()
        mf=a.out/"manifest.json"
        if mf.exists() and mf.read_bytes()!=data:raise ValueError("resume config mismatch")
        if not mf.exists():
            if any(a.out.glob("block-*")):raise ValueError("orphaned block without manifest")
            durable(mf,data)
        digest=hashlib.sha256(data).hexdigest()
        total=new=blocks=0; start=time.perf_counter()
        limit=getattr(a,"max_blocks",0)
        jobs=iter(block_iter(a.input,a.block))
        if limit:jobs=iter(islice(jobs,limit))
        pending=set()
        with ThreadPoolExecutor(max_workers=a.workers) as pool:
            def fill():
                while len(pending)<a.workers*2:
                    try:i,ids,raw=next(jobs)
                    except StopIteration:return
                    pending.add(pool.submit(run_block,a,i,ids,raw,digest))
            fill()
            while pending:
                done,pending=wait(pending,return_when=FIRST_COMPLETED)
                for f in done:
                    n,k=f.result();total+=n;new+=k;blocks+=1
                print(json.dumps({"blocks":blocks,"verified_rows":total,"new_rows":new,
                        "new_rows_s":round(new/max(.001,time.perf_counter()-start),1)}),flush=True)
                fill()
        if not total:raise ValueError("empty job file")
        if any(sha(p)!=cfg[k] for p,k in ((a.input,"input_sha256"),(a.engine,"engine_sha256"),(a.net,"net_sha256"))):
            raise ValueError("input or pinned teacher changed during campaign; quarantine results")
        report={"state":"quarantine-prefix-complete" if limit else "quarantine-labels-complete","verified_rows":total,"new_rows":new,"blocks":blocks,
                "config_sha256":digest,"release_approved":False}
        # A prefix is usable only with explicit matching selection indices;
        # never impersonate a complete campaign or a complete training pack.
        report["prefix_blocks"]=limit or None
        name=f"prefix-{blocks:09}.json" if limit else "complete.json"
        durable(a.out/name,(json.dumps(report,indent=2)+"\n").encode())
        return report
    finally:
        lock.rmdir()

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("engine","net","input","out"):
        p.add_argument("--"+name,type=lambda s:Path(s).resolve(),required=True)
    for name,value in (("workers",12),("block",500),("nodes",40000),("hash",16),("timeout",300)):
        p.add_argument("--"+name,type=int,default=value)
    p.add_argument("--tune-report",type=Path,help="apply measured winner for this pinned input/teacher")
    p.add_argument("--native-workers",type=int,default=1,help="shared-network native threads; use --workers 1")
    p.add_argument("--policy",choices=("fresh","fresh-sparse"),default="fresh")
    p.add_argument("--max-blocks",type=int,default=0,help="verified prefix only; 0=whole input; extend same immutable campaign later")
    p.add_argument("--execute",action="store_true")
    p.add_argument("--exclusive-cpu-confirmed",action="store_true")
    a=p.parse_args()
    if a.max_blocks<0:p.error("max-blocks must be nonnegative")
    if not (a.execute and a.exclusive_cpu_confirmed):
        p.error("requires explicit execution and exclusive CPU; do not overlap production jobs")
    print(json.dumps(campaign(a)),flush=True)
if __name__=="__main__":main()
