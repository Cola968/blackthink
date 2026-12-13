"""Exercise the built TM07 UCI option, fixed-node parity and timed boundary."""
from __future__ import annotations

import json
import logging
from pathlib import Path
import sys
import time

import chess
import chess.engine


ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT.parent.parent
ENGINE = ROOT / "build" / "n5" / "tm07" / "candidate.exe"
NET = ROOT / "build" / "n5" / "recovery" / "N5-WDL15-TB-offline" / "wdl-15.bnn"
OUT = ROOT / "build" / "n5" / "tm07" / "functional.json"


class ValidLoadNoticeFilter(logging.Filter):
    """python-chess logs the engine's valid EvalFile info string as unexpected output."""

    def filter(self, record: logging.LogRecord) -> bool:
        return not record.getMessage().endswith(
            "Unexpected engine output: 'info string EvalFile loaded: hidden 256'"
        )


logging.getLogger("chess.engine").addFilter(ValidLoadNoticeFilter())


def open_engine(tm07: bool) -> chess.engine.SimpleEngine:
    engine = chess.engine.SimpleEngine.popen_uci(str(ENGINE), timeout=10)
    options = {
        "EvalFile": str(NET),
        "Threads": 1,
        "Hash": 16,
        "OwnBook": False,
        "Move Overhead": 0,
        "TM07": tm07,
    }
    engine.configure(options)
    return engine


def main() -> int:
    if not ENGINE.is_file() or not NET.is_file():
        raise SystemExit("TM07 candidate or A/WDL15 net is missing")
    first = open_engine(False)
    try:
        option = first.options.get("TM07")
        if option is None or option.default not in (0, "0"):
            raise SystemExit(f"TM07 must be advertised with default 0, got {option}")
        first.ping()
        base_info = first.analyse(chess.Board(), chess.engine.Limit(nodes=5000))
    finally:
        first.quit()

    second = open_engine(True)
    try:
        second.ping()
        tm_info = second.analyse(chess.Board(), chess.engine.Limit(nodes=5000))
    finally:
        second.quit()
    base = {
        "bestmove": base_info["pv"][0].uci(),
        "score_cp": base_info["score"].relative.score(mate_score=100000),
        "depth": base_info.get("depth"),
        "nodes": base_info.get("nodes"),
        "pv": [move.uci() for move in base_info.get("pv", [])],
    }
    enabled = {
        "bestmove": tm_info["pv"][0].uci(),
        "score_cp": tm_info["score"].relative.score(mate_score=100000),
        "depth": tm_info.get("depth"),
        "nodes": tm_info.get("nodes"),
        "pv": [move.uci() for move in tm_info.get("pv", [])],
    }
    if base != enabled:
        raise SystemExit(f"fixed-node output differs with TM07: {base} vs {enabled}")

    timed = open_engine(True)
    try:
        timed.ping()
        start = time.perf_counter()
        result = timed.play(
            chess.Board(),
            chess.engine.Limit(white_clock=2.0, black_clock=2.0, remaining_moves=30),
        )
        elapsed = time.perf_counter() - start
        if result.move is None:
            raise SystemExit("timed search returned no move")
        # With 2 seconds and 30 moves to go, the configured hard limit is
        # min(2, (2/30)*3) = 0.2s. Allow 100ms for Windows scheduling/UCI.
        hard_limit_s = 0.2
        if elapsed > hard_limit_s + 0.1:
            raise SystemExit(f"timed search exceeded hard limit tolerance: {elapsed:.3f}s")
    finally:
        timed.quit()

    result = {
        "tm07_default": option.default,
        "fixed_nodes_5000_off": base,
        "fixed_nodes_5000_on": enabled,
        "fixed_node_parity": base == enabled,
        "timed_bestmove": result.move.uci(),
        "timed_elapsed_s": round(elapsed, 4),
        "configured_hard_limit_s": hard_limit_s,
        "hard_limit_tolerance_s": 0.1,
    }
    OUT.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

