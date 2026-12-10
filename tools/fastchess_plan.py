#!/usr/bin/env python3
"""Independent fastchess pilot. No production runner replacement or auto-acceptance.

Freeze executable/net/book hashes and native commands; retain a separate PGN
audit using Blackthink's actual draw convention. No evaluation adjudication.
"""
import argparse
import hashlib
import json
import random
import subprocess
from pathlib import Path
import chess
import chess.engine
import chess.pgn
from sprt import adjudicate_position, Stats


def digest(path):
    with open(path, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def read_openings(path):
    seen = set()
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        b = chess.Board()
        for uci in line.split():
            b.push_uci(uci)
            if adjudicate_position(b):
                raise ValueError("terminal opening")
        key = tuple(b.fen().split()[:4])
        if key in seen:
            continue
        seen.add(key)
        yield b


def make_book(source, target, pairs, seed, teacher=None, net=None,
              nodes=20000, low=70, high=130):
    """Own teacher selection is optional; no reference engine labels."""
    positions = list(read_openings(source))
    random.Random(seed).shuffle(positions)
    selected = []
    eng = chess.engine.SimpleEngine.popen_uci(str(teacher)) if teacher else None
    try:
        if eng:
            if "EvalFile" not in eng.options or not net:
                raise ValueError("teacher requires own network")
            opts = {"EvalFile": str(net)}
            if "Threads" in eng.options: opts["Threads"] = 1
            if "SyzygyPath" in eng.options: opts["SyzygyPath"] = ""
            if "OwnBook" in eng.options: opts["OwnBook"] = False
            eng.configure(opts)
        for b in positions:
            cp = None
            if eng:
                info = eng.analyse(b, chess.engine.Limit(nodes=nodes), game=object())
                cp = info["score"].white().score()
                if cp is None or not low <= abs(cp) <= high:
                    continue
            selected.append((b, cp))
            if len(selected) == pairs: break
    finally:
        if eng: eng.quit()
    if len(selected) < pairs:
        raise ValueError("insufficient distinct suitable openings; do not recycle")
    with target.open("x", encoding="utf-8") as f:
        for i, (b, cp) in enumerate(selected):
            g = chess.pgn.Game.from_board(b)
            g.headers["Event"] = "Blackthink opening " + str(i+1)
            g.headers["Result"] = "*"
            if cp is not None: g.headers["TeacherCPWhite"] = str(cp)
            print(g, file=f, end="\n\n")
    return [cp for _, cp in selected]


def make_plan(a):
    p = Path(a.out).resolve()
    p.mkdir(parents=True, exist_ok=False)
    files = {k: Path(getattr(a,k)).resolve() for k in ("runner","candidate","baseline","net","openings")}
    if a.baseline_net:
        files["baseline_net"] = Path(a.baseline_net).resolve()
    if a.teacher:
        files["teacher"] = Path(a.teacher).resolve()
        files["teacher_net"] = Path(a.teacher_net or a.net).resolve()
    hashes = {str(v): digest(v) for v in files.values()}
    # UCI options verified on exact binaries. Explicitly disable TB/book when exposed.
    engine_args = []
    for label in ("candidate","baseline"):
        path = files[label]
        with chess.engine.SimpleEngine.popen_uci(str(path)) as e:
            if "EvalFile" not in e.options: raise ValueError("missing EvalFile")
            opts = {"EvalFile": str(files.get("baseline_net", files["net"]) if label=="baseline" else files["net"])}
            for k,v in (("Threads",1),("Hash",128),("SyzygyPath",""),("OwnBook",False)):
                if k in e.options: opts[k]=v
            e.configure(opts)
            e.ping()
        engine_args += ["-engine",f"cmd={path}",f"name={label}","restart=off"]
        engine_args += [f"option.{k}={str(v).lower() if isinstance(v,bool) else v}" for k,v in opts.items()]
    book = p/"openings.pgn"
    scores = make_book(files["openings"],book,a.pairs,a.seed,files.get("teacher"),
                       files.get("teacher_net"),a.teacher_nodes)
    hashes[str(book)] = digest(book)
    cmd = [str(files["runner"]),*engine_args,"-each",f"tc={a.tc}",
           "-rounds",str(a.pairs),"-repeat","-concurrency",str(a.concurrency),
           "-openings",f"file={book}","format=pgn","order=sequential",
           "-sprt",f"elo0={a.elo0}",f"elo1={a.elo1}","alpha=0.05","beta=0.05","model=logistic",
           "-pgnout",f"file={p/'games.pgn'}","notation=san","append=false"]
    if any(digest(k)!=v for k,v in hashes.items()): raise ValueError("inputs changed")
    result={"schema":1,"command":cmd,"sha256":hashes,"opening_scores_white":scores,
            "seed":a.seed,"tc":a.tc,"elo0":a.elo0,"elo1":a.elo1,
            "decision_policy":"pilot only; never auto-adopt",
            "draw_contract":"actual-threefold-100-halfmoves-v1; no score adjudication"}
    (p/"plan.json").write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")
    print(p/"plan.json")


def audit(path, book_path, elo0, elo1):
    """Verify games, actual rule draws and colour-pair opening prefixes.
    Any engine crash, forfeit or early SPRT draw is a blocker for pilot adoption.
    """
    with open(book_path,encoding="utf-8") as f:
        openings=[]
        while (g:=chess.pgn.read_game(f)) is not None:
            if g.errors: raise ValueError("bad opening PGN")
            openings.append(tuple(g.mainline_moves()))
    by_pair={}
    stats=Stats(elo0,elo1,.05,.05)
    with open(path,encoding="utf-8") as f:
        while (g:=chess.pgn.read_game(f)) is not None:
            if g.errors: raise ValueError("invalid PGN")
            b=g.board(); seq=tuple(g.mainline_moves())
            if b.fen()!=chess.STARTING_FEN: raise ValueError("nonstandard starting position")
            round_num=int(g.headers["Round"].split(".")[0])-1
            if not 0<=round_num<len(openings): raise ValueError("bad round index")
            if seq[:len(openings[round_num])]!=openings[round_num]:
                raise ValueError("opening mismatch")
            for m in seq:
                if adjudicate_position(b) is not None: raise ValueError("play after terminal position")
                b.push(m)
            expected=adjudicate_position(b)
            if expected is None or expected.result()!=g.headers["Result"]:
                raise ValueError("non-rule termination (includes timeouts); inspect pilot")
            w,bl=g.headers["White"],g.headers["Black"]
            if {w,bl}!={"candidate","baseline"}: raise ValueError("unknown engines")
            pts={"1-0":1,"0-1":0,"1/2-1/2":.5}[expected.result()]
            pair=by_pair.setdefault(round_num,{})
            if w in pair: raise ValueError("duplicate colour")
            pair[w]=pts if w=="candidate" else 1-pts
    for pair in by_pair.values():
        if len(pair)!=2: raise ValueError("incomplete colour pair")
        stats.penta[int(2*sum(pair.values()))]+=1
    if not by_pair: raise ValueError("empty PGN")
    return {"pairs":len(by_pair),"penta":stats.penta,"elo_ci":stats.elo_ci(),
            "policy":"diagnostic only; no automatic acceptance"}


def main():
    from windows_error_mode import suppress_modal_error_dialogs
    suppress_modal_error_dialogs()
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest="action",required=True)
    p=sub.add_parser("prepare")
    for k in ("runner","candidate","baseline","net","openings","out"):p.add_argument("--"+k,required=True)
    p.add_argument("--teacher");p.add_argument("--teacher-net");p.add_argument("--baseline-net")
    p.add_argument("--exclusive-resources",action="store_true",required=True)
    p.add_argument("--teacher-nodes",type=int,default=20000)
    p.add_argument("--pairs",type=int,default=200);p.add_argument("--seed",type=int,default=4242)
    p.add_argument("--concurrency",type=int,default=4);p.add_argument("--tc",default="10+0.1")
    p.add_argument("--elo0",type=float,default=0);p.add_argument("--elo1",type=float,default=10)
    r=sub.add_parser("run-pilot");r.add_argument("plan",type=Path)
    r.add_argument("--exclusive-resources",action="store_true",required=True)
    q=sub.add_parser("audit");q.add_argument("plan",type=Path)
    a=parser.parse_args()
    if a.action=="prepare":
        if a.pairs<2 or a.concurrency<1 or a.teacher_nodes<1 or not a.elo1>a.elo0:
            parser.error("invalid settings")
        from stockfish_roadmap import require_quiet
        require_quiet(a.exclusive_resources)
        make_plan(a)
    elif a.action=="run-pilot":
        from stockfish_roadmap import require_quiet
        require_quiet(a.exclusive_resources)  # owner-local Windows only; unknown fails closed
        data=json.loads(a.plan.read_text())
        if any(digest(k)!=v for k,v in data["sha256"].items()):raise ValueError("input hash mismatch")
        if (a.plan.parent/"games.pgn").exists():raise ValueError("new run required")
        with (a.plan.parent/"runner.log").open("x",encoding="utf-8") as f:
            subprocess.run(data["command"],cwd=a.plan.parent,stdout=f,stderr=subprocess.STDOUT,check=True)
    else:
        d=json.loads(a.plan.read_text())
        print(json.dumps(audit(a.plan.parent/"games.pgn",a.plan.parent/"openings.pgn",
                               d["elo0"],d["elo1"]),indent=2))


if __name__=="__main__":
    main()
