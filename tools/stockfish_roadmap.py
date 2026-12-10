"""Owner-local, one-candidate roadmap. Never changes main or starts background jobs.
Planning only until a confirmed N4 and exclusive Windows resource window exist.
"""
import argparse
import ast
import json
import math
import os
from pathlib import Path
import re
import statistics
import subprocess
import sys

from n4_boost_plan import sha, write_frozen
from n4_boost_execute import bind_match, stage_lock
from n4_rapid_cycle import admitted, frozen_match
from sprt import Stats, ADJUDICATION_VERSION

TOOLS=Path(__file__).resolve().parent
CONFIG=TOOLS.parent/"docs/V0.5/STOCKFISH-ROADMAP-CONFIG.json"
OFF_OPTIONS=("CorrHist","HistGravity","ContHist","LmrHist","LmrAdapt","IIR","LMP",
             "Futility","SEEPrune","Razor","Singular","ProbCut","CaptHist","LmrCut",
             "LmrFrac","Hindsight","DoubleExtensions","SEDouble")
BLOCK_PATTERN=re.compile(r"blackthink|bt_selfplay|lichess.?bot|selfplay|datagen|sprt\.py|fastchess|cutechess|"
                         r"nnue_train|n3_train|n4_boost_execute|n4_rapid_cycle|n4.*supervisor|milestone.*watch|"
                         r"callgrind|valgrind|stockfish_roadmap\.py|spsa|n4_nps",re.I)


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def runner_gate(path=TOOLS/"sprt.py"):
    tree=ast.parse(Path(path).read_text(encoding="utf-8"))
    labels=[kw.value for n in ast.walk(tree) if isinstance(n,ast.Call)
            for kw in n.keywords if kw.arg=="claim_draw"]
    if not labels or any(not isinstance(x,ast.Constant) or x.value is not False for x in labels):
        raise ValueError("SPRT runner must use claim_draw=False exclusively")
    if ADJUDICATION_VERSION!="actual-threefold-100-halfmoves-v1":
        raise ValueError("unsupported draw contract")
    return sha(path)


def run(argv,**kwargs):
    return subprocess.run([str(x) for x in argv],check=True,text=True,**kwargs)


def windows_status():
    if os.name!="nt":
        return {"known":False,"quiet":False,"reason":"not the owner Windows PC"}
    script=("ConvertTo-Json -Compress -Depth 4 -InputObject @{"
            "processes=@(Get-CimInstance Win32_Process -ErrorAction Stop | Select-Object ProcessId,ParentProcessId,Name,CommandLine);"
            "cpu=@(Get-CimInstance Win32_Processor -ErrorAction Stop | Select-Object -ExpandProperty LoadPercentage)}")
    try:
        p=run(["powershell.exe","-NoProfile","-NonInteractive","-Command",script],
              capture_output=True,timeout=30)
        data=json.loads(p.stdout)
        procs={int(x["ProcessId"]):x for x in data["processes"]}
        # Exclude only the current call chain, never other agents or supervisors.
        ancestors=set();pid=os.getpid()
        while pid in procs and pid not in ancestors:
            ancestors.add(pid);pid=int(procs[pid]["ParentProcessId"])
        blocked=[]
        for pid,x in procs.items():
            if pid in ancestors:continue
            name=x.get("Name") or "";cmd=x.get("CommandLine") or ""
            if BLOCK_PATTERN.search(name+" "+cmd):
                blocked.append({"pid":pid,"name":name})
            elif "python" in name.lower() and not cmd:
                blocked.append({"pid":pid,"name":name,"reason":"unknown Python command"})
        gpu=run(["nvidia-smi","--query-gpu=utilization.gpu","--format=csv,noheader,nounits"],
                capture_output=True,timeout=15)
        util=[int(x.strip()) for x in gpu.stdout.splitlines() if x.strip()]
        jobs=run(["nvidia-smi","--query-compute-apps=pid,process_name","--format=csv,noheader"],
                 capture_output=True,timeout=15)
        compute=[line for line in jobs.stdout.splitlines() if line.strip()]
        cpu=data["cpu"]
        if not cpu or any(x is None for x in cpu) or not util:
            raise ValueError("incomplete resource readings")
        return {"known":True,"quiet":not blocked and not compute and max(cpu)<=20 and max(util)<=5,
                "blocked":blocked,"cpu_load":cpu,"gpu_utilization":util,"gpu_jobs":compute}
    except (OSError,ValueError,KeyError,subprocess.SubprocessError) as e:
        return {"known":False,"quiet":False,"reason":str(e)}


