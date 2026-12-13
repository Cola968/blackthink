#!/usr/bin/env python3
"""Build a pinned GCC (including MinGW GCC) O3/LTO/PGO teacher candidate.
Profile only generated/own training positions, never heldout tests.
Each profile build and its performance gate are isolated. No deploy.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import time

SOURCES=("main","uci","search","position","movegen","see","tt","eval","evaluator","nnue","sha256")
def sha(p):
    with p.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def run(cmd,**kw):
    return subprocess.run([str(x) for x in cmd],check=True,**kw)
def jobs(path):
    data=path.read_bytes()
    if not data or not data.endswith(b"\n"):raise ValueError("empty/incomplete jobs")
    ids=[]
    for line in data.splitlines():
        i,fen=line.split(b"\t",1)
        if not i.isdigit() or len(fen.split())!=6:raise ValueError("expected ID TAB full FEN")
        ids.append(int(i))
    if any(a>=b for a,b in zip(ids,ids[1:])):raise ValueError("non-increasing ids")
    return data,len(ids)
def labels(exe,net,raw,n,policy="fresh",hash_mb=16,nodes=40000):
    t=time.perf_counter()
    r=run([exe,"label-batch",net,nodes,hash_mb,policy],input=raw,capture_output=True,timeout=900)
    dt=time.perf_counter()-t
    lines=r.stdout.splitlines()
    if len(lines)!=n or any(x.split(b"\t",1)[0]!=y.split(b"\t",1)[0] for x,y in zip(lines,raw.splitlines())):
        raise ValueError("label output incomplete")
    return r.stdout,dt
def compile_engine(a,folder,flags,output):
    # Reuse exact object paths for -fprofile-generate/-fprofile-use.
    folder.mkdir(parents=True,exist_ok=True)
    obj=[folder/(x+".o") for x in SOURCES]
    common=[a.compiler,"-std=c++20","-O3","-DNDEBUG","-pthread","-march="+a.arch,"-I"+str(a.src),*flags]
    for name,o in zip(SOURCES,obj):
        run([*common,"-c",a.src/(name+".cpp"),"-o",o])
    run([*common,*obj,*(["-Wl,--stack,33554432"] if os.name=="nt" else []),"-o",output])
def build(a):
    if a.out.exists():raise FileExistsError(a.out)
    train,nt=jobs(a.profile);test,nv=jobs(a.verify)
    # Exact FEN exclusion between compiler training and speed/parity test.
    if {x.split(b"\t",1)[1] for x in train.splitlines()} & {x.split(b"\t",1)[1] for x in test.splitlines()}:
        raise ValueError("profile/verification overlap")
    files=sorted(p for p in a.src.iterdir() if p.suffix in (".cpp",".hpp"))
    source={p.name:sha(p) for p in files}
    inputs={str(p):sha(p) for p in (a.net,a.profile,a.verify)}
    a.out.mkdir(parents=True)
    suffix=".exe" if os.name=="nt" else ""
    base=a.out/("baseline"+suffix); lto=a.out/("lto"+suffix); pgo=a.out/("pgo"+suffix)
    profile_dir=a.out/"profiles";profile_dir.mkdir()
    flags=["-flto"]
    compile_engine(a,a.out/"obj-baseline",[],base)
    compile_engine(a,a.out/"obj-lto",flags,lto)
    gen=["-fprofile-generate="+str(profile_dir)]
    use=["-fprofile-use="+str(profile_dir),"-fprofile-correction","-Werror=missing-profile","-Werror=coverage-mismatch"]
    compile_engine(a,a.out/"obj-pgo",flags+gen,pgo)
    # Instrumented and final program use the same path; generated data lives
    # outside the object folder so it survives the second build.
    labels(pgo,a.net,train,nt,a.policy,a.hash,a.nodes)
    if not list(profile_dir.rglob("*.gcda")):raise ValueError("no PGO counters")
    compile_engine(a,a.out/"obj-pgo",flags+use,pgo)
    results={}
    for policy in ("fresh","retain"):
        ref,t=labels(base,a.net,test,nv,policy,a.hash,a.nodes)
        for tag,exe in (("lto",lto),("pgo",pgo)):
            times=[]
            for e in (base,exe,exe,base):
                data,dt=labels(e,a.net,test,nv,policy,a.hash,a.nodes)
                if data!=ref:raise ValueError(f"{tag}/{policy}: fixed-node parity failed")
                times.append(dt)
            results[tag+"/"+policy]={"ABBA_seconds":times,"ratio":(times[0]+times[3])/(times[1]+times[2]),"exact_rows":nv*4}
    if any(sha(p)!=source[p.name] for p in files) or any(sha(Path(p))!=v for p,v in inputs.items()):
        raise ValueError("input modified")
    report={"compiler":run([a.compiler,"--version"],capture_output=True,text=True).stdout.splitlines()[0],
            "arch":a.arch,"flags":{"baseline":["-O3"],"lto":["-O3","-flto"],"pgo":["-O3","-flto","profile-use"]},
            "source":source,"inputs":inputs,"profile_rows":nt,"verify_rows":nv,"nodes":a.nodes,
            "binaries":{x.name:sha(x) for x in (base,lto,pgo)},"measurements":results,
            "release_approved":False}
    (a.out/"report.json").write_text(json.dumps(report,indent=2)+"\n")
    return report
def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("src","net","profile","verify","out"):
        p.add_argument("--"+name,type=lambda s:Path(s).resolve(),required=True)
    p.add_argument("--compiler",default="g++")
    p.add_argument("--arch",default="znver3")
    p.add_argument("--policy",choices=("fresh","retain"),default="fresh")
    p.add_argument("--nodes",type=int,default=40000);p.add_argument("--hash",type=int,default=16)
    p.add_argument("--exclusive-cpu-confirmed",action="store_true");p.add_argument("--own-profile-confirmed",action="store_true")
    a=p.parse_args()
    if not(a.exclusive_cpu_confirmed and a.own_profile_confirmed):p.error("requires exclusive CPU and own non-holdout profile")
    if a.nodes<1 or not 1<=a.hash<=1024 or not shutil.which(a.compiler):p.error("invalid configuration/compiler")
    print(json.dumps(build(a),indent=2))
if __name__=="__main__":main()
