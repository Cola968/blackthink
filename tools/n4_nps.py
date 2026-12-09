"""Paired, isolated UCI throughput measurement. Same positions, hash, node budget.
It reports speed, not Elo; no comparison of unequal CPU allocations is valid.
"""
import argparse,json,statistics,sys,time
from pathlib import Path
import chess
import chess.engine
from n4_boost_plan import sha,engine_preflight,write_frozen

def openings(path,count):
    boards=[]
    for line in path.read_text().splitlines():
        if not line.strip() or line.lstrip().startswith("#"):continue
        b=chess.Board()
        for m in line.split():b.push_uci(m)
        if b.is_game_over():raise ValueError("terminal benchmark position")
        boards.append(b)
        if len(boards)==count:break
    if len(boards)<count:raise ValueError("not enough benchmark positions")
    return boards

def sample(engine,net,board,nodes):
    # Fresh process and TT for each sample; launch and configuration not timed.
    with chess.engine.SimpleEngine.popen_uci(str(engine),timeout=60) as e:
        options={"Hash":128,"EvalFile":str(net)}
        if "Threads" in e.options:options["Threads"]=1
        e.configure(options)
        e.ping()
        start=time.perf_counter()
        info=e.analyse(board,chess.engine.Limit(nodes=nodes),game=object(),info=chess.engine.INFO_ALL)
        elapsed=time.perf_counter()-start
        actual=info.get("nodes",0);seconds=info.get("time",0)
        if actual<=0 or seconds<=0:raise ValueError("engine omitted valid node/time info")
        # Last reported completed iteration may be below the requested stop;
        # use its own elapsed UCI time, not the requested node count.
        return {"nodes":actual,"seconds":seconds,"nps":actual/seconds,"wall_seconds":elapsed,
                "depth":info.get("depth"),"bestmove":str(info["pv"][0]) if info.get("pv") else None}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("candidate-engine","reference-engine","candidate-net","reference-net","openings","out"):
        p.add_argument("--"+name,required=True,type=Path)
    p.add_argument("--nodes",type=int,default=1000000);p.add_argument("--positions",type=int,default=8)
    p.add_argument("--repeats",type=int,default=2)
    a=p.parse_args()
    if a.positions<1 or a.repeats<1 or a.nodes<10000:raise ValueError("invalid benchmark budget")
    paths={k:str(v.resolve()) for k,v in vars(a).items() if isinstance(v,Path) and k!="out"}
    ident={"inputs":{k:sha(v) for k,v in paths.items()},"nodes":a.nodes,"positions":a.positions,"repeats":a.repeats}
    if a.out.exists():
        r=json.loads(a.out.read_text())
        if r["identity"]!=ident:raise ValueError("existing NPS report has different inputs")
        print(json.dumps(r["summary"]));return
    engines={"candidate":(a.candidate_engine.resolve(),a.candidate_net.resolve()),"reference":(a.reference_engine.resolve(),a.reference_net.resolve())}
    for e,n in engines.values():engine_preflight(e,n)
    boards=openings(a.openings,a.positions);samples=[]
    for repeat in range(a.repeats):
        for i,b in enumerate(boards):
            order=("candidate","reference") if (repeat+i)%2==0 else ("reference","candidate")
            row={"position":i,"repeat":repeat,"fen":b.fen()}
            for side in order:row[side]=sample(*engines[side],b,a.nodes)
            samples.append(row)
    med={side:statistics.median(x[side]["nps"] for x in samples) for side in engines}
    summary={"median_nps":med,"median_paired_ratio":statistics.median(x["candidate"]["nps"]/x["reference"]["nps"] for x in samples)}
    write_frozen(a.out,{"identity":ident,"summary":summary,"samples":samples})
    print(json.dumps(summary))
if __name__=="__main__":main()
