import argparse
from pathlib import Path

import chess
import chess.engine

from compare import CASES


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("engine", type=Path)
    args = parser.parse_args()
    path = args.engine.resolve()
    with chess.engine.SimpleEngine.popen_uci(str(path), cwd=path.parent, timeout=10) as engine:
        engine.ping()
        limit = chess.engine.Limit(depth=3)
        for name, fen in CASES.items():
            board = chess.Board(fen)
            played = engine.play(board, limit).move
            if board.is_game_over():
                if played is not None:
                    raise SystemExit(f"{name}: expected no move, got {played}")
            elif played not in board.legal_moves:
                raise SystemExit(f"{name}: illegal move {played}")
            print(f"{name}: {played}")
        board = chess.Board("7k/8/5KQ1/8/8/8/8/8 w - - 0 1")
        board.push(engine.play(board, limit).move)
        if not board.is_checkmate():
            raise SystemExit("Engine missed mate in one")
        board = chess.Board()
        for uci in ("e2e4", "e7e5", "g1f3", "b8c6"):
            board.push_uci(uci)
        clock = chess.engine.Limit(white_clock=2, black_clock=2,
                                   white_inc=0.02, black_inc=0.02)
        if engine.play(board, clock).move not in board.legal_moves:
            raise SystemExit("Illegal move after UCI position startpos moves")
    print("PASS: UCI handshake, legal moves, terminal positions, mate in one and clocks")


if __name__ == "__main__":
    main()
