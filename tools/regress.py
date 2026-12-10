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
from sprt import parse_opts


def parse_epd(path):
    out = []
    for n, raw in enumerate(Path(path).read_text().splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        parts = [p.strip() for p in line.split(";") if p.strip()]
        fen_ops = parts[0].split()
        # Accept both the normal four-field EPD and a full six-field FEN.
        # The existing suite uses six fields; the earlier parser treated
        # "0 1 bm ..." as opcode "0", silently dropping all best moves.
        full = len(fen_ops)>=6 and fen_ops[4].isdigit() and fen_ops[5].isdigit()
        end = 6 if full else 4
        fen = " ".join(fen_ops[:end]) + ("" if full else " 0 1")
        ops = {}
        first = " ".join(fen_ops[end:])
        rest = ([first] if first else []) + parts[1:]
        for p in rest:
            toks = shlex.split(p)
            if toks:
                ops[toks[0]] = toks[1:]
        if not (ops.get("bm") or ops.get("am")):
            raise ValueError(f"line {n} has no best/avoid move constraint")
        board = chess.Board(fen)
        for key in ("bm","am"):
            for san in ops.get(key,[]):
                board.parse_san(san)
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
    ap.add_argument("--json")
    ap.add_argument("--option",action="append",default=[],help="engine UCI option NAME=VALUE")
    a = ap.parse_args()
    try:
        eng = chess.engine.SimpleEngine.popen_uci(a.engine)
    except Exception as e:  # noqa: BLE001
        print("cannot start engine:", e)
        return 2
    cfg = {"Hash": a.hash, **parse_opts(a.option)}
    if a.net:
        cfg["EvalFile"] = a.net
    if "Threads" in eng.options:
        cfg["Threads"] = 1
    if "EvalMode" in eng.options:
        cfg["EvalMode"] = "nnue"
    if any(k.lower() in ("syzygypath","bookfile","ownbook") for k in cfg):
        eng.quit()
        print("do not inject book/tablebase options")
        return 2
    if "SyzygyPath" in eng.options:
        cfg["SyzygyPath"] = ""
    if "OwnBook" in eng.options:
        cfg["OwnBook"] = False
    try:
        eng.configure(cfg)
    except Exception as e:
        eng.quit()
        print("invalid engine option:",e)
        return 2
    limit = chess.engine.Limit(depth=a.depth) if a.depth else chess.engine.Limit(time=a.movetime / 1000) if a.movetime else chess.engine.Limit(nodes=a.nodes)
    results, fails = [], 0
    for pos in parse_epd(a.epd):
        board = chess.Board(pos["fen"])
        res = eng.play(board, limit, game=object(), info=chess.engine.INFO_ALL)
        san = board.san(res.move)
        best = [board.parse_san(m) for m in pos["bm"]]
        avoid = [board.parse_san(m) for m in pos["am"]]
        ok = (not best or res.move in best) and res.move not in avoid
        fails += not ok
        results.append({**pos, "played": san, "ok": ok, "score": str(res.info.get("score")), "nodes": res.info.get("nodes"),
                        "time_seconds": res.info.get("time"), "depth": res.info.get("depth")})
        print(("ok   " if ok else "FAIL ") + f"{pos['id']:<32} played {san:<8} bm {pos['bm']} am {pos['am']}  {res.info.get('score')}")
    eng.quit()
    print(f"{len(results) - fails}/{len(results)} passed")
    if a.json:
        Path(a.json).write_text(json.dumps(results, indent=1))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())

