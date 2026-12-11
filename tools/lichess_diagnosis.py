#!/usr/bin/env python3
"""Summarize completed Blackthink Lichess PGNs and compact engine/client logs.

This is a diagnostic only. PGN evaluation comments are unverified observations,
not training labels or proof of a blunder. Search updates from concurrent games
cannot be attributed to individual games unless the log records a game ID on
each update.
"""

from __future__ import annotations

import argparse
import collections
import datetime as dt
import json
import hashlib
import math
import os
import re
import sys
from pathlib import Path
from typing import Any

try:
    import chess
    import chess.pgn
except ImportError as exc:  # pragma: no cover - exercised by the CLI environment
    raise SystemExit("python-chess is required; use the existing lichess-bot venv") from exc


def lower_priority(cpu_limit: int = 6) -> None:
    """Best-effort per-process resource cap; never changes host power/fan settings."""
    try:
        if os.name == "nt":
            import ctypes

            kernel = ctypes.windll.kernel32
            kernel.SetPriorityClass(kernel.GetCurrentProcess(), 0x00004000)  # BELOW_NORMAL_PRIORITY_CLASS
            mask = (1 << min(max(cpu_limit, 1), os.cpu_count() or cpu_limit)) - 1
            kernel.SetProcessAffinityMask(kernel.GetCurrentProcess(), mask)
        else:
            os.nice(10)
            if hasattr(os, "sched_setaffinity"):
                available = sorted(os.sched_getaffinity(0))
                os.sched_setaffinity(0, available[: max(1, min(cpu_limit, len(available)))])
    except (AttributeError, OSError):
        pass


def _outcome_for_blackthink(game: chess.pgn.Game) -> str | None:
    result = game.headers.get("Result")
    if result not in {"1-0", "0-1", "1/2-1/2"}:
        return None
    white = game.headers.get("White", "")
    black = game.headers.get("Black", "")
    if white != "Blackthink" and black != "Blackthink":
        return None
    if result == "1/2-1/2":
        return "draw"
    blackthink_won = (white == "Blackthink" and result == "1-0") or (
        black == "Blackthink" and result == "0-1"
    )
    return "win" if blackthink_won else "loss"


def _termination(game: chess.pgn.Game) -> str:
    header = game.headers.get("Termination", "").strip().lower()
    if "time forfeit" in header or "timeout" in header or "time out" in header:
        return "time_forfeit"
    board = game.end().board()
    if board.is_checkmate():
        return "checkmate"
    automatic = board.outcome(claim_draw=False)
    if automatic is not None and automatic.winner is None:
        return f"automatic_{automatic.termination.name.lower()}"
    if header:
        # Lichess "Normal" does not distinguish resignation from a connection issue.
        return "normal_unspecified" if header == "normal" else "other:" + header
    return "missing_header"


def _parse_clock_control(value: str) -> tuple[float, float] | None:
    match = re.fullmatch(r"(\d+(?:\.\d+)?)\+(\d+(?:\.\d+)?)", value.strip())
    if not match:
        return None
    return float(match.group(1)), float(match.group(2))


def _score_cp(node: chess.pgn.GameNode) -> int | None:
    score = node.eval()
    if score is None:
        return None
    return score.white().score(mate_score=100_000)


