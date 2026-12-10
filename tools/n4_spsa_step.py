#!/usr/bin/env python3
"""One resumable, frozen SPSA iteration using existing paired Python match runner.
Plan creates commands, update consumes completed JSONL; no background jobs.
"""
import argparse
import hashlib
import json
from pathlib import Path
import os
import random
import re
import subprocess
import sys

N4_SHA="f2a1afaa4a646ea7fb82253fcf739df46c3cc4bed052e522c620b616851b53d1"

def sha(p):
    with open(p,"rb") as f: return hashlib.file_digest(f,"sha256").hexdigest()
def write(p,x):
    with p.open("x",encoding="utf-8") as f: json.dump(x,f,indent=2);f.write("\n")
def uci(binary):
    if os.name=="nt":
        import ctypes
        ctypes.windll.kernel32.SetErrorMode(0x0001 | 0x0002)
    s=subprocess.run([binary],input="uci\nquit\n",text=True,capture_output=True,timeout=10,check=True).stdout
    if "uciok" not in s.splitlines(): raise ValueError("UCI handshake failed")
    return {m.group(1):tuple(map(int,m.groups()[1:])) for m in re.finditer(r"^option name (.+?) type spin default (-?\d+) min (-?\d+) max (-?\d+)$",s,re.M)},s

def arms(params,theta,iteration,n,seed):
    rng=random.Random(seed+iteration)
    plus,minus,delta,steps={},{},{},{}
    for p in params:
        name=p["name"];lo,hi=p["min"],p["max"]
        c=max(1,p["c_end"]*(n/(iteration+1))**.101)
        # Keep both perturbations inside bounds. Realized displacement, not nominal c, is used.
        mid=min(hi-c,max(lo+c,theta[name])) if hi-lo>=2*c else (hi+lo)/2
        sign=rng.choice((-1,1))
        plus[name]=max(lo,min(hi,round(mid+sign*c)))
        minus[name]=max(lo,min(hi,round(mid-sign*c)))
        delta[name]=(plus[name]-minus[name])/2
        if not delta[name]: raise ValueError("zero perturbation")
        steps[name]=p["r_end"]*p["c_end"]**2*(n/(iteration+1))**.602
    return plus,minus,delta,steps

def updated(plan,records):
    pairs=plan["pairs"]
    if len(records)!=pairs or set(x["idx"] for x in records)!=set(range(pairs)):
        raise ValueError("incomplete or duplicate pairs")
    for x in records:
        points=x["game_points"]
        if x["forfeits"] or len(points)!=2 or any(p not in (0,.5,1) for p in points) or round(sum(points)*2)!=x["penta"]:
            raise ValueError("invalid or forfeited pair")
        if x["adjudication"]!=plan["adjudication"]:
            raise ValueError("draw rules incompatible")
    # Plus-minus contrast, normalized to [-1,1]; central finite difference.
    contrast=sum(sum(x["game_points"])-1 for x in records)/pairs
    theta={}
    for p in plan["parameters"]:
        name=p["name"]
        theta[name]=max(p["min"],min(p["max"],plan["theta"][name]+plan["steps"][name]*contrast/plan["delta"][name]))
    return {"theta":theta,"contrast":contrast,"iteration":plan["iteration"]+1,"campaign":plan["campaign"]}

