"""Independent WDL regression gate for the optional root Syzygy adapter.

Run with the same --engine, --net and --tables arguments as test_n4_syzygy.py.
Uses tablebases for verification only, never training.
"""
import argparse
from pathlib import Path
import chess
import chess.engine
import chess.syzygy

def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("engine", "net", "tables"):
        p.add_argument("--" + name, required=True)
    a = p.parse_args()
    seed = chess.Board("8/8/8/8/8/2K5/2Q5/k7 w - - 0 1")
    cases = [seed, seed.mirror()]
    # Include legal successor positions, including the defending side.
    for board in tuple(cases):
        for move in sorted(board.legal_moves, key=lambda m: m.uci()):
            child = board.copy()
            child.push(move)
            if not child.is_game_over():
                cases.append(child)
    with chess.syzygy.open_tablebase(str(Path(a.tables).resolve())) as tb:
        with chess.engine.SimpleEngine.popen_uci(a.engine) as engine:
            engine.configure({"EvalFile": str(Path(a.net).resolve()),
                              "SyzygyPath": str(Path(a.tables).resolve())})
            if "Threads" in engine.options:
                engine.configure({"Threads": 1})
            for board in cases:
                expected = tb.probe_wdl(board)
                result = engine.play(board, chess.engine.Limit(depth=5),
                                     game=object(), info=chess.engine.INFO_ALL)
                assert result.move in board.legal_moves, board.fen()
                assert result.info.get("string") == "Syzygy root hit", (board.fen(), result)
                child = board.copy()
                child.push(result.move)
                actual = -tb.probe_wdl(child)
                assert actual == expected, (board.fen(), result.move.uci(), expected, actual)
    print(f"Independent WDL gate passed: {len(cases)} positions")

if __name__ == "__main__":
    main()
