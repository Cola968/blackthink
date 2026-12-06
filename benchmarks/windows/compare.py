import argparse
from collections import Counter
import random
import subprocess

import chess


CASES = {
    "castles": "r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1",
    "castle through check": "r3k2r/8/8/8/8/8/5r2/R3K2R w KQkq - 0 1",
    "en passant": "4k3/8/8/3pP3/8/8/8/4K3 w - d6 0 2",
    "pinned en passant": "k3r3/8/8/3pP3/8/8/8/4K3 w - d6 0 2",
    "horizontal en passant pin": "k7/8/8/r4pPK/8/8/8/8 w - f6 0 2",
    "promotion": "1r2k3/P7/8/8/8/8/7p/4K3 w - - 0 1",
    "double check": "4k3/8/8/8/1b6/8/4r3/4K3 w - - 0 1",
    "mate": "7k/6Q1/6K1/8/8/8/8/8 b - - 0 1",
    "stalemate": "7k/5Q2/6K1/8/8/8/8/8 b - - 0 1",
}


def positions(seed, games, plies):
    seen = {}
    for name, fen in CASES.items():
        board = chess.Board(fen)
        seen[board.fen(en_passant="fen")] = name
        seen[board.mirror().fen(en_passant="fen")] = f"{name}, mirrored"
    rng = random.Random(seed)
    for game in range(games):
        board = chess.Board()
        for ply in range(plies + 1):
            seen.setdefault(board.fen(en_passant="fen"), f"game {game}, ply {ply}")
            legal = sorted(board.legal_moves, key=chess.Move.uci)
            if not legal or board.is_game_over():
                break
            board.push(rng.choice(legal))
    return seen


def compare(probe, seen):
    completed = subprocess.run([probe], input="\n".join(seen) + "\n",
                               capture_output=True, text=True, timeout=300)
    if completed.returncode:
        raise SystemExit(completed.stderr or f"Probe exited with {completed.returncode}")
    output = iter(completed.stdout.splitlines())
    counts = Counter()
    for fen, context in seen.items():
        header = next(output, None)
        if header != f"FEN\t{fen}":
            raise SystemExit(f"{context}: {fen}\nUnexpected probe header: {header}")
        actual = {}
        for line in output:
            if line == "END":
                break
            uci, child = line.split("\t")
            if uci in actual:
                raise SystemExit(f"{context}: {fen}\nDuplicate {uci}")
            actual[uci] = child
        else:
            raise SystemExit(f"{context}: {fen}\nMissing END")
        board = chess.Board(fen)
        if not board.is_valid():
            raise SystemExit(f"Invalid reference fixture: {context}: {fen}")
        expected = {}
        for move in list(board.legal_moves):
            counts["castles"] += board.is_castling(move)
            counts["en passant"] += board.is_en_passant(move)
            counts["promotions"] += bool(move.promotion)
            board.push(move)
            expected[move.uci()] = board.fen(en_passant="fen")
            board.pop()
        if actual != expected:
            missing = expected.keys() - actual.keys()
            extra = actual.keys() - expected.keys()
            changed = [m for m in actual.keys() & expected.keys() if actual[m] != expected[m]]
            raise SystemExit(f"{context}: {fen}\nMissing: {missing}, extra: {extra}, changed: {changed}")
        counts["child positions"] += len(actual)
    if next(output, None) is not None:
        raise SystemExit("Unexpected trailing output")
    return counts


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("probe")
    parser.add_argument("--seed", type=int, default=20261206)
    parser.add_argument("--games", type=int, default=128)
    parser.add_argument("--plies", type=int, default=160)
    args = parser.parse_args()
    seen = positions(args.seed, args.games, args.plies)
    counts = compare(args.probe, seen)
    print(f"PASS: {len(seen)} positions, seed {args.seed}, {args.games} games, {args.plies} plies")
    print(", ".join(f"{name}={value}" for name, value in counts.items()))
