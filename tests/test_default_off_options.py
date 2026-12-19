#!/usr/bin/env python3
"""Synchronous default-parity and default-off UCI smoke gate.

The prior harness piped "go nodes N" and "quit" together. Because the engine
handles quit by stopping its search, that could compare partial searches rather
than the requested node budget. This harness waits for uciok, readyok, and each
bestmove before sending the next control command.

Usage: python test_default_off_options.py RC1_EXE CAND_EXE NET [nodes=30000]
Requires python-chess for legality checks.
"""
from __future__ import annotations

import queue
import re
import subprocess
import sys
import threading
import time

import chess

FENS = [
    "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1",
    "r1bq1rk1/pp2bppp/2n1pn2/2pp4/3P1B2/2PBPN2/PP1N1PPP/R2Q1RK1 w - - 0 9",
    "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1",
    "8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1",
    "4k3/8/8/8/8/8/4P3/4K3 w - - 0 1",
    "rnbqkb1r/pp1p1ppp/4pn2/2p5/2PP4/2N5/PP2PPPP/R1BQKBNR w KQkq - 0 4",
    "r2q1rk1/ppp2ppp/2n1bn2/3pp3/1b2P3/2NP1N2/PPP1BPPP/R1BQK1R1 w - - 0 8",
    "2rr3k/pp3pp1/1nnqbN1p/3pN3/2pP4/2P3Q1/PPB4P/R4RK1 w - - 0 1",
    "6k1/5ppp/8/8/8/8/5PPP/3R2K1 w - - 0 1",
    "r1bqkb1r/pppp1ppp/2n2n2/4p2Q/2B1P3/8/PPPP1PPP/RNB1K1NR w KQkq - 4 4",
]
OPTIONS = [
    "IIR=1", "TTEval=1", "TTEval=2", "ImprovingFallback=1", "RFPImp=1",
    "NMPEvalR=200", "FutLmr=1", "HistPrune=1", "LmrAdapt=1",
    "ContHist=1", "LmrHist=1", "BadCaptOrder=1", "Singular=1",
    "ProbCut=1", "LMP=1", "LmrCut=1", "Razor=1", "QDelta=1",
    "LiteLegal=1", "QStaleLazy=1",
]
TIMEOUT = 60


class UciEngine:
    def __init__(self, path: str):
        self.proc = subprocess.Popen(
            [path], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT, text=True, encoding="utf-8",
            errors="replace", bufsize=1,
        )
        self.lines: queue.Queue[str | None] = queue.Queue()
        self.reader = threading.Thread(target=self._read_output, daemon=True)
        self.reader.start()
        self.options: set[str] = set()

    def _read_output(self):
        assert self.proc.stdout is not None
        for line in self.proc.stdout:
            self.lines.put(line.rstrip("\r\n"))
        self.lines.put(None)

    def send(self, command: str):
        if self.proc.poll() is not None:
            raise RuntimeError(f"engine exited before command: {command}")
        assert self.proc.stdin is not None
        self.proc.stdin.write(command + "\n")
        self.proc.stdin.flush()

    def until(self, predicate, label: str) -> list[str]:
        deadline = time.monotonic() + TIMEOUT
        seen: list[str] = []
        while time.monotonic() < deadline:
            try:
                line = self.lines.get(timeout=min(1, max(0.01, deadline-time.monotonic())))
            except queue.Empty:
                continue
            if line is None:
                raise RuntimeError(f"engine exited before {label}; output={seen[-10:]}")
            seen.append(line)
            if predicate(line):
                return seen
        raise TimeoutError(f"timeout waiting for {label}; output={seen[-10:]}")

    def handshake(self):
        self.send("uci")
        transcript = self.until(lambda line: line == "uciok", "uciok")
        for line in transcript:
            match = re.match(r"^option name (.+?) type ", line)
            if match:
                self.options.add(match.group(1))
        self.send("isready")
        self.until(lambda line: line == "readyok", "readyok")

    def set_option(self, name: str, value: str):
        if name not in self.options:
            raise RuntimeError(f"option is not advertised by this binary: {name}")
        self.send(f"setoption name {name} value {value}")
        self.send("isready")
        self.until(lambda line: line == "readyok", "readyok after setoption")

    def search(self, fen: str, nodes: int):
        board = chess.Board(fen)
        self.send("ucinewgame")
        self.send(f"position fen {fen}")
        self.send(f"go nodes {nodes}")
        output = self.until(lambda line: line.startswith("bestmove "), "bestmove")
        best_line = next(line for line in reversed(output) if line.startswith("bestmove "))
        best = best_line.split()[1]
        move = chess.Move.from_uci(best)
        if move not in board.legal_moves:
            raise RuntimeError(f"illegal bestmove {best} for {fen}")
        infos = [line for line in output if line.startswith("info ") and " score " in line and " nodes " in line]
        if not infos:
            raise RuntimeError(f"search emitted no scored info line for {fen}")
        info = infos[-1]
        score_match = re.search(r"\bscore (cp|mate) (-?\d+)", info)
        nodes_match = re.search(r"\bnodes (\d+)", info)
        if not score_match or not nodes_match:
            raise RuntimeError(f"could not parse final score/nodes: {info}")
        return best, score_match.group(1), int(score_match.group(2)), int(nodes_match.group(1))

    def close(self):
        if self.proc.poll() is None:
            try:
                self.send("quit")
                self.proc.wait(timeout=5)
            except Exception:
                self.proc.kill()
                self.proc.wait()


def run_one(path: str, net: str, fen: str, nodes: int, option: str | None = None):
    engine = UciEngine(path)
    try:
        engine.handshake()
        engine.set_option("EvalFile", net)
        engine.set_option("Threads", "1")
        engine.set_option("Hash", "16")
        if option:
            name, value = option.split("=", 1)
            engine.set_option(name, value)
        return engine.search(fen, nodes)
    finally:
        engine.close()


def main():
    if len(sys.argv) not in (4, 5):
        raise SystemExit(__doc__)
    rc1, candidate, net = sys.argv[1:4]
    nodes = int(sys.argv[4]) if len(sys.argv) == 5 else 30000
    errors = 0

    for fen in FENS:
        try:
            expected = run_one(rc1, net, fen, nodes)
            actual = run_one(candidate, net, fen, nodes)
            if expected != actual:
                errors += 1
                print("DEFAULT MISMATCH", fen, "reference=", expected, "candidate=", actual)
        except Exception as exc:
            errors += 1
            print("DEFAULT FAIL", fen, repr(exc))
    print(f"default parity: {len(FENS)-errors}/{len(FENS)}")

    option_failures = 0
    for option in OPTIONS:
        for fen in FENS:
            try:
                run_one(candidate, net, fen, min(nodes, 10000), option)
            except Exception as exc:
                option_failures += 1
                print("OPTION FAIL", option, fen, repr(exc))
    print(f"advertised-option legal-search smoke: {len(OPTIONS)*len(FENS)-option_failures}/{len(OPTIONS)*len(FENS)}")
    if errors or option_failures:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
