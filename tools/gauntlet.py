#!/usr/bin/env python3
"""Gauntlet runner for Elo calibration: Blackthink versions vs. reference engines.

Plays paired openings (both colours) of each Blackthink version against each opponent in
an opponents file under identical conditions, and appends one JSON line per game to
<out>/games.jsonl (raw data) plus the PGN to <out>/games.pgn. Re-running resumes: pairs that
are already in games.jsonl are skipped. Reuses the validated game loop of tools/sprt.py
(python-chess validates every move; independent clocks; time forfeits are recorded).

Opponents file (JSON list): {"id", "command": [...], "options": {...}}.
"""
import argparse
import concurrent.futures as cf
import json
import os
import sys
import threading

import chess
import chess.engine
import chess.pgn

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sprt import play  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--blackthink", action="append", required=True, metavar="NAME=PATH",
                    help="Blackthink build to test, e.g. v02=/path/blackthink-v02 (repeatable)")
    ap.add_argument("--opponents", required=True)
    ap.add_argument("--openings", default="tools/openings/balanced_8ply.txt")
    ap.add_argument("--tc", default="10+0.1")
    ap.add_argument("--pairs", type=int, default=50, help="opening pairs per (version, opponent)")
    ap.add_argument("--concurrency", type=int, default=2)
    ap.add_argument("--hash", type=int, default=16, help="Hash (MB) for engines that have the option")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()

    base, inc = (float(x) for x in a.tc.split("+"))
    openings = [l.strip() for l in open(a.openings) if l.strip() and not l.startswith("#")]
    opponents = json.load(open(a.opponents))
    versions = dict(x.split("=", 1) for x in a.blackthink)
    os.makedirs(a.out, exist_ok=True)
    jl_path, pgn_path = os.path.join(a.out, "games.jsonl"), os.path.join(a.out, "games.pgn")
    done = set()
    if os.path.exists(jl_path):
        for line in open(jl_path):
            r = json.loads(line)
            done.add((r["version"], r["opponent"], r["pair"]))
    lock = threading.Lock()

    def configure(eng, opts):
        for k, v in opts.items():
            if k in eng.options:
                eng.configure({k: v})
            else:
                raise RuntimeError(f"option {k!r} not supported")

    def run_pair(ver, opp, idx):
        if (ver, opp["id"], idx) in done:
            return
        cand = chess.engine.SimpleEngine.popen_uci(versions[ver])
        other = chess.engine.SimpleEngine.popen_uci(opp["command"])
        try:
            if "Hash" in cand.options:
                cand.configure({"Hash": a.hash})
            if "Hash" in other.options:
                other.configure({"Hash": a.hash})
            configure(other, opp.get("options", {}))
            opening = openings[idx % len(openings)]
            for cand_white in (True, False):
                board, result, reason, forfeiter = play({"candidate": cand, "baseline": other}, cand_white,
                                                        opening, base, inc)
                score = {"1-0": 1.0, "0-1": 0.0, "1/2-1/2": 0.5}[result]
                cand_pts = score if cand_white else 1.0 - score
                g = chess.pgn.Game.from_board(board)
                w, b = (ver, opp["id"]) if cand_white else (opp["id"], ver)
                g.headers.update({"Event": "Blackthink calibration gauntlet", "Round": f"{idx + 1}.{1 if cand_white else 2}",
                                  "White": w, "Black": b, "Result": result, "Termination": reason, "TimeControl": a.tc})
                rec = {"version": ver, "opponent": opp["id"], "pair": idx, "opening": opening,
                       "blackthink_white": cand_white, "result": result, "blackthink_points": cand_pts,
                       "termination": reason, "forfeit": forfeiter, "plies": board.ply(), "tc": a.tc}
                with lock:
                    with open(jl_path, "a") as f:
                        f.write(json.dumps(rec) + "\n")
                    with open(pgn_path, "a") as f:
                        print(g, file=f, end="\n\n")
        finally:
            cand.quit()
            other.quit()

    jobs = [(v, o, i) for i in range(a.pairs) for o in opponents for v in versions]
    print(f"{len(jobs)} pairs planned, {len(done)} games already recorded", flush=True)
    with cf.ThreadPoolExecutor(a.concurrency) as ex:
        for f in cf.as_completed([ex.submit(run_pair, *j) for j in jobs]):
            f.result()
    print("gauntlet complete")


if __name__ == "__main__":
    main()