def require_quiet(attested):
    if not attested:raise ValueError("operator must reserve resources against future automatic starts")
    report=windows_status()
    if not report["known"] or not report["quiet"]:
        raise RuntimeError("resource conflict or unknown: "+json.dumps(report))
    return report


def git(tree,*args):
    return run(["git","-C",tree,*args],capture_output=True).stdout.strip()


def clean_commit(tree):
    if git(tree,"status","--porcelain","--untracked-files=no"):
        raise ValueError("tracked source changes in worktree")
    return git(tree,"rev-parse","HEAD")


def prepare_tree(repo,base,step,out):
    runner_gate()
    cfg=read(CONFIG)
    if step not in ("avx2","movegen","search_carrier"):
        raise ValueError("source-only preparation supports the pinned source candidates")
    if out.exists():raise ValueError("new worktree path required")
    base_sha=git(repo,"rev-parse","--verify",base+"^{commit}")
    source=cfg["candidate_sources"][step]
    git(repo,"rev-parse","--verify",source+"^{commit}")
    git(repo,"worktree","add","--detach",str(out),base_sha)
    if step in ("avx2","movegen"):
        git(out,"cherry-pick","-n",source)
    else:
        common=git(out,"merge-base",base_sha,source)
        # Import only the search/UCI port, not Claude's legacy runner, NNUE,
        # generator settings, or any defaults in the rest of his branch.
        diff=run(["git","-C",out,"diff","--binary",common,source,"--",
                  "src/search.cpp","src/search.hpp","src/uci.cpp","src/uci.hpp"],
                 capture_output=True).stdout
        if not diff:raise ValueError("empty carrier patch")
        run(["git","-C",out,"apply","--3way","--index","-"],input=diff)
    git(out,"commit","-m","Roadmap isolated "+step+" from "+source[:12])
    result={"step":step,"base":base_sha,"source":source,"candidate":clean_commit(out),"tree":str(out)}
    write_frozen(out/"roadmap-source.json",result)
    print(json.dumps(result,indent=2))


def init(a):
    runner_gate()
    plan=read(a.n4_plan)
    recipe,net,checkpoint,evidence=admitted(plan,a.n4_arm)
    # The chosen actual binary must be the same binary admitted by the N4 plan.
    if sha(a.engine)!=recipe.get("engine_sha256"):
        raise ValueError("engine differs from admitted N4 artifact")
    if clean_commit(a.worktree)!=a.source_commit:
        raise ValueError("baseline source not at claimed clean commit")
    if a.ledger.exists():raise ValueError("ledger already exists")
    state=dict(schema=1,config_sha256=sha(CONFIG),runner_sha256=runner_gate(),regress_sha256=sha(TOOLS/"regress.py"),
               n4_plan_sha256=sha(a.n4_plan),n4_evidence=evidence,net=str(net),net_sha256=sha(net),
               current={"tree":str(a.worktree),"commit":a.source_commit,"engine":str(a.engine),
                        "engine_sha256":sha(a.engine),"options":{}},
               results=[],next=0)
    write_frozen(a.ledger,state)
    render_report(a.ledger.parent/"STOCKFISH-ROADMAP-PROGRESS.md",state)


