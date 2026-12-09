#!/usr/bin/env python3
"""Feasibility numbers for incrementally updated threat inputs (docs/V0.5/N5-DESIGN.md step 2), from real self-play games (bt_selfplay JSON lines).

Threat feature = (attacker colour, attacker type, victim colour, victim type, victim square): "this piece attacks that piece". For every position of every game
the set of such features is built with python-chess attack maps; per move the symmetric difference to the previous position is the number of rows an accumulator update would
add/remove (each changed feature = one L1-row add/sub), compared with the 2-4 rows of the current piece-square update. Reports: active threats per position, changed
threat features per move (mean / p90 / max, by move type), plus the plain piece-square rows per move (2 for a quiet move, 3 for a capture, ...) for reference. The feature
space size of the full (attacker, victim) x victim-square table is 2*6*2*6*64 = 9,216 per perspective before any restriction.
  threat_stats.py GAMES.jsonl [--max-games 60]"""
import argparse
import json
import statistics
import sys

import chess


def threats(b):
    s = set()
    for sq, p in b.piece_map().items():
        for t in b.attacks(sq):
            v = b.piece_at(t)
            if v is not None:
                s.add((p.color, p.piece_type, v.color, v.piece_type, t))
    return s


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("games")
    ap.add_argument("--max-games", type=int, default=60)
    a = ap.parse_args()
    games = [json.loads(l) for l in open(a.games) if l.strip()][:a.max_games]
    active, delta = [], {"quiet": [], "capture": [], "pawn": [], "king": [], "all": []}
    for g in games:
        b = chess.Board()
        prev = threats(b)
        for mv in g["moves"]:
            m = chess.Move.from_uci(mv)
            kind = "capture" if b.is_capture(m) else "king" if b.piece_type_at(m.from_square) == chess.KING else "pawn" if b.piece_type_at(m.from_square) == chess.PAWN else "quiet"
            b.push(m)
            cur = threats(b)
            d = len(cur ^ prev)
            delta[kind].append(d)
            delta["all"].append(d)
            active.append(len(cur))
            prev = cur
    def stat(x):
        x = sorted(x)
        return {"n": len(x), "mean": round(statistics.mean(x), 1), "p90": x[int(0.9 * (len(x) - 1))], "max": x[-1]} if x else {}
    out = {"games": len(games), "positions": len(active), "active_threats_per_position": stat(active), "changed_threat_features_per_move": {k: stat(v) for k, v in delta.items()}}
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    sys.exit(main())
