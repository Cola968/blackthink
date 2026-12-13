#!/usr/bin/env python3
"""Opt-in adaptive training labels. Input: ascending ID TAB easy|hard TAB full FEN.
Only own, preverified TRAIN rows. Never use holdout rows or an active teacher job.
Easy=representative positions; all focused defence/conversion/king/endgame rows hard.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor, wait, FIRST_COMPLETED
import hashlib
import json
import math
from pathlib import Path
import random
import subprocess
import time
from n6_label_blocks import sha, durable, block_iter

AUDIT=0.05
MIN_EARLY=600
MAX_MAE=25.0
MAX_BAD_UPPER=.01
MIN_PROJECTED=1.20
SEED=910417

def identity(a):
    return {"schema":"adaptive-40k-v1","engine":sha(a.engine),"net":sha(a.net),
            "input":sha(a.input),"hash":a.hash,"nodes":40000,"policy":"fresh",
            "audit":AUDIT,"seed":SEED,"profile":getattr(a,"profile","strict")}

def decode_input(raw):
    for line in raw.splitlines():
        i,tier,fen=line.decode("ascii").split("\t",2)
        if tier not in ("easy","hard") or len(fen.split())!=6:raise ValueError("invalid tier/FEN")
        yield int(i),tier,fen

def score(s):
    k,v=s.split()
    if k not in ("cp","mate"):raise ValueError("invalid score")
    return k,int(v)

def parse(raw,expected,mode,profile="strict"):
    rows=[]
    for line, (id,tier,_) in zip(raw.splitlines(),expected):
        fields=line.decode("ascii").split("\t")
        if len(fields)!=10:raise ValueError("wrong field count")
        i,s,d,m,n,t,e,ed,em,en=fields
        if int(i)!=id or t!=tier or int(d)<1 or int(n)<1 or len(m) not in (4,5):raise ValueError("bad result")
        s=score(s);d=int(d);n=int(n);ed=int(ed);en=int(en)
        if ed:
            e=score(e)
            if tier=="hard" or not((4000 if profile=="balanced" else 6000)<=en<=(16000 if profile=="balanced" else 20000)) or ed<(6 if profile=="balanced" else 8) or len(em) not in (4,5):
                raise ValueError("illegal shortcut")
            if mode=="early" and tier=="easy" and (s,d,m,n)!=(e,ed,em,en):
                raise ValueError("early mismatch")
        else:
            if (e,em,en)!=("-","-",0):raise ValueError("bad absent early")
            e=None
        rows.append((s,d,m,n,t,e,ed,em,en))
    if len(rows)!=len(expected) or len(raw.splitlines())!=len(expected) or not raw.endswith(b"\n"):
        raise ValueError("incomplete worker output")
    return rows

def native(a,jobs,mode):
    expected=list(decode_input(jobs))
    # audit is only inserted by the supervisor, never accepted in raw input.
    r=subprocess.run([str(a.engine),"label-adaptive",str(a.net),"40000",str(a.hash),mode,a.profile],
                     input=jobs,capture_output=True,timeout=a.timeout)
    if r.returncode:raise RuntimeError(f"worker failed {r.returncode}: {r.stderr[-1000:]!r}")
    return r.stdout,parse(r.stdout,expected,mode,a.profile)

def wilson_upper(k,n):
    if not n:return 1.
    z=1.96;p=k/n
    return (p+z*z/(2*n)+z*math.sqrt(p*(1-p)/n+z*z/(4*n*n)))/(1+z*z/n)

def metrics(rows):
    early=[r for r in rows if r[5] is not None]
    diffs=[abs(r[0][1]-r[5][1]) if r[0][0]==r[5][0]=="cp" else 32000 for r in early]
    bad=sum(d>=150 for d in diffs)
    full=sum(r[3] for r in rows)
    # audit rows intentionally run to the cap; savings only for non-audited candidates
    saved=sum(max(0,r[3]-r[8]) for r in early)*(1-AUDIT)
    return {"rows":len(rows),"early":len(early),"bad_150cp_or_mate":bad,
            "bad_upper_95":wilson_upper(bad,len(early)),
            "mae_early":sum(diffs)/len(diffs) if diffs else None,
            "move_changes":sum(r[2]!=r[7] for r in early),
            "full_nodes":full,"projected_nodes":round(full-saved),
            "projected_speedup":full/max(1,full-saved)}

def passed(m):
    return (m["early"]>=MIN_EARLY and m["bad_150cp_or_mate"]==0 and
            m["bad_upper_95"]<=MAX_BAD_UPPER and m["mae_early"]<=MAX_MAE and
            m["projected_speedup"]>=MIN_PROJECTED)

def pilot(a):
    # Uniform reservoir over the entire input; fixed recipe, no threshold tuning.
    rng=random.Random(SEED);sample=[];n=0
    before=identity(a)
    for _,_,raw in block_iter(a.input,a.block):
        for row in decode_input(raw):
            n+=1
            if len(sample)<a.pilot_rows:sample.append(row)
            else:
                j=rng.randrange(n)
                if j<a.pilot_rows:sample[j]=row
    sample.sort()
    blocks=[sample[i:i+a.block] for i in range(0,len(sample),a.block)]
    def one(b):
        jobs="".join(f"{i}\t{t}\t{f}\n" for i,t,f in b).encode()
        return native(a,jobs,"shadow")[1]
    start=time.perf_counter()
    with ThreadPoolExecutor(max_workers=a.workers) as pool:
        rows=[r for b in pool.map(one,blocks) for r in b]
    if identity(a)!=before:raise ValueError("teacher/input changed")
    m=metrics(rows)
    report={"config":before,"metrics":m,"sample_rows":len(sample),"total_rows":n,
            "seconds":time.perf_counter()-start,"approved":passed(m)}
    durable(a.gate,(json.dumps(report,indent=2,sort_keys=True)+"\n").encode())
    return report

def audit_id(i,fen):
    return int.from_bytes(hashlib.sha256(f"{SEED}:{i}:{fen}".encode()).digest()[:8],"big")/(2**64)<AUDIT

def run(a):
    cfg=identity(a);gate=json.loads(a.gate.read_text())
    if gate["config"]!=cfg or not gate["approved"] or not passed(gate["metrics"]):
        raise ValueError("matching successful shadow pilot required")
    a.out.mkdir(parents=True,exist_ok=True)
    lock=a.out/"owner.lock";lock.mkdir()
    try:
        manifest={"config":cfg,"gate_sha":sha(a.gate),"block_rows":a.block}
        mf=a.out/"manifest.json";mb=(json.dumps(manifest,sort_keys=True)+"\n").encode()
        if mf.exists() and mf.read_bytes()!=mb:raise ValueError("resume manifest mismatch")
        if not mf.exists():
            if any(a.out.glob("block-*")):raise ValueError("missing manifest")
            durable(mf,mb)
        def one(index,ids,raw):
            expected=list(decode_input(raw))
            expected=[(i,"audit" if tier=="easy" and audit_id(i,f) else tier,f) for i,tier,f in expected]
            jobs="".join(f"{i}\t{t}\t{f}\n" for i,t,f in expected).encode()
            p=a.out/f"block-{index:09}.tsv";r=p.with_suffix(".json")
            job_sha=hashlib.sha256(jobs).hexdigest()
            if r.exists():
                data=p.read_bytes()
                if json.loads(r.read_text())!={"job_sha":job_sha,"sha":hashlib.sha256(data).hexdigest()}:
                    raise ValueError("receipt mismatch")
                rows=parse(data,expected,"early",a.profile)
            else:
                data=subprocess.run([str(a.engine),"label-adaptive",str(a.net),"40000",str(a.hash),"early",a.profile],
                                    input=jobs,capture_output=True,timeout=a.timeout,check=True).stdout
                rows=parse(data,expected,"early",a.profile)
            audits=metrics([x for x in rows if x[4]=="audit"])
            if audits["bad_150cp_or_mate"]:raise ValueError(f"adaptive audit failed in block {index}; quarantine campaign")
            if not r.exists():
                durable(p,data);durable(r,(json.dumps({"job_sha":job_sha,"sha":hashlib.sha256(data).hexdigest()})+"\n").encode())
            return len(rows),sum(x[3] for x in rows),audits
        total=nodes=audited=0; absdiff=0.;start=time.perf_counter()
        jobs=iter(block_iter(a.input,a.block))
        with ThreadPoolExecutor(max_workers=a.workers) as pool:
            pending=set()
            def fill():
                while len(pending)<a.workers:
                    try:i,ids,raw=next(jobs)
                    except StopIteration:return
                    pending.add(pool.submit(one,i,ids,raw))
            fill()
            while pending:
                done,pending=wait(pending,return_when=FIRST_COMPLETED)
                for f in done:
                    n,k,m=f.result();total+=n;nodes+=k
                    audited+=m["early"];absdiff+=(m["mae_early"] or 0)*m["early"]
                    if audited>=100 and absdiff/audited>MAX_MAE:raise ValueError("audit MAE regression; quarantine")
                print(json.dumps({"rows":total,"nodes":nodes,"audit_early":audited,"seconds":time.perf_counter()-start}),flush=True)
                fill()
        if identity(a)!=cfg or sha(a.gate)!=manifest["gate_sha"] or total!=gate["total_rows"]:
            raise ValueError("input/teacher/gate changed or row count mismatch")
        if audited<20 or absdiff/audited>MAX_MAE:
            raise ValueError("insufficient or failed production audits; quarantine")
        report={"state":"quarantine-complete","rows":total,"nodes":nodes,"audit_early":audited,
                "audit_mae":absdiff/audited if audited else None,"release_approved":False}
        durable(a.out/"complete.json",(json.dumps(report,indent=2)+"\n").encode())
        return report
    finally:lock.rmdir()

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("mode",choices=("pilot","run"))
    for name in ("engine","net","input","gate"):p.add_argument("--"+name,type=lambda s:Path(s).resolve(),required=True)
    p.add_argument("--out",type=Path)
    p.add_argument("--profile",choices=("strict","balanced"),default="strict")
    for name,value in (("hash",16),("workers",12),("block",200),("timeout",300),("pilot-rows",5000)):
        p.add_argument("--"+name,type=int,default=value)
    p.add_argument("--execute",action="store_true");p.add_argument("--exclusive-cpu-confirmed",action="store_true")
    p.add_argument("--train-only-confirmed",action="store_true")
    a=p.parse_args()
    if not(a.execute and a.train_only_confirmed and a.exclusive_cpu_confirmed):p.error("requires explicit exclusive CPU and verified train-only input")
    if not(1<=a.workers<=16 and 1<=a.block<=1000 and 1<=a.hash<=1024 and a.timeout>0 and a.pilot_rows>0):p.error("limits")
    if a.mode=="run" and a.out is None:p.error("run needs --out")
    print(json.dumps(pilot(a) if a.mode=="pilot" else run(a)),flush=True)
if __name__=="__main__":main()