def preflight(engine,net,choices):
    # Raw preflight verifies actual network load, not just UCI option acceptance.
    r=run([engine],input="uci\nquit\n",capture_output=True,timeout=45)
    names={}
    for line in r.stdout.splitlines():
        m=re.match(r"option name (.+?) type (\w+)(?: default (.*?))?(?: min | var |$)",line)
        if m:names[m[1]]=m[3]
    if "EvalFile" not in names or "uciok" not in r.stdout.splitlines():
        raise ValueError("not a compatible UCI engine")
    opts={"Hash":128,"EvalFile":str(net)}
    if "Threads" in names:opts["Threads"]=1
    if "SyzygyPath" in names:opts["SyzygyPath"]=""
    if "OwnBook" in names:opts["OwnBook"]=False
    if "EvalMode" in names:opts["EvalMode"]="nnue"
    for k in OFF_OPTIONS:
        if k in names:opts[k]=0
    for k,v in choices.items():
        if k not in OFF_OPTIONS or k not in names or v!=1:
            raise ValueError("unsupported or unsafe feature option "+k)
        opts[k]=v
    lines=["uci"]+["setoption name "+k+" value "+str(v).lower() if isinstance(v,bool)
                    else "setoption name "+k+" value "+str(v) for k,v in opts.items()]+["isready","quit"]
    r=run([engine],input="\n".join(lines)+"\n",capture_output=True,timeout=60)
    if ("readyok" not in r.stdout.splitlines() or "EvalFile loaded" not in r.stdout or "EvalFile rejected" in r.stdout):
        raise ValueError("engine network load failed")
    return opts


def option_args(opts,flag):
    args=[]
    for k,v in opts.items():args += [flag,f"{k}={v}"]
    return args


def trace(engine,net,mode,depth):
    r=run([engine,net,mode,depth],capture_output=True,timeout=900)
    lines=r.stdout.splitlines()
    rows=[l for l in lines if l.startswith("TRACE ")]
    rates=[float(l.split()[1]) for l in lines if l.startswith("NPS ")]
    if len(rows)!=11 or len(rates)!=1 or not math.isfinite(rates[0]) or rates[0]<=0:
        raise ValueError("bad trace output")
    return rows,rates[0]


def speed_gates(a,net,base,cand,measure=True):
    if not a.base_trace or not a.cand_trace:raise ValueError("build both trace executables")
    # The built-in UCI bench is classical on this source; additionally run
    # actual-N4 fixed-depth traces in both scalar and SIMD.
    def classical(engine):
        r=run([engine],input="bench 5\nquit\n",capture_output=True,timeout=180)
        rows=[l for l in r.stdout.splitlines() if " -> bestmove " in l or l.startswith("Nodes searched:")]
        if len(rows)!=9:raise ValueError("incomplete classical bench")
        return rows
    if classical(base)!=classical(cand):raise ValueError("classical bench parity failed")
    oracle=trace(a.base_trace,net,"scalar",a.depth)[0]
    for binary,mode in ((a.base_trace,"simd"),(a.cand_trace,"scalar"),(a.cand_trace,"simd")):
        if trace(binary,net,mode,a.depth)[0]!=oracle:raise ValueError("fixed-depth trace parity failed")
    rates={"base":[],"candidate":[]}
    if measure:
        for i in range(5): # bounded AB/BA; no polling or sleeps
            order=(("base",a.base_trace),("candidate",a.cand_trace))
            if i%2:order=order[::-1]
            for label,binary in order:
                rows,nps=trace(binary,net,"simd",a.depth)
                if rows!=oracle:raise ValueError("non-deterministic search trace")
                rates[label].append(nps)
    med={k:statistics.median(v) for k,v in rates.items()} if measure else {}
    delta=100*(med["candidate"]/med["base"]-1) if measure else None
    return {"parity":True,"rows":oracle,"samples":rates,"median":med,"nps_delta_percent":delta}


def check_regress(engine,net,opts,epd,out):
    extra={k:v for k,v in opts.items() if k in OFF_OPTIONS}
    cmd=[sys.executable,TOOLS/"regress.py","--engine",engine,"--net",net,
         "--epd",epd,"--nodes",50000,"--hash",128,"--json",out,*option_args(extra,"--option")]
    p=subprocess.run([str(x) for x in cmd],check=False)
    if p.returncode not in (0,1):raise RuntimeError("regression runner error")
    r=read(out)
    if not r:raise ValueError("empty regression suite")
    return r


