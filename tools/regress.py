#!/usr/bin/env python3
"""EPD regression runner for known engine failures (e.g. blunders from Lichess games).

  regress.py --engine BIN [--net NET] [--epd tests/regress/positions.epd] [--nodes 50000 | --depth D | --movetime MS] [--hash 16] [--json out.json]

Each EPD line: FEN fields, then `bm SAN...;` (the engine's move must be one of them) and/or `am SAN...;` (the engine's move must not be one of them), `id "..."`, `c0 "..."`.
Exit code 0 = all positions pass, 1 = failures, 2 = usage/engine error. Deterministic with --nodes/--depth (single thread). Lichess source of truth: put game URL and the move
that was played into c0 so the case stays traceable."""
import argparse
import json
import shlex
import sys
from pathlib import Path

import chess
import chess.engine


def parse_epd(path):
    out = []
    for n, raw in enumerate(Path(path).read_text().splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        parts = [p.strip() for p in line.split(";") if p.strip()]
        fen_ops = parts[0].split()
        fen = " ".join(fen_ops[:4]) + " 0 1"
        ops = {}
        first = " ".join(fen_ops[4:])
        rest = ([first] if first else []) + parts[1:]
        for p in rest:
            toks = shlex.split(p)
            if toks:
                ops[toks[0]] = toks[1:]
        out.append({"line": n, "fen": fen, "bm": ops.get("bm", []), "am": ops.get("am", []), "id": " ".join(ops.get("id", [f"line{n}"])), "c0": " ".join(ops.get("c0", []))})
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--engine", required=True)
    ap.add_argument("--net")
    ap.add_argument("--epd", default=str(Path(__file__).resolve().parent.parent / "tests" / "regress" / "positions.epd"))
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--nodes", type=int, default=50000)
    g.add_argument("--depth", type=int)
    g.add_argument("--movetime", type=int)
    ap.add_argument("--hash", type=int, default=16)
    ap.add_argument("--option", action="append", default=[], help="UCI option NAME=VALUE (repeatable), e.g. Singular=1")
    ap.add_argument("--json")
    a = ap.parse_args()
    try:
        eng = chess.engine.SimpleEngine.popen_uci(a.engine)
    except Exception as e:  # noqa: BLE001
        print("cannot start engine:", e)
        return 2
    cfg = {"Hash": a.hash}
    if a.net:
        cfg["EvalFile"] = a.net
    for o in a.option:
        k, v = o.split("=", 1)
        cfg[k] = int(v) if v.lstrip("-").isdigit() else v
    eng.configure({k: v for k, v in cfg.items() if k in eng.options})
    limit = chess.engine.Limit(depth=a.depth) if a.depth else chess.engine.Limit(time=a.movetime / 1000) if a.movetime else chess.engine.Limit(nodes=a.nodes)
    results, fails = [], 0
    for pos in parse_epd(a.epd):
        board = chess.Board(pos["fen"])
        res = eng.play(board, limit, info=chess.engine.INFO_SCORE)
        san = board.san(res.move)
        ok = (not pos["bm"] or san in pos["bm"]) and san not in pos["am"]
        fails += not ok
        results.append({**pos, "played": san, "ok": ok, "score": str(res.info.get("score"))})
        print(("ok   " if ok else "FAIL ") + f"{pos['id']:<32} played {san:<8} bm {pos['bm']} am {pos['am']}  {res.info.get('score')}")
    eng.quit()
    print(f"{len(results) - fails}/{len(results)} passed")
    if a.json:
        Path(a.json).write_text(json.dumps(results, indent=1))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
