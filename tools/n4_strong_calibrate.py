#!/usr/bin/env python3
"""Frozen reference gauntlet plan and pair-level, non-CCRL Elo estimate."""
import argparse, json, math, random, subprocess
from pathlib import Path
import chess
import chess.engine
import chess.pgn
from fastchess_plan import digest, make_book
from sprt import adjudicate_position
from windows_error_mode import suppress_modal_error_dialogs

def options(binary, net, hash_mb, expected_id):
    with chess.engine.SimpleEngine.popen_uci(str(binary)) as e:
        if e.id.get("name") != expected_id: raise ValueError(f"UCI ID mismatch: {e.id}")
        opts={}
        for k,v in (("Threads",1),("Hash",hash_mb),("SyzygyPath",""),("OwnBook",False),("UCI_LimitStrength",False)):
            if k in e.options: opts[k]=v
        if net:
            if "EvalFile" not in e.options: raise ValueError("candidate missing EvalFile")
            opts["EvalFile"]=str(net)
        e.configure(opts)
        e.ping()
        if net:
            # Explicit network-load acknowledgement via an actual UCI eval.
            r=subprocess.run([str(binary)],input=f"uci\nsetoption name EvalFile value {net}\nisready\neval\nquit\n",text=True,capture_output=True,timeout=20,check=True)
            out=r.stdout.lower()
            if "(side to move, nnue)" not in out or "evalfile rejected" in out: raise ValueError("candidate net not acknowledged; inspect eval output")
        return opts

def prepare(a):
    config=json.loads(Path(a.config).read_text()); local=json.loads(Path(a.binaries).read_text())
    out=Path(a.out).resolve();out.mkdir(parents=True,exist_ok=False)
    runner,net,src=(Path(x).resolve() for x in (a.runner,a.net,a.openings))
    files={str(x):digest(x) for x in (runner,net,src,Path(a.config).resolve(),Path(a.binaries).resolve())}
    engines={}
    for name in ["Blackthink"]+[r["name"] for r in config["anchors"]]:
        entry=local[name]; p=Path(entry["path"]).resolve()
        if digest(p)!=entry["sha256"]: raise ValueError("binary hash mismatch: "+name)
        files[str(p)]=entry["sha256"]
        opts=options(p,net if name=="Blackthink" else None,config["hash_mb"],entry["uci_id"])
        engines[name]=["-engine",f"cmd={p}",f"name={name}","restart=off"]+[f"option.{k}={str(v).lower() if isinstance(v,bool) else v}" for k,v in opts.items()]
    book=out/"openings.pgn"
    make_book(src,book,config["pairs_per_anchor"],config["seed"])
    files[str(book)]=digest(book)
    commands={}
    for i,r in enumerate(config["anchors"]):
        commands[r["name"]]=[str(runner),*engines["Blackthink"],*engines[r["name"]],"-each",f"tc={config['time_control']}",
            "-rounds",str(config["pairs_per_anchor"]),"-repeat","-concurrency",str(config["concurrency"]),
            "-openings",f"file={book}","format=pgn","order=sequential","-pgnout",f"file={out/f'anchor-{i}.pgn'}","notation=san","append=false"]
    if any(digest(k)!=v for k,v in files.items()):raise ValueError("inputs changed")
    plan={"config":config,"sha256":files,"commands":commands,"book":str(book),"draw_contract":"actual-threefold-100-halfmoves; claim_draw=False; no score adjudication"}
    (out/"plan.json").write_text(json.dumps(plan,indent=2))
    print(out/"plan.json")

def read_games(path):
    if not Path(path).exists():return
    with open(path,encoding="utf-8-sig") as f:
        while (g:=chess.pgn.read_game(f)) is not None:yield g

