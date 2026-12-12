"""N5 acceptance: two mandatory Lichess positions plus the shared blunder database."""
from pathlib import Path
import logging
import re
import json
import sys
import chess
import chess.engine

CASES = [
    ("TroutBot", "r3k2r/2qbnpb1/3p2pp/1p2p3/1p1PP3/1B2BN1P/2P2PP1/1R1Q1RK1 b kq - 0 1", "f7f5"),
    ("Ray-bot n6dYQXEp", "4k2r/rb1n1p2/pq2p3/Ppb1P1pp/2pN2n1/2N3B1/BPP2PPP/R2QR1K1 b k - 0 1", "b6a5"),
]

_VALID_EVALFILE_INFO_WARNING = re.compile(
    r"Unexpected engine output: 'info string EvalFile loaded: hidden \d+'"
)


class _EvalFileStartupInfoFilter(logging.Filter):
    """Python-chess warns on a valid UCI info string emitted during setup."""
    def filter(self, record):
        return not (record.name == "chess.engine" and _VALID_EVALFILE_INFO_WARNING.search(record.getMessage()))


def main(exe, net, shared):
    chess.engine.LOGGER.addFilter(_EvalFileStartupInfoFilter())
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
                score = result.info.get("score")
                score_cp = score.pov(board.turn).score(mate_score=100000) if score else None
                print("PASS" if ok else "FAIL", name, nodes, "avoid", avoid,
                      "bestmove", result.move.uci(), "score cp", score_cp,
                      "depth", result.info.get("depth"),
                      "pv", " ".join(m.uci() for m in pv), flush=True)
                failed |= not ok
    # Keep the shared database and its actual avoid-move criterion. Use the same
    # managed engine lifetime as above. The external runner can hang after quit.
    db = Path(shared).parent / "tests/data/n5_blunder_db.json"
    counts = {"dev": [0, 0], "holdout": [0, 0]}
    limit = chess.engine.Limit(nodes=1_500_000)
    with chess.engine.SimpleEngine.popen_uci(exe) as engine:
        engine.configure({"EvalFile": net, "Threads": 1, "Hash": 128, "OwnBook": False})
        for case in json.loads(db.read_text(encoding="utf8"))["entries"]:
            if case["type"] != "avoid_move":
                continue
            board = chess.Board(case["fen"])
            played = board.parse_uci(case["played"])
            game = object()
            best = engine.analyse(board, limit, game=game)
            alt = engine.analyse(board, limit, game=game, root_moves=[played])
            move = best["pv"][0]
            if move not in board.legal_moves or alt["pv"][0] != played:
                raise ValueError(case["id"])
            ok = move != played
            group = counts[case["split"]]
            group[0] += int(ok)
            group[1] += 1
            print("PASS" if ok else "FAIL", case["split"], case["id"], "historical", played,
                  "now", move, "score", best["score"].relative.score(mate_score=30000),
                  "historical-move score", alt["score"].relative.score(mate_score=30000), flush=True)
            failed |= not ok
    if any(total == 0 for good, total in counts.values()):
        raise ValueError("incomplete quick database")
    print("regression quick", *(f"{k} {a}/{b}" for k, (a, b) in counts.items()), flush=True)
    return int(failed)


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
