"""Independent root Syzygy regression gate (verification only, not training).

Default: KQvK WDL/DTZ, both colours, mate at clocks 0/98/99.
--extended additionally requires KPvK, KRvK, KQvK and KQvKN plus their
capture dependencies. Missing tables are failures, never silent skips.
"""
import argparse
from pathlib import Path
import chess
import chess.engine
import chess.syzygy


def require(condition, detail):
    if not condition:
        raise AssertionError(detail)


def move_value(tb, board, move):
    """WDL from mover's perspective; DTZ magnitude before next zeroing."""
    zeroing = board.is_zeroing(move)
    child = board.copy(stack=False)
    child.push(move)
    if child.is_checkmate():
        return 2, 1
    if child.is_insufficient_material() or child.is_stalemate():
        return 0, 0
    wdl = -tb.probe_wdl(child)
    if not wdl:
        return 0, 0
    if zeroing:
        return wdl, 101 if abs(wdl) == 1 else 1
    return wdl, abs(tb.probe_dtz(child)) + 1


def play_result(engine, board):
    result = engine.play(board, chess.engine.Limit(depth=5),
                         game=object(), info=chess.engine.INFO_ALL)
    require(result.move in board.legal_moves, (board.fen(), result))
    require(result.info.get("string") == "Syzygy root hit",
            (board.fen(), result))
    return result


def play(engine, board):
    return play_result(engine, board).move


def check_zero_clock(tb, engine, board):
    require(board.is_valid() and not board.is_game_over(), board.fen())
    require(board.halfmove_clock == 0, board.fen())
    values = {m: move_value(tb, board, m) for m in board.legal_moves}
    expected = tb.probe_wdl(board)
    require(max(w for w, _ in values.values()) == expected,
            ("oracle consistency", board.fen(), values))
    move = play(engine, board)
    wdl, dtz = values[move]
    require(wdl == expected, ("WDL", board.fen(), move.uci(), expected, wdl))
    peers = [d for w, d in values.values() if w == expected]
    # Syzygy DTZ can be off by a ply; allow two plies when comparing
    # independently rounded values. Draws have no DTZ preference.
    if expected > 0:
        require(dtz <= min(peers) + 2,
                ("DTZ win", board.fen(), move.uci(), dtz, min(peers)))
    elif expected < 0:
        require(dtz >= max(peers) - 2,
                ("DTZ loss", board.fen(), move.uci(), dtz, max(peers)))


def check_mate_at_clock(engine):
    seed = chess.Board("k7/8/1QK5/8/8/8/8/8 w - - 0 1")
    count = 0
    for original in (seed, seed.mirror()):
        for clock in (0, 98, 99):
            board = original.copy(stack=False)
            board.halfmove_clock = clock
            require(board.is_valid(), board.fen())
            mates = []
            for move in board.legal_moves:
                child = board.copy(stack=False)
                child.push(move)
                if child.is_checkmate():
                    mates.append(move)
            require(bool(mates), ("fixture must have mate in one", board.fen()))
            chosen = play(engine, board)
            require(chosen in mates, ("mate/50-move precedence", board.fen(), chosen))
            count += 1
    return count


def check_promotion_at_clock(tb, engine):
    seed = chess.Board("8/P7/2K5/8/8/8/8/7k w - - 0 1")
    count = 0
    for original in (seed, seed.mirror()):
        for clock in (98, 99):
            board = original.copy(stack=False)
            board.halfmove_clock = clock
            require(board.is_valid(), board.fen())
            promotions = {m for m in board.legal_moves
                          if m.promotion and move_value(tb, board, m)[0] == 2}
            require(bool(promotions), ("fixture needs winning promotion", board.fen()))
            move = play(engine, board)
            require(move in promotions,
                    ("50-move winning reset", board.fen(), move.uci()))
            count += 1
    return count


def check_rule50_score(engine):
    """Same winning material, different clock/rule: UCI must expose the result."""
    seed = chess.Board("7K/5Q2/8/8/8/8/8/k7 w - - 0 1")
    count = 0
    try:
        for original in (seed, seed.mirror()):
            board = original.copy(stack=False)
            board.halfmove_clock = 99
            for move in board.legal_moves:
                child = board.copy(stack=False)
                child.push(move)
                require(not child.is_checkmate() and child.halfmove_clock == 100,
                        ("fixture must have no immediate win/reset", board.fen(), move))
            for enabled in (True, False):
                engine.configure({"Syzygy50MoveRule": enabled})
                result = play_result(engine, board)
                require("score" in result.info and result.info.get("tbhits", 0) >= 1,
                        ("missing UCI score/tbhits", board.fen(), result))
                score = result.info["score"].pov(board.turn).score()
                require(score is not None and (score == 0 if enabled else score > 0),
                        ("rule50 score", board.fen(), enabled, score))
                count += 1
    finally:
        engine.configure({"Syzygy50MoveRule": True})
    return count


def check_repetition(tb, engine):
    board = chess.Board("6K1/5Q2/8/8/8/8/8/k7 b - - 0 1")
    for uci in ("a1b1", "g8h8", "b1a1", "h8g8", "a1b1", "g8h8", "b1a1"):
        move = chess.Move.from_uci(uci)
        require(move in board.legal_moves, ("fixture history", board.fen(), uci))
        board.push(move)
    repeating = chess.Move.from_uci("h8g8")
    child = board.copy()
    child.push(repeating)
    require(child.is_repetition(3) and not board.is_repetition(3),
            ("fixture repetition", board.fen()))
    require(tb.probe_wdl(board) == 2, ("fixture must be winning", board.fen()))
    chosen = play(engine, board)
    child = board.copy()
    child.push(chosen)
    require(not child.is_repetition(3) and -tb.probe_wdl(child) == 2,
            ("winning side chose repetition/lost win", board.fen(), chosen))
    return 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("engine", "net", "tables"):
        parser.add_argument("--" + name, required=True)
    parser.add_argument("--extended", action="store_true")
    args = parser.parse_args()
    seeds = [chess.Board("8/8/8/8/8/2K5/2Q5/k7 w - - 0 1")]
    if args.extended:
        seeds.extend(map(chess.Board, (
            "8/P7/2K5/8/8/8/8/7k w - - 0 1",
            "8/8/8/8/8/2K5/2R5/k7 w - - 0 1",
            "8/8/8/8/8/2K5/2Q5/kn6 w - - 0 1",
        )))
    cases = {}
    for seed in seeds:
        for board in (seed, seed.mirror()):
            cases[board.fen()] = board
            for move in sorted(board.legal_moves, key=lambda m: m.uci()):
                child = board.copy(stack=False)
                child.push(move)
                if not child.is_game_over():
                    child.halfmove_clock = 0
                    cases[child.fen()] = child
    with chess.syzygy.open_tablebase(str(Path(args.tables).resolve())) as tb:
        with chess.engine.SimpleEngine.popen_uci(args.engine) as engine:
            engine.configure({"EvalFile": str(Path(args.net).resolve()),
                              "SyzygyPath": str(Path(args.tables).resolve()),
                              "Syzygy50MoveRule": True})
            if "Threads" in engine.options:
                engine.configure({"Threads": 1})
            for board in cases.values():
                check_zero_clock(tb, engine, board)
            count = len(cases) + check_mate_at_clock(engine) + check_rule50_score(engine) + check_repetition(tb, engine)
            if args.extended:
                count += check_promotion_at_clock(tb, engine)
    print(f"Independent WDL/DTZ/50-move gate passed: {count} positions")


if __name__ == "__main__":
    main()
