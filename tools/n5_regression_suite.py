"""N5 acceptance: two mandatory Lichess positions plus the shared blunder database."""
from pathlib import Path
import subprocess
import sys
import chess
import chess.engine

CASES = [
    ("TroutBot", "r3k2r/2qbnpb1/3p2pp/1p2p3/1p1PP3/1B2BN1P/2P2PP1/1R1Q1RK1 b kq - 0 1", "f7f5"),
    ("Ray-bot n6dYQXEp", "4k2r/rb1n1p2/pq2p3/Ppb1P1pp/2pN2n1/2N3B1/BPP2PPP/R2QR1K1 b k - 0 1", "b6a5"),
]


def main(exe, net, shared):
    failed = False
    with chess.engine.SimpleEngine.popen_uci(exe) as engine:
        engine.configure({"EvalFile": net, "Threads": 1, "Hash": 128, "OwnBook": False})
        for name, fen, avoid in CASES:
            board = chess.Board(fen)
            if not board.is_valid() or chess.Move.from_uci(avoid) not in board.legal_moves:
                raise ValueError(fen)
            for nodes in (1_500_000, 5_000_000):
                result = engine.play(board, chess.engine.Limit(nodes=nodes), game=object(),
                                     info=chess.engine.INFO_ALL)
                pv = result.info.get("pv", [])
                ok = (result.move in board.legal_moves and result.move.uci() != avoid
                      and pv[:1] == [result.move])
                print("PASS" if ok else "FAIL", name, nodes, "avoid", avoid, "chosen",
                      result.move, result.info.get("depth"), result.info.get("score"), flush=True)
                failed |= not ok
    rc = subprocess.call([sys.executable, str(Path(shared) / "n5_blunder_regress.py"),
                          exe, net, "--tier", "quick"])
    return int(failed or rc != 0)


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