def regression_nps(rows):
    if not all(isinstance(x.get("nodes"),int) and x["nodes"]>0 and
               isinstance(x.get("time_seconds"),(int,float)) and x["time_seconds"]>0 for x in rows):
        return None
    return sum(x["nodes"] for x in rows)/sum(x["time_seconds"] for x in rows)


def report_match(cmd):
    evidence=frozen_match(cmd)
    records=[json.loads(l) for l in Path(cmd[cmd.index("--state")+1]).read_text().splitlines() if l.strip()]
    stats=Stats(0,10,.05,.05)
    for r in records:stats.penta[r["penta"]]+=1
    elo,lo,hi=stats.elo_ci()
    if not all(math.isfinite(x) for x in (elo,lo,hi)):raise ValueError("nonfinite strength result")
    return {**evidence,"elo":elo,"ci95":[lo,hi]}


def render_report(path,state):
    """Emit a versioned result summary beside the local ledger, not on main."""
    lines=["# Stockfish roadmap — local acceptance",
           "",f"N4 net SHA256: `{state['net_sha256']}`",
           f"Current confirmed engine commit: `{state['current']['commit']}`",
           "Absolute Elo: not calibrated by this roadmap; match deltas are not absolute Elo.",
           "", "|Step|Commit|NPS delta|SPRT Elo [95% CI]|Regression|Decision|",
           "|---|---|---:|---|---|---|"]
    for entry in state["results"]:
        p=Path(entry["report"])
        if sha(p)!=entry["sha256"]:raise ValueError("changed historical report")
        r=read(p);speed=r.get("speed") or {};m=r.get("match") or {};reg=r.get("regression") or {}
        nps=speed.get("nps_delta_percent")
        if nps is None:
            nps=reg.get("nps_informational",{}).get("delta_percent")
            val=f"{nps:+.2f}% (EPD only)" if nps is not None else "not measured"
        else:
            val=f"{nps:+.2f}%"
        elo=(f"{m['elo']:+.1f} [{m['ci95'][0]:+.1f}, {m['ci95'][1]:+.1f}]" if m else "not measured")
        rg=(f"{reg['candidate_pass']}/{reg['cases']}, new failures {len(reg['new_failures'])}" if reg else "not run")
        lines.append(f"|{r['step']}|{r.get('commit','—')[:12]}|{val}|{elo}|{rg}|{r['decision']}|")
    path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_suffix(".tmp")
    tmp.write_text("\n".join(lines)+"\n",encoding="utf-8")
    os.replace(tmp,path)


def save_ledger(path,state):
    temp=path.with_suffix(".tmp")
    temp.write_text(json.dumps(state,indent=2,sort_keys=True)+"\n",encoding="utf-8")
    os.replace(temp,path)
    render_report(path.parent/"STOCKFISH-ROADMAP-PROGRESS.md",state)


