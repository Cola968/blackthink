#!/usr/bin/env python3
"""Lease-gated, serial paired UCI timing/parity runner for King-Bucket binaries.

This script does not build engines. It starts only the two explicitly supplied
binaries, one at a time, and requires a Claude-confirmed window ID plus a
successful cpu_fixed lease from the existing n6_leases.py manager.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import os
import queue
import random
import re
import statistics
import subprocess
import sys
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

DEFAULT_POSITIONS = [
    ("start", "startpos"),
    ("kiwipete", "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1"),
    ("promotion_castle", "r3k2r/Pppp1ppp/1b3nbN/nP6/BBP1P3/q4N2/Pp1P2PP/R2Q1RK1 w kq - 0 1"),
    ("middlegame", "r4rk1/1pp1qppp/p1np1n2/2b1p1B1/2B1P1b1/P1NP1N2/1PP1QPPP/R4RK1 w - - 0 10"),
    ("pawn_endgame", "8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1"),
    ("rook_endgame", "6k1/5ppp/8/8/8/8/5PPP/3R2K1 w - - 0 1"),
]

def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()

class UciEngine:
    def __init__(self, path: Path, net: Path, threads: int, hash_mb: int, timeout: float):
        self.path, self.net, self.timeout = path.resolve(), net.resolve(), timeout
        self.proc = subprocess.Popen(
            [str(self.path)], cwd=str(self.path.parent),
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            text=True, encoding="utf-8", errors="replace", bufsize=1,
        )
        self.lines: queue.Queue[str | None] = queue.Queue()
        self.reader = threading.Thread(target=self._read_output, daemon=True)
        self.reader.start()
        self.id_name = ""
        self._send("uci")
        while True:
            line = self._recv()
            if line.startswith("id name "):
                self.id_name = line[8:].strip()
            if line == "uciok":
                break
        for cmd in (f"setoption name Threads value {threads}",
                    f"setoption name Hash value {hash_mb}",
                    "setoption name Move Overhead value 0",
                    f"setoption name EvalFile value {self.net}"):
            self._send(cmd)
        self._ready()

    def _read_output(self) -> None:
        assert self.proc.stdout is not None
        try:
            for line in self.proc.stdout:
                self.lines.put(line.rstrip("\r\n"))
        finally:
            self.lines.put(None)

    def _send(self, cmd: str) -> None:
        if self.proc.poll() is not None:
            raise RuntimeError(f"engine exited before command: {cmd}")
        assert self.proc.stdin is not None
        self.proc.stdin.write(cmd + "\n")
        self.proc.stdin.flush()

    def _recv(self) -> str:
        try:
            line = self.lines.get(timeout=self.timeout)
        except queue.Empty as exc:
            raise TimeoutError(f"UCI timeout from {self.path.name}") from exc
        if line is None:
            raise RuntimeError(f"engine closed stdout: {self.path}")
        return line

    def _ready(self) -> None:
        self._send("isready")
        while self._recv() != "readyok":
            pass

    def search(self, fen: str, nodes_limit: int) -> dict:
        self._send("ucinewgame")
        self._ready()
        self._send("position " + ("startpos" if fen == "startpos" else "fen " + fen))
        self._ready()
        t0 = time.perf_counter_ns()
        self._send(f"go nodes {nodes_limit}")
        last = {}
        bestmove = None
        while True:
            line = self._recv()
            if line.startswith("info "):
                for key in ("depth", "nodes", "nps"):
                    m = re.search(rf"\b{key} (\d+)", line)
                    if m:
                        last[key] = int(m.group(1))
                m = re.search(r"\bscore (cp|mate) (-?\d+)", line)
                if m:
                    last["score"] = (m.group(1), int(m.group(2)))
                m = re.search(r"\bpv (.*)$", line)
                if m:
                    last["pv"] = m.group(1).strip()
            elif line.startswith("bestmove "):
                bestmove = line.split()[1]
                break
        elapsed_ms = (time.perf_counter_ns() - t0) / 1e6
        if not bestmove or "nodes" not in last:
            raise RuntimeError(f"missing bestmove/nodes; last={last}, bestmove={bestmove}")
        last["bestmove"] = bestmove
        last["elapsed_ms"] = elapsed_ms
        last["wall_nps"] = last["nodes"] / (elapsed_ms / 1000.0) if elapsed_ms > 0 else None
        return last

    def close(self) -> None:
        if self.proc.poll() is not None:
            return
        try:
            self._send("quit")
            self.proc.wait(timeout=5)
        except Exception:
            # Only this script's own child process is affected.
            self.proc.kill()
            self.proc.wait(timeout=5)

def load_positions(path: Path | None) -> list[tuple[str, str]]:
    if path is None:
        return DEFAULT_POSITIONS
    data = json.loads(path.read_text(encoding="utf-8"))
    rows = [(str(x["id"]), str(x["fen"])) for x in data]
    if not rows or len({x[0] for x in rows}) != len(rows):
        raise ValueError("positions JSON must be a non-empty list with unique id fields")
    return rows

def percentile(values: list[float], q: float) -> float:
    v = sorted(values)
    i = (len(v) - 1) * q
    lo, hi = math.floor(i), math.ceil(i)
    return v[lo] if lo == hi else v[lo] * (hi - i) + v[hi] * (i - lo)

def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--baseline", type=Path, required=True)
    ap.add_argument("--candidate", type=Path, required=True)
    ap.add_argument("--net", type=Path, required=True)
    ap.add_argument("--expected-net-sha256", required=True)
    ap.add_argument("--baseline-commit", required=True)
    ap.add_argument("--candidate-commit", required=True)
    ap.add_argument("--compiler", required=True)
    ap.add_argument("--flags", required=True)
    ap.add_argument("--window-id", required=True, help="Claude-confirmed coordination request/window ID")
    ap.add_argument("--lease-root", type=Path, required=True)
    ap.add_argument("--lease-module-dir", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True, help="must not already exist")
    ap.add_argument("--positions", type=Path)
    ap.add_argument("--nodes", type=int, default=500_000)
    ap.add_argument("--repeats", type=int, default=6)
    ap.add_argument("--threads", type=int, default=1)
    ap.add_argument("--hash-mb", type=int, default=64)
    ap.add_argument("--timeout", type=float, default=180.0)
    args = ap.parse_args()
    if args.repeats < 6 or args.repeats % 2 or args.nodes <= 0 or args.threads != 1:
        ap.error("require an even repeats count >= 6, nodes > 0 and Threads=1")
    baseline, candidate, net = args.baseline.resolve(), args.candidate.resolve(), args.net.resolve()
    for p in (baseline, candidate, net):
        if not p.is_file():
            ap.error(f"not a file: {p}")
    net_hash = sha256(net)
    if net_hash.lower() != args.expected_net_sha256.lower():
        ap.error(f"network SHA-256 mismatch: got {net_hash}")
    if args.out.exists():
        ap.error(f"refusing to overwrite existing output directory: {args.out}")
    positions = load_positions(args.positions)
    args.out.mkdir(parents=True)
    sys.path.insert(0, str(args.lease_module_dir.resolve()))
    try:
        from n6_leases import Lease
    except Exception as exc:
        ap.error(f"cannot import existing n6_leases.py: {exc}")

    manifest = {
        "window_id": args.window_id,
        "started_utc": datetime.now(timezone.utc).isoformat(),
        "baseline_commit": args.baseline_commit,
        "candidate_commit": args.candidate_commit,
        "baseline_binary_sha256": sha256(baseline),
        "candidate_binary_sha256": sha256(candidate),
        "network_path": net.name,
        "network_sha256": net_hash,
        "compiler": args.compiler,
        "flags": args.flags,
        "threads": args.threads,
        "hash_mb": args.hash_mb,
        "nodes_limit": args.nodes,
        "repeats": args.repeats,
        "positions": [{"id": i, "fen": f} for i, f in positions],
        "order_rule": "arm order alternates by (repeat + position_index) parity",
        "parallel_engine_processes": 1,
    }
    (args.out / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    rows = []
    parity_errors = []
    rng = random.Random(20261221)

    def measure(exe: Path, fen: str) -> dict:
        engine = UciEngine(exe, net, args.threads, args.hash_mb, args.timeout)
        try:
            return engine.search(fen, args.nodes)
        finally:
            engine.close()

    with Lease(args.lease_root, "cpu_fixed", units=2, owner="codex-kb-nps",
               note=f"King-Bucket paired NPS window {args.window_id}",
               timeout=0, max_hold=3600):
        # Warm each arm once on the same position; warm-up results are not included.
        for exe in (baseline, candidate):
            measure(exe, positions[0][1])
        for rep in range(args.repeats):
            order = list(range(len(positions)))
            rng.shuffle(order)
            for pos_index in order:
                pos_id, fen = positions[pos_index]
                arms = (("baseline", baseline), ("candidate", candidate))
                if (rep + pos_index) % 2:
                    arms = tuple(reversed(arms))
                pair = {}
                for arm, exe in arms:  # strict serial execution: at most one engine child
                    pair[arm] = measure(exe, fen)
                b, c = pair["baseline"], pair["candidate"]
                comparable = ("bestmove", "nodes", "depth", "score", "pv")
                mismatch = {k: (b.get(k), c.get(k)) for k in comparable if b.get(k) != c.get(k)}
                if mismatch:
                    parity_errors.append({"repeat": rep, "position": pos_id, "mismatch": mismatch})
                row = {"repeat": rep, "position": pos_id, "baseline": b, "candidate": c,
                       "parity_equal": not mismatch}
                rows.append(row)
                with (args.out / "pairs.jsonl").open("a", encoding="utf-8") as f:
                    f.write(json.dumps(row) + "\n")
    speed_logs = [math.log(r["baseline"]["elapsed_ms"] / r["candidate"]["elapsed_ms"]) for r in rows]
    # Repeats of one FEN are correlated. Bootstrap whole positions, preserving
    # all paired repeats within each sampled position.
    position_logs: dict[str, list[float]] = {}
    for row, log_ratio in zip(rows, speed_logs):
        position_logs.setdefault(row["position"], []).append(log_ratio)
    position_ids = list(position_logs)
    rng = random.Random(20261221)
    boot = []
    for _ in range(5000):
        sampled_ids = [position_ids[rng.randrange(len(position_ids))] for _ in position_ids]
        sample = [value for pos_id in sampled_ids for value in position_logs[pos_id]]
        boot.append(math.exp(statistics.mean(sample)) - 1.0)
    summary = {
        "pairs": len(rows),
        "parity_all_equal": not parity_errors,
        "parity_errors": parity_errors,
        "baseline_median_ms": statistics.median(r["baseline"]["elapsed_ms"] for r in rows),
        "candidate_median_ms": statistics.median(r["candidate"]["elapsed_ms"] for r in rows),
        "geometric_speedup": math.exp(statistics.mean(speed_logs)) - 1.0,
        "bootstrap_95_percent_speedup_ci": [percentile(boot, 0.025), percentile(boot, 0.975)],
        "bootstrap_unit": "position clusters; repeated runs within a position stay together",
        "positions_in_bootstrap": len(position_ids),
        "median_paired_speedup": statistics.median(math.exp(x) - 1.0 for x in speed_logs),
        "baseline_median_wall_nps": statistics.median(r["baseline"]["wall_nps"] for r in rows),
        "candidate_median_wall_nps": statistics.median(r["candidate"]["wall_nps"] for r in rows),
        "completed_utc": datetime.now(timezone.utc).isoformat(),
    }
    (args.out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    with (args.out / "pairs.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["repeat", "position", "arm", "elapsed_ms", "nodes", "wall_nps", "engine_nps", "depth", "score", "bestmove", "pv", "parity_equal"])
        for r in rows:
            for arm in ("baseline", "candidate"):
                x = r[arm]
                w.writerow([r["repeat"], r["position"], arm, x["elapsed_ms"], x["nodes"], x["wall_nps"], x.get("nps"),
                            x.get("depth"), x.get("score"), x["bestmove"], x.get("pv"), r["parity_equal"]])
    print(json.dumps(summary, indent=2))
    return 0 if not parity_errors else 2

if __name__ == "__main__":
    raise SystemExit(main())
