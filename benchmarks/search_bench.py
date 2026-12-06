#!/usr/bin/env python3
"""Measure fixed-depth and fixed-time UCI searches on a frozen FEN suite."""

import argparse
import csv
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import platform
import statistics
import sys

import chess
import chess.engine

from run import ROOT, digest, engine, search


def load_positions(path):
    positions = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        name, fen = (part.strip() for part in line.split("|", maxsplit=1))
        board = chess.Board(fen)
        if not name or name in positions or not board.is_valid() or board.is_game_over():
            raise ValueError(f"Ungültige Benchmarkstellung: {line}")
        positions[name] = board
    if not positions:
        raise ValueError("Der Benchmark benötigt mindestens eine Stellung.")
    return positions


def benchmark(args):
    positions_file = ROOT / "positions.fen"
    positions = load_positions(positions_file)
    modes = [
        ("depth", chess.engine.Limit(depth=args.depth)),
        ("movetime", chess.engine.Limit(time=args.move_ms / 1000)),
    ]
    meta = {
        "commit": args.commit, "binary": args.candidate.name,
        "binary_sha256": digest(args.candidate), "positions_sha256": digest(positions_file),
        "runner_sha256": digest(Path(__file__)), "uci_helper_sha256": digest(ROOT / "run.py"),
        "platform": platform.platform(), "cpu": args.cpu or platform.processor(),
        "logical_cpus": os.cpu_count(), "python": platform.python_version(),
        "chess": chess.__version__, "depth": args.depth, "move_ms": args.move_ms,
        "repetitions": args.repetitions, "started_utc": datetime.now(timezone.utc).isoformat(),
    }
    rows = []
    with engine(args.candidate, {}, 30, args.move_overhead_ms) as (process, description):
        meta["engine"] = description
        for mode, limit in modes:
            for repetition in range(1, args.repetitions + 1):
                for name, board in positions.items():
                    result, wall_ms = search(process, board, limit, object())
                    try:
                        info = result.info
                        row = {
                            "mode": mode, "repetition": repetition, "position": name,
                            "bestmove": result.move.uci(), "depth": info["depth"],
                            "nodes": info["nodes"], "nps": info["nps"],
                            "uci_ms": round(info["time"] * 1000, 3), "wall_ms": round(wall_ms, 3),
                        }
                    except KeyError as error:
                        raise ValueError(f"Fehlende UCI-Telemetrie in {mode}/{name}: {error}") from error
                    rows.append(row)
    meta["finished_utc"] = datetime.now(timezone.utc).isoformat()
    args.out.mkdir(parents=True, exist_ok=False)
    with (args.out / "search.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    (args.out / "search.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    lines = [
        "# Stellungsbenchmark", "",
        "| Modus | Suchen | Ø Tiefe | Ø UCI-NPS | Knoten gesamt | UCI ms gesamt | Reale ms gesamt |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for mode, _ in modes:
        group = [row for row in rows if row["mode"] == mode]
        depth = statistics.mean(row["depth"] for row in group)
        nps = statistics.mean(row["nps"] for row in group)
        nodes = sum(row["nodes"] for row in group)
        uci_ms = sum(row["uci_ms"] for row in group)
        wall_ms = sum(row["wall_ms"] for row in group)
        lines.append(f"| {mode} | {len(group)} | {depth:.2f} | {nps:.0f} | {nodes} | "
                     f"{uci_ms:.0f} | {wall_ms:.3f} |")
    lines.extend(["", "UCI-Werte stammen aus der letzten gemeldeten Suchiteration. "
                  "Die reale Zeit umfasst den vollständigen UCI-Aufruf und die Synchronisierung "
                  "einer neuen Partie pro Stellung."])
    report = "\n".join(lines) + "\n"
    (args.out / "search.md").write_text(report, encoding="utf-8")
    print(f"Recorded {len(rows)} searches.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidate", required=True, type=lambda s: Path(s).resolve(strict=True))
    parser.add_argument("--commit", required=True)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--cpu")
    parser.add_argument("--depth", type=int, default=5)
    parser.add_argument("--move-ms", type=int, default=100)
    parser.add_argument("--move-overhead-ms", type=int, default=0)
    parser.add_argument("--repetitions", type=int, default=3)
    args = parser.parse_args()
    if min(args.depth, args.move_ms, args.repetitions) <= 0 or args.move_overhead_ms < 0:
        parser.error("Tiefe, Suchzeit und Wiederholungen müssen positiv sein.")
    if args.out.exists():
        parser.error("--out muss auf ein neues Verzeichnis zeigen.")
    try:
        benchmark(args)
    except (OSError, ValueError, TimeoutError, chess.engine.EngineError) as error:
        print(f"{type(error).__name__}: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
