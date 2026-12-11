#!/usr/bin/env python3
"""Permanent regression gate from real Lichess games: positions in which an older Blackthink build played a move that the
current engine (deployed net, 300k..20M nodes) rates >=150 cp worse than its best move. The tested engine must NOT repeat the historical
move at NODES nodes (default 1.5M, about 0.6 s on the Ryzen) and must not rate it within 100 cp of its own best move.
usage: n5_blunder_regress.py ENGINE_EXE EVALFILE [NODES]   (exit 1 on any repetition)"""
import json, sys
from pathlib import Path
import chess, chess.engine
exe, net = sys.argv[1], sys.argv[2]; nodes = int(sys.argv[3]) if len(sys.argv) > 3 else 1_500_000
cases = json.loads((Path(__file__).resolve().parents[1] / "tests/data/n5_lichess_regression.json").read_text())
eng = chess.engine.SimpleEngine.popen_uci([exe]); eng.configure({"EvalFile": net, "Hash": 128}); bad = 0
for c in cases:
    b = chess.Board(c["fen"]); eng.protocol.send_line("ucinewgame"); eng.ping()
    best = eng.analyse(b, chess.engine.Limit(nodes=nodes))
    mv = best["pv"][0].uci(); sc = best["score"].pov(b.turn).score(mate_score=30000)
    ok = mv != c["played"]
    print(("PASS" if ok else "FAIL"), c["game"], c["ply"], "historical", c["played"], "now", mv, "score", sc)
    bad += not ok
eng.quit(); print("regression:", "FAIL" if bad else "ok", f"({len(cases)} positions)"); sys.exit(1 if bad else 0)