def test_next(a):
    with stage_lock(a.ledger.parent):
        r=read(a.ledger);cfg=read(CONFIG)
        if r["config_sha256"]!=sha(CONFIG) or r["runner_sha256"]!=runner_gate() or r["regress_sha256"]!=sha(TOOLS/"regress.py"):
            raise ValueError("ledger controls changed")
        step=cfg["steps"][r["next"]]
        if step["id"]!=a.step or step["kind"]=="future":
            raise ValueError("wrong or not-yet-implemented step; next is "+step["id"])
        current=r["current"];base=Path(current["engine"]);net=Path(r["net"])
        if sha(base)!=current["engine_sha256"] or sha(net)!=r["net_sha256"] or clean_commit(Path(current["tree"]))!=current["commit"]:
            raise ValueError("incumbent artifact changed")
        kind=step["kind"]
        opts=dict(current["options"]);candopts=dict(opts)
        if kind=="feature":
            if step.get("requires") and not any(x["step"]==step["requires"] and x["accepted"] for x in r["results"]):
                result={"step":a.step,"accepted":False,"decision":"SKIPPED: prerequisite not accepted"}
                if a.out.exists():raise ValueError("fresh result directory required")
                write_frozen(a.out/"result.json",result)
                r["results"].append({"step":a.step,"accepted":False,"report":str(a.out/"result.json"),
                                     "sha256":sha(a.out/"result.json")})
                r["next"]+=1;save_ledger(a.ledger,r);print(result);return
            if step["option"] in opts:raise ValueError("feature already active")
            candopts[step["option"]]=1
            # Before the first accepted option, the parity-tested carrier is
            # only a staging binary. The SPRT still uses the real incumbent.
            target=r.get("carrier",current)
            if sha(a.engine)!=target["engine_sha256"] or clean_commit(a.worktree)!=target["commit"]:
                raise ValueError("feature must use the exact parity-tested carrier/incumbent binary")
            if opts and target["commit"]!=current["commit"]:
                raise ValueError("accepted option incumbent changed")
        else:
            source=read(a.worktree/"roadmap-source.json")
            if (source["step"]!=step["id"] or source["base"]!=current["commit"] or
                source["source"]!=cfg["candidate_sources"][step["id"]] or
                source["candidate"]!=clean_commit(a.worktree)):
                raise ValueError("candidate not prepared from current incumbent")
        if not a.openings.is_file() or not a.epd.is_file():raise ValueError("missing holdout data")
        openings=[l.strip() for l in a.openings.read_text().splitlines() if l.strip() and not l.startswith("#")]
        import chess
        keys=set()
        for line in openings:
            b=chess.Board()
            for move in line.split():b.push_uci(move)
            key=" ".join(b.fen().split()[:4])
            if key in keys:raise ValueError("duplicate opening")
            keys.add(key)
        if len(keys)<cfg["max_pairs"]:raise ValueError("insufficient distinct openings")
        if a.out.exists():raise ValueError("fresh result directory required; preserve partial attempts")
        resources=require_quiet(a.exclusive_resources)
        a.out.mkdir(parents=True)
        bopts=preflight(base,net,opts);copts=preflight(a.engine,net,candopts)
        hashes={"base":sha(base),"candidate":sha(a.engine),"net":sha(net),"openings":sha(a.openings),
                "epd":sha(a.epd),"runner":runner_gate(),"regress":sha(TOOLS/"regress.py")}
        if kind in ("speed","carrier"):
            if not a.base_trace or not a.cand_trace:raise ValueError("trace binaries required")
            hashes.update(base_trace=sha(a.base_trace),candidate_trace=sha(a.cand_trace))
        write_frozen(a.out/"inputs.json",{"step":a.step,"hashes":hashes,"base_options":bopts,
            "candidate_options":copts,"resources":resources,"base_commit":current["commit"],"candidate_commit":clean_commit(a.worktree)})
        speed=speed_gates(a,net,base,a.engine,measure=kind=="speed") if kind in ("speed","carrier") else None
        before_rows=check_regress(base,net,bopts,a.epd,a.out/"base-regress.json")
        after_rows=check_regress(a.engine,net,copts,a.epd,a.out/"candidate-regress.json")
        before={str(x["line"]):bool(x["ok"]) for x in before_rows}
        after={str(x["line"]):bool(x["ok"]) for x in after_rows}
        if set(before)!=set(after):raise ValueError("regression suite mismatch")
        new_fail=[k for k in before if before[k] and not after[k]]
        regression={"base_pass":sum(before.values()),"candidate_pass":sum(after.values()),
                    "cases":len(before),"new_failures":new_fail}
        bn,cn=regression_nps(before_rows),regression_nps(after_rows)
        regression["nps_informational"]={"base":bn,"candidate":cn,
            "delta_percent":100*(cn/bn-1) if bn and cn else None}
        result=dict(step=a.step,commit=clean_commit(a.worktree),speed=speed,regression=regression,match=None,accepted=False)
        if new_fail or (kind=="speed" and speed["nps_delta_percent"]<=0):
            result["decision"]="REJECT: regression or no speed gain"
        elif kind=="carrier":
            # Structural port only; all switches remain off. It is not a
            # measured Elo gain, and is not a production release.
            result["accepted"]=True;result["decision"]="PARITY-ONLY TEST CARRIER"
        else:
            runner_gate()
            cmd=[sys.executable,str(TOOLS/"sprt.py"),"--candidate",str(a.engine),"--baseline",str(base),
                 *option_args(copts,"--cand-opt"),*option_args(bopts,"--base-opt"),"--openings",str(a.openings),
                 "--tc","10+0.1","--max-pairs",str(cfg["max_pairs"]),"--min-pairs",str(cfg["min_pairs"]),
                 "--elo0","0","--elo1","10","--alpha",".05","--beta",".05","--concurrency",str(a.concurrency),
                 "--pgn",str(a.out/"games.pgn"),"--state",str(a.out/"pairs.jsonl")]
            bind_match(cmd);run(cmd);result["match"]=report_match(cmd)
            result["decision"]=result["match"]["decision"]
            result["accepted"]=result["decision"]=="H1 accepted (PASS)"
        for key,p in (("base",base),("candidate",a.engine),("net",net),("openings",a.openings),("epd",a.epd),
                      ("runner",TOOLS/"sprt.py"),("regress",TOOLS/"regress.py")):
            if sha(p)!=hashes[key]:raise ValueError("input changed during test")
        if speed is not None and (sha(a.base_trace)!=hashes["base_trace"] or sha(a.cand_trace)!=hashes["candidate_trace"]):
            raise ValueError("trace binary changed")
        write_frozen(a.out/"result.json",result)
        if result["accepted"]:
            artifact={"tree":str(a.worktree),"commit":result["commit"],"engine":str(a.engine),
                      "engine_sha256":hashes["candidate"],"options":candopts}
            if kind=="carrier":
                r["carrier"]=artifact  # NOT promoted; no Elo claim
            else:
                r["current"]=artifact
        r["results"].append({"step":a.step,"accepted":result["accepted"],"report":str(a.out/"result.json"),
                             "sha256":sha(a.out/"result.json")})
        # A failed all-off port blocks following option tests and needs repair.
        if kind!="carrier" or result["accepted"]:r["next"]+=1
        save_ledger(a.ledger,r);print(json.dumps(result,indent=2))


