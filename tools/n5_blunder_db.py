#!/usr/bin/env python3
"""Build tests/data/n5_blunder_db.json: the shared blunder database (FEN, historical move, observed error, expected behaviour, engine version,
documented cause) from the earlier replay set (tests/data/n5_lichess_regression.json) and the stage-2 isolation result.
Run tiers (tools/n5_blunder_regress.py): quick = every entry at 1.5M nodes (release gate, <60 s); full = every entry at 5M nodes; holdout = the `split: holdout` entries (every third game by id hash, never used to design a fix) are reported separately.
Entry types: avoid_move (engine must not play `played` and must not rate it within 100 cp of its best), tb_draw (objective tablebase result)."""
import json, sys, hashlib
from pathlib import Path
R = Path(__file__).resolve().parents[1]
def split(game): return "holdout" if int(hashlib.sha256(game.encode()).hexdigest(), 16) % 3 == 0 else "dev"
db = {}
for c in json.loads((R / "tests/data/n5_lichess_regression.json").read_text()):
    db[(c["game"], c["ply"])] = {"id": f"{c['game']}-{c['ply']}", "type": "avoid_move", "fen": c["fen"], "played": c["played"], "observed_error": f"historical move rated {c['best_score_20M'] - c['played_score_20M']} cp below the best move at 20M nodes (best {c['best_20M']})",
        "reference_best": c["best_20M"], "engine_version": f"{c['engine_src']}/{c['engine_sha']}", "cause": "older net/search build (frozen N4); stable disagreement with the current engine at 1.5M-20M nodes, not a code defect",
        "tc": c["tc"], "split": split(c["game"])}
st2 = Path(sys.argv[1]) if len(sys.argv) > 1 else None
if st2 and st2.exists():
    for c in json.loads(st2.read_text())["candidates"]:
        b = c["matrix"]["B1"]; a, z = b["1000000"], b["5000000"]
        if a["gap"] >= 150 and z["gap"] >= 150 and a["best"] == z["best"] and a["best"] != c["played"] and (c["game"], c["ply"]) not in db:
            db[(c["game"], c["ply"])] = {"id": f"{c['game']}-{c['ply']}", "type": "avoid_move", "fen": c["fen"], "played": c["played"], "observed_error": f"{c['kind']}: {c['san']} rated {a['gap']} cp (1M) / {z['gap']} cp (5M) below best {a['best']} by B1",
                "reference_best": a["best"], "engine_version": c["build"], "cause": "class=" + c["class"] + "; accumulator mismatches=" + str(c.get("acc_mismatch")), "tc": "", "split": split(c["game"])}
quick = sorted(db.values(), key=lambda e: e["id"])
out = {"schema": 1, "entries": quick}
(R / "tests/data/n5_blunder_db.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
from collections import Counter
print(len(quick), Counter(e["tier"] for e in quick), Counter(e["split"] for e in quick))