def audit_anchor(path, book, name):
    rounds={}; bad=[]; games=0;candidate_technical=0; valid_games=[]
    for g in read_games(path):
        games+=1
        try:
            n=int(g.headers["Round"].split(".")[0])-1
            if not 0<=n<len(book):raise ValueError("round")
        except (ValueError,KeyError):
            bad.append({"round":None,"reason":"invalid round"});continue
        row=rounds.setdefault(n,[])
        reason=None; w,bl=g.headers["White"],g.headers["Black"]
        seq=tuple(g.mainline_moves());b=g.board()
        if g.errors or b.fen()!=chess.STARTING_FEN or {w,bl}!={"Blackthink",name} or seq[:len(book[n])]!=book[n]:
            reason="parse/identity/opening"
        else:
            for m in seq:
                if adjudicate_position(b):reason="play after terminal";break
                b.push(m)
            expected=adjudicate_position(b)
            if not expected or expected.result()!=g.headers["Result"]:
                reason="technical/non-rule termination"
                res=g.headers["Result"]
                if res in ("1-0","0-1") and ((res=="1-0" and bl=="Blackthink") or (res=="0-1" and w=="Blackthink")):candidate_technical+=1
        if reason: bad.append({"round":n+1,"reason":reason,"termination":g.headers.get("Termination","")});row.append(None)
        else:
            p={"1-0":1,"0-1":0,"1/2-1/2":.5}[g.headers["Result"]]
            row.append((w,p if w=="Blackthink" else 1-p,g))
    pairs=[]; pair_rounds=[]
    for n,row in sorted(rounds.items()):
        if len(row)!=2 or any(x is None for x in row) or {x[0] for x in row}!={"Blackthink",name}:continue
        pairs.append(sum(x[1] for x in row))
        pair_rounds.append(n)
        valid_games.extend(x[2] for x in row)
    return {"games":games,"pairs":pairs,"pair_rounds":pair_rounds,"rejected_games":bad,"candidate_technical_losses":candidate_technical,"excluded_pair_games":games-2*len(pairs)},valid_games

def estimate(rows, overrides=None):
    total=sum(sum(r["pairs"]) for r in rows); count=sum(2*len(r["pairs"]) for r in rows)
    if not 0<total<count: return None
    ratings=overrides or [r["elo"] for r in rows]
    offset=400*math.log10(total/(count-total))
    lo,hi=min(ratings)+offset-1,max(ratings)+offset+1
    for _ in range(60):
        x=(lo+hi)/2
        expected=sum(2*len(r["pairs"])/(1+10**((elo-x)/400)) for r,elo in zip(rows,ratings))
        if expected<total:lo=x
        else:hi=x
    return (lo+hi)/2

def clustered_ci(rows, book_size, seed, replicates=2000):
    """Resample the same opening indices across anchors, preserving color pairs.

    All-win/all-loss samples are legitimate unbounded endpoints, not discarded.
    Missing technical pairs stay missing. Empty draws are reported separately.
    """
    if book_size < 1 or replicates < 1: raise ValueError("invalid bootstrap size")
    maps=[]
    for r in rows:
        ids=r["pair_rounds"]
        if len(ids)!=len(r["pairs"]) or len(set(ids))!=len(ids) or any(not 0<=i<book_size for i in ids):
            raise ValueError("invalid pair indices")
        maps.append(dict(zip(ids,r["pairs"])))
    rng=random.Random(seed); samples=[]; empty=0
    for _ in range(replicates):
        chosen=rng.choices(range(book_size),k=book_size)
        boot=[{**r,"pairs":[m[i] for i in chosen if i in m]} for r,m in zip(rows,maps)]
        count=sum(2*len(r["pairs"]) for r in boot)
        if not count: empty+=1; continue
        total=sum(sum(r["pairs"]) for r in boot)
        ratings=[rng.gauss(r["elo"],r["error95"]/1.96) for r in rows]
        x=float("-inf") if total==0 else float("inf") if total==count else estimate(boot,ratings)
        samples.append(x)
    samples.sort()
    if not samples: raise ValueError("all bootstrap samples empty")
    limits=[samples[int(.025*len(samples))],samples[min(len(samples)-1,int(.975*len(samples)))]]
    return {"ci95":[v if math.isfinite(v) else None for v in limits],
            "ci95_finite":all(math.isfinite(v) for v in limits),
            "bootstrap_unbounded_low":samples.count(float("-inf")),
            "bootstrap_unbounded_high":samples.count(float("inf")),
            "bootstrap_empty":empty,"bootstrap_samples":len(samples),
            "bootstrap_method":"opening-cluster across anchors, paired colors; independent anchor-rating uncertainty"}

