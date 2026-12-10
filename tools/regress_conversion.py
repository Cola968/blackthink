#!/usr/bin/env python3
"""Independent endgame conversion diagnostic. Local tables are oracle/defence
only: never supplied to Blackthink and never used as training labels or SPRT.
Starts with frozen four-piece KQKN positions at halfmove=0.
"""
import argparse
import hashlib
import json
from pathlib import Path
import chess
import chess.engine
import chess.pgn
import chess.syzygy
from sprt import adjudicate_position


def sha(path):
    with open(path,"rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()


def rank_move(board,move,tables):
    child=board.copy(stack=True)
    zero=board.is_zeroing(move)
    child.push(move)
    end=adjudicate_position(child)
    if end:return (0,0) if end.winner is None else (2 if end.winner==board.turn else -2,1)
    wdl=-tables.probe_wdl(child);dtz=tables.probe_dtz(child)
    distance=1 if zero else abs(dtz)+1
    # Conservative DTZ policy for this narrow fixture, not a general
    # tablebase integration or exact DTM oracle.
    if abs(wdl)==1 or (wdl and child.halfmove_clock+abs(dtz)>100):wdl=0
    return wdl, -distance if wdl==2 else distance if wdl==-2 else 0


def select(board,tables):
    return max(board.legal_moves,key=lambda m:(rank_move(board,m,tables),m.uci()))


def play(eng,board,tables,nodes,index,oracle=False,max_plies=200):
    g=chess.pgn.Game();g.setup(board)
    g.headers.update(Event=f"Blackthink KQKN holdout {index}",
        White="DTZ policy" if oracle else "Blackthink (Syzygy disabled)",Black="DTZ policy")
    node=g;start=board.ply();first_loss=None
    for _ in range(max_plies):
        if adjudicate_position(board):break
        move=(eng.play(board,chess.engine.Limit(nodes=nodes),game=g).move
              if not oracle and board.turn==chess.WHITE else select(board,tables))
        if move is None or move not in board.legal_moves:raise ValueError("illegal/absent conversion move")
        node=node.add_variation(move);board.push(move)
        if not oracle and board.turn==chess.BLACK and first_loss is None:
            result=adjudicate_position(board)
            if result and result.winner!=chess.WHITE:
                first_loss=board.ply()-start
            elif not result and tables.probe_wdl(board)!=-2:
                first_loss=board.ply()-start
    result=adjudicate_position(board)
    g.headers["Result"]=result.result() if result else "*"
    return dict(index=index,mode="oracle" if oracle else "engine",result=g.headers["Result"],
        plies=board.ply()-start,termination=result.termination.name if result else "PLY_CAP",
        first_white_move_losing_unconditional_wdl=first_loss),str(g)


def run(a):
    fens=json.loads(a.suite.read_text())
    if not fens or len(fens)!=len(set(fens)):raise ValueError("empty or duplicate suite")
    # Freeze all assets and fail closed on missing table coverage.
    hashes={str(p.resolve()):sha(p) for p in (a.engine,a.net,a.suite)}
    files=list(a.tables.glob("*.rtbw"))+list(a.tables.glob("*.rtbz"))
    if not files:raise ValueError("missing local mathematical tables")
    hashes.update({str(p.resolve()):sha(p) for p in files})
    a.out.mkdir(parents=True,exist_ok=False)
    rows=[];pg=[]
    with chess.syzygy.open_tablebase(str(a.tables)) as tb:
        with chess.engine.SimpleEngine.popen_uci(str(a.engine),timeout=30) as e:
            if "EvalFile" not in e.options:raise ValueError("engine lacks EvalFile")
            opts={"EvalFile":str(a.net.resolve())}
            for k,v in (("Threads",1),("Hash",16),("SyzygyPath",""),("OwnBook",False),("EvalMode","nnue")):
                if k in e.options:opts[k]=v
            e.configure(opts);e.ping()
            for i,fen in enumerate(fens,1):
                b=chess.Board(fen)
                pc={p.symbol() for p in b.piece_map().values()}
                if not b.is_valid() or len(b.piece_map())!=4 or pc!={"K","Q","k","n"} or b.halfmove_clock!=0 or tb.probe_wdl(b)!=(2 if b.turn else -2):
                    raise ValueError(f"invalid or not unconditional white-win fixture {i}")
                # Independently confirm the defense policy does not spoil a win.
                result,g=play(e,b.copy(),tb,a.nodes,i,oracle=True)
                if result["result"]!="1-0":raise ValueError(f"oracle control failed {i}")
                rows.append(result);pg.append(g)
                result,g=play(e,b.copy(),tb,a.nodes,i)
                rows.append(result);pg.append(g)
                print(i,result["result"],result["termination"],flush=True)
    if any(sha(p)!=v for p,v in hashes.items()):raise ValueError("input changed")
    engine=[r for r in rows if r["mode"]=="engine"]
    out=dict(inputs_sha256=hashes,nodes=a.nodes,results=rows,
             wins=sum(r["result"]=="1-0" for r in engine),cases=len(engine),
             note="targeted conversion diagnostic, not overall Elo; tables used outside engine only")
    (a.out/"report.json").write_text(json.dumps(out,indent=2)+"\n")
    (a.out/"games.pgn").write_text("\n\n".join(pg)+"\n")
    print(f'{out["wins"]}/{out["cases"]} converted')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("engine","net","tables","suite","out"):
        p.add_argument("--"+name,type=Path,required=True)
    p.add_argument("--nodes",type=int,default=20000)
    a=p.parse_args()
    if a.nodes<1:p.error("positive nodes required")
    run(a)
if __name__=="__main__":main()
