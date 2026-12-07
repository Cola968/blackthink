#!/usr/bin/env python3
"""Deterministic legal-move/perft divide comparison against python-chess.

Run with the path to one or more Blackthink perft binaries. A DLL directory may
be supplied for locally built Windows binaries (for example llvm-mingw's bin).
"""
import argparse
import os
import random
import subprocess
import sys

import chess


def make_positions(seed: int, count: int) -> list[str]:
    rng = random.Random(seed)
    positions = []
    for _ in range(count):
        board = chess.Board()
        for _ in range(rng.randint(10, 110)):
            moves = list(board.legal_moves)
            if not moves:
                break
            captures = [move for move in moves if board.is_capture(move)]
            move = rng.choice(captures) if captures and rng.random() < 0.30 else rng.choice(moves)
            board.push(move)
            if board.is_game_over():
                break
        if not board.is_game_over():
            positions.append(board.fen())
    # Explicitly retain castling, pinned en-passant, promotion, and edge-rank cases.
    positions.extend([
        "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1",
        "8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1",
        "4k3/8/8/3pP3/8/8/8/4K3 w - d6 0 1",
        "4k3/P7/8/8/8/8/8/4K3 w - - 0 1",
        "4k3/8/8/8/8/8/7p/4K3 b - - 0 1",
    ])
    return positions


def expected_divide(fen: str) -> dict[str, int]:
    board = chess.Board(fen)
    if not board.is_valid():
        raise ValueError(f"Reference generated invalid FEN: {fen}")
    result = {}
    for move in board.legal_moves:
        board.push(move)
        result[move.uci()] = board.legal_moves.count()
        board.pop()
    return result


def actual_divide(engine: str, fen: str, env: dict[str, str]) -> dict[str, int]:
    proc = subprocess.run([engine, "2", *fen.split()], capture_output=True,
                          text=True, timeout=30, env=env)
    if proc.returncode:
        raise RuntimeError(f"{engine} exited {proc.returncode}: {proc.stderr.strip()}\n{fen}")
    result = {}
    for line in proc.stdout.splitlines():
        if ": " not in line:
            continue
        move, nodes = line.split(": ", 1)
        if move != "Nodes":
            result[move] = int(nodes)
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--engine", action="append", required=True, help="perft binary; repeatable")
    parser.add_argument("--dll-dir", help="prepend this directory to PATH for Windows runtime DLLs")
    parser.add_argument("--positions", type=int, default=32)
    parser.add_argument("--seed", type=int, default=20261207)
    args = parser.parse_args()
    env = os.environ.copy()
    if args.dll_dir:
        env["PATH"] = args.dll_dir + os.pathsep + env.get("PATH", "")
    positions = make_positions(args.seed, args.positions)
    for engine in args.engine:
        for number, fen in enumerate(positions, 1):
            expected = expected_divide(fen)
            actual = actual_divide(engine, fen, env)
            if actual != expected:
                missing, extra = set(expected) - set(actual), set(actual) - set(expected)
                wrong = {m: (expected[m], actual[m]) for m in expected.keys() & actual.keys()
                         if expected[m] != actual[m]}
                print(f"FAIL {engine} position {number}: missing={missing}, extra={extra}, wrong={wrong}")
                print(fen)
                return 1
        print(f"PASS {engine}: {len(positions)} positions, exact legal moves and depth-2 divide")
    return 0


if __name__ == "__main__":
    sys.exit(main())
