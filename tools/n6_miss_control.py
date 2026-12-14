#!/usr/bin/env python3
"""Neutral-perturbation control for n6_miss_diagnosis.py: at ~25k nodes ANY tree change can flip the move, so rule-switch
'rescues' only mean something relative to this noise floor. For every position with a gross A0/B0 move, search with
neutral perturbations (node budgets 20k..35k, Hash 64/256) and record moves, own score and Stockfish loss (from the diagnosis
reference; moves absent there are marked None)."""
import argparse, json
from pathlib import Path
import chess, chess.engine

NODES = (18000, 21000, 23000, 27000, 30000, 35000)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--diag", required=True); ap.add_argument("--exe", required=True)
    ap.add_argument("--net-A0", required=True); ap.add_argument("--net-B0", required=True)
    ap.add_argument("--exclusive-cpu-confirmed", action="store_true")
    a = ap.parse_args()
    if not a.exclusive_cpu_confirmed:
        raise SystemExit("exclusive CPU slot required")
    d = Path(a.diag)
    recs = [json.loads(l) for l in (d / "positions.jsonl").read_text().splitlines()]
    base = {"Threads": 1, "Hash": 128, "Move Overhead": 0, "OwnBook": False}
    out = []
    for k, net in (("A0", a.net_A0), ("B0", a.net_B0)):
        with chess.engine.SimpleEngine.popen_uci(a.exe, timeout=120) as e:
            e.configure({**base, "EvalFile": net})
            for r in recs:
                if not (r["report"][k]["25k"]["gross"] or r["report"][k]["12ms"]["gross"]):
                    continue
                b = chess.Board(r["fen"]); sc = r["stockfish"]["move_scores"]; best = max(sc.values())
                runs = []
                for h in (128, 64, 256):
                    e.configure({"Hash": h})
                    for n in ((25000,) + NODES if h == 128 else (25000,)):
                        i = e.analyse(b, chess.engine.Limit(nodes=n), game=object())
                        mv = i["pv"][0].uci(); cp = i["score"].pov(b.turn).score(mate_score=10000)
                        runs.append({"hash": h, "nodes": n, "move": mv, "cp": cp,
                                     "sf_loss": (best - sc[mv]) if mv in sc else None})
                e.configure({"Hash": 128})
                ok = [x for x in runs if x["sf_loss"] is not None and x["sf_loss"] < 150]
                unk = [x for x in runs if x["sf_loss"] is None]
                out.append({"idx": r["idx"], "net": k, "runs": runs, "non_gross": len(ok), "unknown_move": len(unk), "total": len(runs)})
                print(f"{k} idx {r['idx']}: non-gross {len(ok)}/{len(runs)} unknown {len(unk)}", flush=True)
    (d / "control.json").write_text(json.dumps(out, indent=1))
    print("CONTROL DONE", flush=True)


if __name__ == "__main__":
    main()