def analyze(plan_path, ordo=None):
    p=Path(plan_path);plan=json.loads(p.read_text());cfg=plan["config"]
    if digest(plan["book"])!=plan["sha256"][plan["book"]]:raise ValueError("opening hash mismatch")
    book=[tuple(g.mainline_moves()) for g in read_games(plan["book"])]
    rows=[];valid=[]
    for i,r in enumerate(cfg["anchors"]):
        a,games=audit_anchor(p.parent/f"anchor-{i}.pgn",book,r["name"]);rows.append({**r,**a});valid.extend(games)
    total=sum(len(r["pairs"]) for r in rows); raw=sum(r["games"] for r in rows)
    score=sum(sum(r["pairs"]) for r in rows)/(2*total) if total else None
    invalid=sum(r["excluded_pair_games"] for r in rows);candidate=sum(r["candidate_technical_losses"] for r in rows)
    ready=all(len(r["pairs"])>=20 for r in rows) and raw>0 and invalid/raw<=.02 and not candidate and score is not None and .08<=score<=.92
    result={"anchors":rows,"valid_pairs":total,"score":score,"raw_games":raw,"eligible":ready,"estimate_type":"local paired logistic calibration, not official CCRL"}
    if ready:
        result["elo"]=estimate(rows)
        result.update(clustered_ci(rows,len(book),cfg["seed"]))
        # Immutable source PGNs; Ordo sees only eligible complete paired games.
        valid_path=p.parent/"valid-pairs.pgn"
        with valid_path.open("w",encoding="utf-8") as f:
            for g in valid:print(g,file=f,end="\n\n")
        if ordo:
            cmd=[str(Path(ordo).resolve()),"-a","2791","-A","MadChess 3.3 64-bit","-p",str(valid_path),"-o",str(p.parent/"ordo.txt"),"-W","-s1000","-e",str(p.parent/"ordo-errors.csv")]
            subprocess.run(cmd,check=True,timeout=300)
            result["ordo"]="single-anchor diagnostic; paired CI above is primary"
    (p.parent/"strong-report.json").write_text(json.dumps(result,indent=2))
    print(json.dumps({k:v for k,v in result.items() if k!="anchors"},indent=2))

def main():
    suppress_modal_error_dialogs()
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest="action",required=True)
    s=sub.add_parser("prepare")
    for x in ("config","binaries","runner","net","openings","out"):s.add_argument("--"+x,required=True)
    a=sub.add_parser("audit");a.add_argument("plan");a.add_argument("--ordo")
    r=sub.add_parser("run");r.add_argument("plan");r.add_argument("--exclusive-resources",action="store_true",required=True)
    a=p.parse_args()
    if a.action=="prepare":prepare(a)
    elif a.action=="audit":analyze(a.plan,a.ordo)
    else:
        from stockfish_roadmap import require_quiet
        require_quiet(a.exclusive_resources)
        p=Path(a.plan);plan=json.loads(p.read_text())
        if any(digest(k)!=v for k,v in plan["sha256"].items()):raise ValueError("input hash mismatch")
        for i,cmd in enumerate(plan["commands"].values()):
            if (p.parent/f"anchor-{i}.pgn").exists():raise ValueError("preserve raw games; use separate run directory")
            with (p.parent/f"anchor-{i}.log").open("x",encoding="utf-8") as f:
                subprocess.run(cmd,cwd=p.parent,stdout=f,stderr=subprocess.STDOUT,check=True)
        analyze(p)
if __name__=="__main__":main()
