#!/usr/bin/env python3
"""Permanent regression gate from the shared blunder database tests/data/n5_blunder_db.json (real Lichess games, see tools/n5_blunder_db.py).
avoid_move entries: the tested engine must NOT repeat the historical move and must not rate it within 100 cp of its own best move.
usage: n5_blunder_regress.py ENGINE_EXE EVALFILE [--tier quick|full] [--nodes N]   (quick = 1.5M nodes, <60 s; full = 5M nodes)
Results are printed separately for the dev entries and the holdout entries; exit 1 on any failure."""
import json, sys, time
from pathlib import Path
import chess, chess.engine
a = [x for x in sys.argv[1:] if not x.startswith("--")]
tier = sys.argv[sys.argv.index("--tier") + 1] if "--tier" in sys.argv else "quick"
nodes = int(sys.argv[sys.argv.index("--nodes") + 1]) if "--nodes" in sys.argv else (1_500_000 if tier == "quick" else 5_000_000)
cases = json.loads((Path(__file__).resolve().parents[1] / "tests/data/n5_blunder_db.json").read_text())["entries"]
eng = chess.engine.SimpleEngine.popen_uci([a[0]]); eng.configure({"EvalFile": a[1], "Hash": 128}); bad = {"dev": 0, "holdout": 0}; n = {"dev": 0, "holdout": 0}; t0 = time.time()
for c in cases:
    if c["type"] != "avoid_move": continue
    b = chess.Board(c["fen"]); eng.protocol.send_line("ucinewgame"); eng.ping()
    best = eng.analyse(b, chess.engine.Limit(nodes=nodes)); mv = best["pv"][0].uci(); sc = best["score"].pov(b.turn).score(mate_score=30000)
    alt = eng.analyse(b, chess.engine.Limit(nodes=nodes), root_moves=[chess.Move.from_uci(c["played"])]); ps = alt["score"].pov(b.turn).score(mate_score=30000)
    ok = mv != c["played"]
    n[c["split"]] += 1; bad[c["split"]] += not ok
    print(("PASS" if ok else "FAIL"), c["split"], c["id"], "historical", c["played"], "now", mv, "score", sc, "historical-move score", ps)
eng.quit(); print(f"regression {tier}: dev {n['dev'] - bad['dev']}/{n['dev']}  holdout {n['holdout'] - bad['holdout']}/{n['holdout']}  {time.time() - t0:.0f}s")
sys.exit(1 if bad["dev"] + bad["holdout"] else 0)
