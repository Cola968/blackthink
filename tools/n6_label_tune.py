#!/usr/bin/env python3
"""Measure exact fixed-node generation throughput for processes vs shared NNUE.
Requires idle CPU. No production writes, no automatic switch or training.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib,json,statistics,subprocess,time
from pathlib import Path
from n6_label_blocks import validate

def invoke(exe,net,policy,hash_mb,rows,native=1,nodes=40000):
    command=[str(exe),"label-parallel" if native>1 else "label-batch",str(net),str(nodes),str(hash_mb),policy]
    if native>1:command.append(str(native))
    r=subprocess.run(command,input=b"".join(rows),capture_output=True,check=True,timeout=600)
    validate(r.stdout,[int(row.split(b"\t")[0]) for row in rows])
    return r.stdout
def trial(a,rows,kind,n,ref):
    t=time.perf_counter()
    if kind=="threads":data=invoke(a.engine,a.net,a.policy,a.hash,rows,n,a.nodes)
    else:
        size=(len(rows)+n-1)//n
        parts=[rows[i:i+size] for i in range(0,len(rows),size)]
        with ThreadPoolExecutor(max_workers=n) as pool:
            data=b"".join(pool.map(lambda p:invoke(a.engine,a.net,a.policy,a.hash,p,1,a.nodes),parts))
    dt=time.perf_counter()-t
    if data!=ref:raise ValueError(f"{kind}/{n} differs from single-worker baseline")
    return dt

def tune(a):
    from itertools import islice
    before={"engine":digest(a.engine),"net":digest(a.net),"input":digest(a.input)}
    with a.input.open("rb") as f: rows=list(islice(f,a.rows))
    if len(rows)<max(a.workers)*4:raise ValueError("too few positions")
    ref=invoke(a.engine,a.net,a.policy,a.hash,rows,1,a.nodes)
    configs=[(kind,n) for n in a.workers for kind in ("processes","threads")]
    samples={x:[] for x in configs}
    for r in range(a.repeats):
        order=configs if r%2==0 else configs[::-1]
        for kind,n in order:
            dt=trial(a,rows,kind,n,ref);samples[kind,n].append(len(rows)/dt)
            print(json.dumps({"kind":kind,"workers":n,"rows":len(rows),"rows_s":len(rows)/dt}),flush=True)
    results=[{"kind":k,"workers":n,"rates":rs,"median_rows_s":statistics.median(rs),"worst_rows_s":min(rs)}
             for (k,n),rs in samples.items()]
    winner=max(results,key=lambda x:x["median_rows_s"])
    if before!={"engine":digest(a.engine),"net":digest(a.net),"input":digest(a.input)}:
        raise ValueError("teacher/input changed during tuning")
    report={"engine_sha256":before["engine"],"net_sha256":before["net"],"input_sha256":before["input"],"job_sha256":hashlib.sha256(b"".join(rows)).hexdigest(),
            "policy":a.policy,"nodes":a.nodes,"hash_per_worker":a.hash,"rows":len(rows),"results":results,
            "measured_winner":winner,"release_approved":False}
    return report
def digest(p):
    with p.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("engine","net","input","out"):p.add_argument("--"+name,type=Path,required=True)
    p.add_argument("--workers",nargs="+",type=int,default=[4,8,12,16])
    p.add_argument("--rows",type=int,default=1000);p.add_argument("--repeats",type=int,default=2)
    p.add_argument("--nodes",type=int,default=40000);p.add_argument("--hash",type=int,default=16)
    p.add_argument("--policy",choices=("fresh","fresh-sparse"),default="fresh")
    p.add_argument("--exclusive-cpu-confirmed",action="store_true")
    a=p.parse_args()
    if not a.exclusive_cpu_confirmed:p.error("requires exclusive CPU")
    if a.out.exists():p.error("refusing to overwrite report")
    if not(1<=a.rows<=10000 and 2<=a.repeats<=6 and 1<=min(a.workers)<=max(a.workers)<=16
           and 1<=a.hash<=1024 and max(a.workers)*a.hash<=4096 and a.nodes>0):p.error("invalid limits")
    a.engine=a.engine.resolve();a.net=a.net.resolve()
    print(json.dumps(report:=tune(a),indent=2))
    a.out.write_text(json.dumps(report,indent=2)+"\n")
if __name__=="__main__":main()