def analyze_pgns(directory: Path, limit: int = 100) -> dict[str, Any]:
    files = sorted(directory.glob("*.pgn"), key=lambda path: path.stat().st_mtime, reverse=True)[:limit]
    outcomes: collections.Counter[str] = collections.Counter()
    terminations: collections.Counter[str] = collections.Counter()
    outcomes_by_termination: dict[str, collections.Counter[str]] = collections.defaultdict(collections.Counter)
    controls: dict[str, collections.Counter[str]] = collections.defaultdict(collections.Counter)
    completed = 0
    incomplete = 0
    parse_errors = 0
    ply_count = 0
    eval_positions = 0
    eval_games = 0
    clock_positions = 0
    clock_samples: list[float] = []
    blackthink_move_seconds: list[float] = []
    adverse_eval_jumps = 0
    worst_adverse_jump_cp = 0
    date_values: list[str] = []
    manifest = hashlib.sha256()

    for path in files:
        file_hash = hashlib.sha256(path.read_bytes()).hexdigest()
        manifest.update((path.name + "\0" + file_hash + "\n").encode("utf-8"))
        try:
            with path.open("r", encoding="utf-8-sig", errors="replace") as stream:
                game = chess.pgn.read_game(stream)
        except OSError:
            parse_errors += 1
            continue
        if game is None:
            parse_errors += 1
            continue
        parse_errors += len(game.errors)
        outcome = _outcome_for_blackthink(game)
        if outcome is None:
            incomplete += 1
            continue

        completed += 1
        outcomes[outcome] += 1
        terminal = _termination(game)
        terminations[terminal] += 1
        outcomes_by_termination[terminal][outcome] += 1
        control = game.headers.get("TimeControl", "unknown")
        controls[control][outcome] += 1
        date = game.headers.get("UTCDate") or game.headers.get("Date")
        if date and date != "????.??.??":
            date_values.append(date)

        tc = _parse_clock_control(control)
        initial_clock, increment = tc if tc else (0.0, 0.0)
        previous_clock = {chess.WHITE: initial_clock, chess.BLACK: initial_clock}
        previous_eval: int | None = None
        game_has_eval = False
        for node in game.mainline():
            ply_count += 1
            mover = node.parent.board().turn
            score = _score_cp(node)
            if score is not None:
                eval_positions += 1
                game_has_eval = True
                if previous_eval is not None:
                    delta = score - previous_eval
                    blackthink_moved = (
                        mover == chess.WHITE and game.headers.get("White") == "Blackthink"
                    ) or (mover == chess.BLACK and game.headers.get("Black") == "Blackthink")
                    adverse = (delta < 0) if mover == chess.WHITE else (delta > 0)
                    if blackthink_moved and adverse and abs(delta) >= 300:
                        adverse_eval_jumps += 1
                        worst_adverse_jump_cp = max(worst_adverse_jump_cp, abs(delta))
                previous_eval = score

            remaining = node.clock()
            if remaining is not None:
                clock_positions += 1
                clock_samples.append(float(remaining))
                before = previous_clock[mover]
                spent = before + increment - float(remaining)
                if tc and -0.5 <= spent <= initial_clock + increment + 5.0:
                    if (mover == chess.WHITE and game.headers.get("White") == "Blackthink") or (
                        mover == chess.BLACK and game.headers.get("Black") == "Blackthink"
                    ):
                        blackthink_move_seconds.append(max(0.0, spent))
                previous_clock[mover] = float(remaining)
        eval_games += int(game_has_eval)

    def summary(values: list[float]) -> dict[str, float | int] | None:
        if not values:
            return None
        ordered = sorted(values)
        return {
            "count": len(ordered),
            "median": round(ordered[(len(ordered) - 1) // 2], 3),
            "p95": round(ordered[min(len(ordered) - 1, math.ceil(len(ordered) * 0.95) - 1)], 3),
            "max": round(ordered[-1], 3),
        }

    return {
        "selected_files": len(files),
        "selected_sample_sha256": manifest.hexdigest(),
        "completed_games": completed,
        "incomplete_or_unfinished_files": incomplete,
        "pgn_parse_errors": parse_errors,
        "date_range": [min(date_values), max(date_values)] if date_values else None,
        "outcomes_blackthink": dict(sorted(outcomes.items())),
        "terminations": dict(sorted(terminations.items())),
        "outcomes_by_termination": {
            key: dict(sorted(value.items())) for key, value in sorted(outcomes_by_termination.items())
        },
        "outcomes_by_time_control": {key: dict(sorted(value.items())) for key, value in sorted(controls.items())},
        "mainline_plies": ply_count,
        "eval_annotation_games": eval_games,
        "eval_annotation_positions": eval_positions,
        "candidate_adverse_eval_jumps_ge_300cp": adverse_eval_jumps,
        "largest_candidate_adverse_eval_jump_cp": worst_adverse_jump_cp,
        "eval_annotation_caveat": "Source and POV are not verified; candidate jumps are triage signals, not proven blunders or training labels.",
        "clock_annotation_positions": clock_positions,
        "clock_remaining_seconds": summary(clock_samples),
        "blackthink_elapsed_per_move_seconds": summary(blackthink_move_seconds),
        "clock_caveat": "PGN clock deltas combine engine think time, wrapper overhead, and network/server delay; they do not isolate RTT.",
    }


def _scaled_number(value: str, suffix: str) -> float:
    scale = {"": 1.0, "K": 1_000.0, "M": 1_000_000.0, "B": 1_000_000_000.0}
    return float(value) * scale[suffix.upper()]


def analyze_log(path: Path, since: dt.datetime | None = None) -> dict[str, Any]:
    depth_values: list[int] = []
    nps_values: list[float] = []
    node_values: list[float] = []
    search_starts = 0
    network_events: collections.Counter[str] = collections.Counter()
    first_timestamp: str | None = None
    last_timestamp: str | None = None
    current_time: dt.datetime | None = None
    network_by_day: dict[str, collections.Counter[str]] = collections.defaultdict(collections.Counter)
    patterns = {
        "rate_limited": re.compile(r"RateLimitedError|rate[- ]limited", re.I),
        "read_timeout": re.compile(r"ReadTimeoutError|Read timed out|TimeoutError", re.I),
        "reconnect": re.compile(r"Reconnecting|reconnecting", re.I),
        "engine_failure": re.compile(
            r"(?:engine.*(?:crashed|died unexpectedly|terminated unexpectedly)|EngineTerminatedError|"
            r"engine process exited with (?:code|status) [1-9])",
            re.I,
        ),
    }
    timestamp = re.compile(r"^(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d)")
    depth_re = re.compile(r"Depth:\s*(\d+)")
    nodes_re = re.compile(r"Nodes:\s*([\d.]+)\s*([KMB]?)", re.I)
    speed_re = re.compile(r"Speed:\s*([\d.]+)\s*([KMB]?)nps", re.I)

    with path.open("r", encoding="utf-8", errors="replace") as stream:
        for line in stream:
            stamp = timestamp.match(line)
            if stamp:
                current_time = dt.datetime.strptime(stamp.group(1), "%Y-%m-%d %H:%M:%S")
            if since and current_time and current_time < since:
                continue
            if stamp:
                first_timestamp = first_timestamp or stamp.group(1)
                last_timestamp = stamp.group(1)
            search_starts += int("Searching for wtime" in line)
            if match := depth_re.search(line):
                depth_values.append(int(match.group(1)))
            if match := nodes_re.search(line):
                node_values.append(_scaled_number(match.group(1), match.group(2)))
            if match := speed_re.search(line):
                nps_values.append(_scaled_number(match.group(1), match.group(2)))
            for name, pattern in patterns.items():
                if pattern.search(line):
                    network_events[name] += 1
                    if current_time:
                        network_by_day[current_time.date().isoformat()][name] += 1

    def percentile(values: list[float | int], pct: float) -> float | int | None:
        if not values:
            return None
        ordered = sorted(values)
        return ordered[min(len(ordered) - 1, math.ceil(len(ordered) * pct) - 1)]

    return {
        "log_file": str(path),
        "log_time_range": [first_timestamp, last_timestamp],
        "search_start_records": search_starts,
        "depth_updates": {
            "count": len(depth_values),
            "median": percentile(depth_values, 0.5),
            "p95": percentile(depth_values, 0.95),
            "max": max(depth_values) if depth_values else None,
        },
        "node_updates": len(node_values),
        "nps_updates": {
            "count": len(nps_values),
            "median": percentile(nps_values, 0.5),
            "p95": percentile(nps_values, 0.95),
            "max": max(nps_values) if nps_values else None,
        },
        "network_or_engine_log_events": dict(sorted(network_events.items())),
        "network_or_engine_log_events_by_day": {
            day: dict(sorted(events.items())) for day, events in sorted(network_by_day.items())
        },
        "attribution_caveat": "Concurrent engine updates have no per-update game ID in this log; do not treat these as per-game finals or isolated network RTT.",
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pgn-dir", type=Path, required=True)
    parser.add_argument("--count", type=int, default=100)
    parser.add_argument("--log", type=Path)
    parser.add_argument("--log-since", type=str, help="include log entries at or after YYYY-MM-DD HH:MM:SS")
    parser.add_argument("--normal-priority", action="store_true", help="do not apply the default low-resource process cap")
    args = parser.parse_args(argv)
    if args.count < 1:
        parser.error("--count must be positive")
    if not args.normal_priority:
        lower_priority()
    result: dict[str, Any] = {"pgn": analyze_pgns(args.pgn_dir, args.count)}
    if args.log:
        since = dt.datetime.strptime(args.log_since, "%Y-%m-%d %H:%M:%S") if args.log_since else None
        result["engine_log"] = analyze_log(args.log, since)
    json.dump(result, sys.stdout, indent=2, sort_keys=True)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