def plan(a):
    config=json.loads(a.config.read_text())
    opts,output=uci(str(a.binary.resolve()))
    fixed=dict(x.split("=",1) for x in a.fixed)
    if set(fixed)&{"EvalFile","Hash","Threads","SyzygyPath","OwnBook","Ponder","EvalMode"}: raise ValueError("reserved option")
    for k,v in fixed.items():
        if k not in opts or not opts[k][1]<=int(v)<=opts[k][2]: raise ValueError("unsupported fixed option "+k)
    params=[]
    for p in config["groups"][a.group]:
        if "requires" in p and fixed.get(p["requires"])!="1": continue
        name=p["name"]
        if name not in opts or not opts[name][1]<=p["min"]<=p["start"]<=p["max"]<=opts[name][2] or name in fixed:
            raise ValueError("invalid UCI parameter "+name)
        params.append(p)
    if not params: raise ValueError("no enabled parameter")
    if sha(a.net)!=N4_SHA: raise ValueError("wrong N4 net")
    # Require explicit load acknowledgement; no silent classical fallback.
    handshake=subprocess.run([str(a.binary.resolve())],input=f"uci\nsetoption name EvalFile value {a.net.resolve()}\nisready\nquit\n",text=True,capture_output=True,check=True,timeout=30).stdout
    if "info string EvalFile loaded: hidden 256" not in handshake.splitlines() or "readyok" not in handshake.splitlines(): raise ValueError("N4 load failed")
    campaign={"group":a.group,"fixed":fixed.copy(),"inputs":{str(p.resolve()):sha(p) for p in (a.binary,a.net,a.config,a.openings,a.runner)}}
    theta={p["name"]:p["start"] for p in params}
    iteration=0
    if a.previous:
        prev=json.loads(a.previous.read_text())
        if prev["campaign"] != campaign: raise ValueError("campaign changed")
        theta=prev["theta"];iteration=prev["iteration"]
        if set(theta)!={p["name"] for p in params}: raise ValueError("parameter set changed")
    n=config["iterations"]
    if not 0<=iteration<n: raise ValueError("iteration limit")
    plus,minus,delta,steps=arms(params,theta,iteration,n,config["seed"])
    pairs=config["pairs_per_iteration"]
    lines=list(dict.fromkeys(l.strip() for l in a.openings.read_text().splitlines() if l.strip() and not l.lstrip().startswith("#")))
    # Disjoint opening blocks across all iterations.
    random.Random(config["seed"]).shuffle(lines)
    if len(lines)<n*pairs: raise ValueError("insufficient unique opening lines for disjoint blocks")
    a.out.mkdir(parents=True,exist_ok=False)
    book=a.out/"openings.txt"
    book.write_text("\n".join(lines[iteration*pairs:(iteration+1)*pairs])+"\n")
    state=a.out/"pairs.jsonl"
    fixed.update({"EvalFile":str(a.net.resolve()),"Hash":"128"})
    for k,v in (("Threads","1"),("SyzygyPath",""),("OwnBook","false"),("Ponder","false"),("EvalMode","nnue")):
        if f"option name {k} type " in output: fixed[k]=v
    runner=a.runner.resolve()
    # Read actual runner's policy constant rather than invent a version.
    code=runner.read_text()
    m=re.search(r'^ADJUDICATION_VERSION\s*=\s*["\']([^"\']+)["\']',code,re.M)
    if not m or "claim_draw=False" not in code: raise ValueError("unsupported draw contract")
    command=[sys.executable,str(runner),"--candidate",str(a.binary.resolve()),"--baseline",str(a.binary.resolve()),
             "--tc",config["time_control"],"--openings",str(book.resolve()),"--max-pairs",str(pairs),
             "--concurrency",str(a.concurrency),"--no-sprt-stop","--state",str(state.resolve()),"--pgn",str((a.out/"games.pgn").resolve())]
    for flag,arm in (("--cand-opt",plus),("--base-opt",minus)):
        for k,v in (fixed|arm).items(): command.extend([flag,f"{k}={v}"])
    paths=[a.binary,a.net,a.config,a.openings,runner,book]
    write(a.out/"plan.json",{"campaign":campaign,"iteration":iteration,"theta":theta,"parameters":params,"plus":plus,"minus":minus,"delta":delta,"steps":steps,
                             "pairs":pairs,"adjudication":m.group(1),"command":command,"sha256":{str(p.resolve()):sha(p) for p in paths}})
    print(json.dumps(command))

def main():
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest="action",required=True)
    b=sub.add_parser("plan")
    for k in ("config","binary","net","runner","openings","out"): b.add_argument("--"+k,type=Path,required=True)
    b.add_argument("--group",help="group from the selected config",required=True)
    b.add_argument("--fixed",action="append",default=[])
    b.add_argument("--previous",type=Path)
    b.add_argument("--concurrency",type=int,default=6)
    b.add_argument("--exclusive-resources",action="store_true",required=True)
    u=sub.add_parser("update");u.add_argument("directory",type=Path)
    r=sub.add_parser("run");r.add_argument("directory",type=Path);r.add_argument("--exclusive-resources",action="store_true",required=True)
    a=p.parse_args()
    if a.action=="plan": plan(a)
    else:
        d=a.directory;pl=json.loads((d/"plan.json").read_text())
        if any(sha(p)!=v for p,v in pl["sha256"].items()): raise ValueError("inputs changed")
        if a.action=="run":
            if (d/"next.json").exists(): raise ValueError("iteration already updated")
            subprocess.run(pl["command"],check=True)
            return
        rows=[json.loads(l) for l in (d/"pairs.jsonl").read_text().splitlines()]
        write(d/"next.json",updated(pl,rows))
if __name__=="__main__":main()
