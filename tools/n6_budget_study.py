#!/usr/bin/env python3
"""Teacher budget-consistency + eval-vs-search study on independent human positions.
Own-engine searches (teacher N5.1+C_R2 at 40k/400k/1M, RC1+H512 at 25k/400k/1M), Stockfish only as
independent control/judge (gross = judge best >= -150 and loss >= 150, same definition as the 504 gate).
Usage: n6_budget_study.py positions.csv out.jsonl workers cfg.json   (read-only on all inputs)"""
import sys,json,csv,multiprocessing as mp
from pathlib import Path
import chess,chess.engine
sys.path.insert(0,sys.argv[5])
from n51_release_holdout import judge
cfg=json.loads(Path(sys.argv[4]).read_text())
TB=(40000,400000,1000000);HB=(25000,400000,1000000)
TFLAGS={"CorrHist":0,"GuardKingPressure":0,"IIR":0,"Singular":0,"TM07":1,"ThreatLMR":1,"ThreatOrdering":1}
def mk(exe,net,extra):
    e=chess.engine.SimpleEngine.popen_uci(exe,timeout=120)
    o={"Threads":1,"Hash":128,"Move Overhead":0,"OwnBook":False,"EvalFile":net,**extra}
    e.configure({k:v for k,v in o.items() if k in e.options});return e
def sc(info,turn):return info["score"].pov(turn).score(mate_score=10000)
def search(e,b,nodes,root=None):
    kw={} if root is None else {"root_moves":[root]}
    i=e.analyse(b,chess.engine.Limit(nodes=nodes),game=object(),**kw)
    return {"move":i["pv"][0].uci(),"cp":sc(i,b.turn),"depth":i.get("depth")}
def work(args):
    rows,=args
    t=mk(cfg["teacher_exe"],cfg["teacher_net"],TFLAGS);h=mk(cfg["rc1_exe"],cfg["h512_net"],{})
    sf=chess.engine.SimpleEngine.popen_uci(cfg["sf"],timeout=120);sf.configure({"Threads":1,"Hash":128})
    out=[]
    for r in rows:
        b=chess.Board(r["fen"]);R={"fen":r["fen"],"category":r["category"],"id":r["id"]}
        R["teacher"]={str(n):search(t,b,n) for n in TB};R["h512"]={str(n):search(h,b,n) for n in HB}
        R["sf"]=search(sf,b,1000000)
        sets={("teacher",n):R["teacher"][str(n)] for n in TB};sets.update({("h512",n):R["h512"][str(n)] for n in HB})
        moves={chess.Move.from_uci(v["move"]) for v in sets.values()}|{chess.Move.from_uci(R["sf"]["move"])}
        best,vals=judge(sf,b,moves);R["judge_best"]=best
        for (k,n),v in sets.items():
            v["loss"]=best-vals[chess.Move.from_uci(v["move"])];v["gross"]=best>=-150 and v["loss"]>=150
        # eval-vs-search split for gross picks at the production-like budgets: force the judge-best move
        sb=R["sf"]["move"]
        for k,n,e in (("teacher",40000,t),("h512",25000,h)):
            v=sets[(k,n)]
            if v["gross"] and v["move"]!=sb:
                f=search(e,b,n,chess.Move.from_uci(sb));v["forced_best"]={"cp":f["cp"],"chosen_cp":v["cp"],"depth":f["depth"]}
        out.append(R)
    for e in (t,h,sf):e.quit()
    return out
if __name__=="__main__":
    rows=list(csv.DictReader(open(sys.argv[1])));[r.update(id=i) for i,r in enumerate(rows)]
    nw=int(sys.argv[3]);chunks=[(rows[i::nw],) for i in range(nw)]
    with mp.Pool(nw) as p,open(sys.argv[2],"x") as o:
        for res in p.imap_unordered(work,chunks):
            for R in res:o.write(json.dumps(R)+"\n")
            o.flush();print("chunk done",len(res),flush=True)
