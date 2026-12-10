"""Actual optional-adapter test, with locally verified KQvK and KQvKN tables."""
import argparse
import chess
import chess.engine
from pathlib import Path
p=argparse.ArgumentParser()
p.add_argument("--engine",required=True)
p.add_argument("--net",required=True)
p.add_argument("--tables",required=True)
a=p.parse_args()
board=chess.Board("8/8/8/8/8/2K5/2Q5/k7 w - - 0 1")
with chess.engine.SimpleEngine.popen_uci(a.engine) as engine:
    engine.configure({"EvalFile":str(Path(a.net).resolve())})
    if "Threads" in engine.options: engine.configure({"Threads":1})
    base=engine.analyse(board,chess.engine.Limit(depth=5),game=object())
    engine.configure({"SyzygyPath":str(Path(a.tables).resolve())})
    hit=engine.play(board,chess.engine.Limit(depth=5),game=object(),info=chess.engine.INFO_ALL)
    assert hit.move in board.legal_moves and hit.info.get("string")=="Syzygy root hit",hit
    restricted=next(m for m in board.legal_moves if m!=hit.move)
    r=engine.play(board,chess.engine.Limit(depth=5),root_moves=[restricted],game=object())
    assert r.move==restricted,r
    engine.configure({"SyzygyPath":""})
    off=engine.analyse(board,chess.engine.Limit(depth=5),game=object())
    for k in ("score","nodes","pv","depth"):assert base[k]==off[k],(k,base[k],off[k])
print("root probe, restricted root bypass, disabled exact trace passed")
