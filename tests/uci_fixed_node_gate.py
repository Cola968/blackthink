#!/usr/bin/env python3
"""Synchronous UCI fixed-node probe.

Unlike batch-piping "go ...\nquit", this waits for uciok, readyok, and the
search's bestmove before sending the next command. It is intentionally not run
by default: engine searches need an explicitly assigned CPU window.

Usage:
  python tests/uci_fixed_node_gate.py ENGINE --net NET --fen FEN --nodes 30000
  python tests/uci_fixed_node_gate.py ENGINE --net NET --fen FEN --nodes 30000 \
      --option Singular=1 --option Hash=64

Repeat --fen to probe several positions. Each FEN gets a fresh engine process,
so the test does not silently reuse TT/history from a prior position.
"""
from __future__ import annotations

import argparse
import json
import queue
import re
import subprocess
import sys
import threading
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Optional

try:
    import chess
except ImportError as exc:
    raise SystemExit("python-chess is required: python -m pip install python-chess") from exc


@dataclass
class SearchResult:
    bestmove: str
    score_kind: Optional[str] = None
    score: Optional[int] = None
    depth: Optional[int] = None
    seldepth: Optional[int] = None
    nodes: Optional[int] = None
    elapsed_ms: Optional[int] = None


class UciProcess:
    def __init__(self, exe: str, timeout: float):
        self.timeout = timeout
        self.proc = subprocess.Popen(
            [exe], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT, text=True, encoding="utf-8",
            errors="replace", bufsize=1,
        )
        self.lines: queue.Queue[Optional[str]] = queue.Queue()
        self.reader = threading.Thread(target=self._read_output, daemon=True)
        self.reader.start()
        self.transcript: list[str] = []

    def _read_output(self) -> None:
        assert self.proc.stdout is not None
        for line in self.proc.stdout:
            self.lines.put(line.rstrip("\r\n"))
        self.lines.put(None)

    def send(self, command: str) -> None:
        if self.proc.poll() is not None:
            raise RuntimeError(f"engine exited before command: {command}")
        assert self.proc.stdin is not None
        self.proc.stdin.write(command + "\n")
        self.proc.stdin.flush()

    def until(self, predicate, label: str, timeout: Optional[float] = None) -> list[str]:
        deadline = time.monotonic() + (self.timeout if timeout is None else timeout)
        seen: list[str] = []
        while time.monotonic() < deadline:
            try:
                line = self.lines.get(timeout=max(0.01, deadline - time.monotonic()))
            except queue.Empty:
                break
            if line is None:
                raise RuntimeError(f"engine closed stdout before {label}; tail={seen[-8:]}")
            seen.append(line)
            self.transcript.append(line)
            if predicate(line):
                return seen
        raise TimeoutError(f"timed out waiting for {label}; tail={seen[-8:]}")

    def close(self) -> None:
        if self.proc.poll() is None:
            try:
                self.send("quit")
                self.proc.wait(timeout=3)
            except Exception:
                # Only this harness's child process is eligible for cleanup.
                self.proc.terminate()
                try:
                    self.proc.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    self.proc.kill()
                    self.proc.wait(timeout=2)
        if self.proc.stdout:
            self.proc.stdout.close()
        if self.proc.stdin:
            self.proc.stdin.close()


def parse_info(line: str, result: SearchResult) -> None:
    if not line.startswith("info "):
        return
    fields = line.split()
    def value(key: str) -> Optional[int]:
        try:
            return int(fields[fields.index(key) + 1])
        except (ValueError, IndexError):
            return None
    result.depth = value("depth") if value("depth") is not None else result.depth
    result.seldepth = value("seldepth") if value("seldepth") is not None else result.seldepth
    result.nodes = value("nodes") if value("nodes") is not None else result.nodes
    result.elapsed_ms = value("time") if value("time") is not None else result.elapsed_ms
    try:
        i = fields.index("score")
        result.score_kind, raw = fields[i + 1], fields[i + 2]
        result.score = int(raw)
    except (ValueError, IndexError):
        pass


def probe(exe: str, net: str, fen: str, nodes: int, hash_mb: int, options: list[str], timeout: float) -> SearchResult:
    board = chess.Board(fen)
    engine = UciProcess(exe, timeout)
    result: Optional[SearchResult] = None
    try:
        engine.send("uci")
        handshake = engine.until(lambda s: s == "uciok", "uciok")
        advertised = "\n".join(handshake)
        for option in [f"EvalFile={net}", "Threads=1", f"Hash={hash_mb}", *options]:
            if "=" not in option:
                raise ValueError(f"expected Name=Value option: {option}")
            name, value = option.split("=", 1)
            if not any(re.search(rf"^option name {re.escape(name)}(?: type |$)", row)
                       for row in advertised.splitlines()):
                raise RuntimeError(f"engine does not advertise requested UCI option {name!r}")
            engine.send(f"setoption name {name} value {value}")
        engine.send("isready")
        engine.until(lambda s: s == "readyok", "readyok")
        engine.send("ucinewgame")
        engine.send(f"position fen {fen}")
        engine.send(f"go nodes {nodes}")
        result = SearchResult(bestmove="")
        lines = engine.until(lambda s: s.startswith("bestmove "), "bestmove")
        best_line = next(line for line in reversed(lines) if line.startswith("bestmove "))
        result.bestmove = best_line.split()[1]
        # The line reader may have queued info lines before bestmove; retain the
        # complete transcript and parse the last reported iteration.
        for line in engine.transcript:
            parse_info(line, result)
        move = chess.Move.from_uci(result.bestmove)
        if move not in board.legal_moves:
            raise RuntimeError(f"illegal bestmove {result.bestmove} for {fen}")
        if result.nodes is None:
            raise RuntimeError("bestmove arrived without any parseable search info/nodes")
        return result
    finally:
        engine.close()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("engine")
    ap.add_argument("--net", required=True)
    ap.add_argument("--fen", action="append", required=True)
    ap.add_argument("--nodes", type=int, default=30000)
    ap.add_argument("--hash-mb", type=int, default=16)
    ap.add_argument("--option", action="append", default=[])
    ap.add_argument("--timeout", type=float, default=120.0)
    args = ap.parse_args()
    if args.nodes <= 0 or args.timeout <= 0:
        ap.error("--nodes and --timeout must be positive")
    for fen in args.fen:
        result = probe(args.engine, args.net, fen, args.nodes, args.hash_mb, args.option, args.timeout)
        print(json.dumps({"fen": fen, **asdict(result)}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