def main():
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest="action",required=True)
    sub.add_parser("status")
    prep=sub.add_parser("prepare")
    prep.add_argument("--repo",type=Path,required=True);prep.add_argument("--base",required=True)
    prep.add_argument("--step",choices=("avx2","movegen","search_carrier"),required=True);prep.add_argument("--out",type=Path,required=True)
    initp=sub.add_parser("init")
    for k in ("n4-plan","engine","worktree","ledger"):initp.add_argument("--"+k,type=Path,required=True)
    initp.add_argument("--n4-arm",required=True);initp.add_argument("--source-commit",required=True)
    t=sub.add_parser("test")
    for k in ("ledger","engine","worktree","openings","epd","out"):t.add_argument("--"+k,type=Path,required=True)
    for k in ("base-trace","cand-trace"):t.add_argument("--"+k,type=Path)
    t.add_argument("--step",required=True);t.add_argument("--depth",type=int,default=5)
    t.add_argument("--concurrency",type=int,default=4,choices=range(1,5))
    t.add_argument("--exclusive-resources",action="store_true")
    a=p.parse_args()
    for k,v in vars(a).items():
        if isinstance(v,Path):setattr(a,k,v.resolve())
    if a.action=="status":print(json.dumps(windows_status(),indent=2))
    elif a.action=="prepare":prepare_tree(a.repo,a.base,a.step,a.out)
    elif a.action=="init":init(a)
    else:test_next(a)

if __name__=="__main__":main()
