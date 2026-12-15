#!/usr/bin/env python3
"""Reference control: Stockfish as the engine UNDER TEST on the 504 / 515 suites, same protocol as n6_quality_gate_multi.py:
Threads 1, Hash 128, Move Overhead 0, fresh game (ucinewgame) per position, limits 25,000 nodes and 12 ms, same Stockfish judge
(100k nodes, 500k when spread >= 120), same gross-blunder definition (judge best >= -150 and loss >= 150).
Also runs the Blackthink arms (RC1 exe with chosen nets) on the same positions in the same invocation (rotated order).
Caveat recorded in the report: the Stockfish judge evaluates Stockfish's own move with the same evaluation function, so the
Stockfish blunder count is a LOWER bound under this judge. A second, own-teacher check (Blackthink N5.1+C_R2, 400k nodes) is
applied only to positions where the engines' moves differ.
usage: n6_sf_control.py --suite csv --count N --sha SHA --out report.json --exclusive-cpu-confirmed [--limit-positions K]"""
import argparse,json,sys,hashlib
from pathlib import Path
from contextlib import ExitStack
import chess,chess.engine
sys.path.insert(0,r"C:/Users/astad/Documents/Codex/2026-12-06/du-bist-f-r-unabh-ngige/work/bt-n6/tools")
from n51_release_holdout import judge,checked_move,rows,cp
W=Path(r"C:/Users/astad/Documents/Codex/2026-12-06/du-bist-f-r-unabh-ngige/work")
N=W/"n51-night-2026-12-12/n6pilot"
SF=W/"stockfish/stockfish/stockfish-windows-x86-64-universal.exe"
RC1=N/"rc-package1/package/blackthink.exe"
NETS={"BT_A":N/"runs/h512-scratch-25m.bnn","BT_N51":W/"blackthink-publish/_references/N5.1-C_R2-449H1-2026-12-13/C_R2-calibrated.bnn"}
TEACHER_EXE=W/"blackthink-publish/_references/N5.1-C_R2-449H1-2026-12-13/blackthink-n51.exe"
def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def main():
    p=argparse.ArgumentParser()
    p.add_argument("--suite",required=True);p.add_argument("--count",type=int,required=True);p.add_argument("--sha",required=True)
    p.add_argument("--out",required=True);p.add_argument("--limit-positions",type=int,default=0);p.add_argument("--exclusive-cpu-confirmed",action="store_true")
    p.add_argument("--modes",default="25k,12ms")
    a=p.parse_args()
    if not a.exclusive_cpu_confirmed:raise SystemExit("needs exclusive CPU")
    if sha(a.suite)!=a.sha:raise SystemExit("suite sha mismatch")
    pos=rows(a.suite)
    if len(pos)!=a.count:raise SystemExit("suite count mismatch")
    if a.limit_positions:pos=pos[:a.limit_positions]
    if Path(a.out).exists():raise SystemExit("output exists")
    names=["SF19","BT_A","BT_N51"]
    with ExitStack() as st:
        ref=st.enter_context(chess.engine.SimpleEngine.popen_uci(str(SF),timeout=60));ref.configure({"Threads":1,"Hash":128})
        eng={}
        e=st.enter_context(chess.engine.SimpleEngine.popen_uci(str(SF),timeout=60));e.configure({"Threads":1,"Hash":128,"Move Overhead":0});eng["SF19"]=e
        for n in ("BT_A","BT_N51"):
            e=st.enter_context(chess.engine.SimpleEngine.popen_uci(str(RC1),timeout=60))
            e.configure({"Threads":1,"Hash":128,"Move Overhead":0,"OwnBook":False,"EvalFile":str(NETS[n])});eng[n]=e
        teacher=st.enter_context(chess.engine.SimpleEngine.popen_uci(str(TEACHER_EXE),timeout=60))
        teacher.configure({"EvalFile":str(NETS["BT_N51"]),"Threads":1,"Hash":128,"Move Overhead":0,"CorrHist":0,"GuardKingPressure":0,"IIR":0,"Singular":0,"TM07":1,"ThreatLMR":1,"ThreatOrdering":1})
        rep={"suite":a.suite,"suite_sha256":a.sha,"judge":"Stockfish 19 (same exe)","sf_exe_sha256":sha(SF),"rc1_exe_sha256":sha(RC1),
             "options":{"Threads":1,"Hash":128,"Move Overhead":0},"limits":{"25k":"nodes 25000","12ms":"time 0.012 s"},"results":{}}
        for mode in a.modes.split(","):
            limit=chess.engine.Limit(nodes=25000) if mode=="25k" else chess.engine.Limit(time=.012)
            items=[]
            for i,r in enumerate(pos):
                b=chess.Board(r["fen"]);order=names[i%3:]+names[:i%3]
                sel={n:checked_move(eng[n],b,limit) for n in order}
                best,vals=judge(ref,b,{m for m,_ in sel.values()})
                row={"fen":b.fen(),"category":r.get("category",r.get("phase","unknown")),"judge_best_cp":best}
                for n,(m,pv) in sel.items():row[n]={"move":m.uci(),"loss_cp":best-vals[m],"gross":best>=-150 and best-vals[m]>=150}
                moves={row[n]["move"] for n in names}
                if len(moves)>1:   # own-teacher cross-check only where the engines disagree
                    tv={}
                    for mv in moves:
                        info=teacher.analyse(b,chess.engine.Limit(nodes=400000),game=object(),root_moves=[chess.Move.from_uci(mv)]);tv[mv]=cp(info,b.turn)
                    tb=max(tv.values());row["teacher400k"]={mv:tb-v for mv,v in tv.items()}
                items.append(row)
            summ={n:sum(r[n]["gross"] for r in items) for n in names}
            both=lambda x,y:sum(r[x]["gross"] and r[y]["gross"] for r in items)
            sfok_btbad=[i for i,r in enumerate(items) if not r["SF19"]["gross"] and r["BT_A"]["gross"]]
            btok_sfbad=[i for i,r in enumerate(items) if r["SF19"]["gross"] and not r["BT_A"]["gross"]]
            rep["results"][mode]={"positions":len(items),"gross":summ,"both_gross_SF_BTA":both("SF19","BT_A"),
                "SF_ok_BTA_gross":len(sfok_btbad),"BTA_ok_SF_gross":len(btok_sfbad),"SF_ok_BTA_gross_idx":sfok_btbad,"rows":items}
            print(mode,json.dumps({k:v for k,v in rep["results"][mode].items() if k!="rows" and not k.endswith("idx")}),flush=True)
        rep["release_approved"]=False
    Path(a.out).write_text(json.dumps(rep,indent=1));print("written",a.out)
main()
