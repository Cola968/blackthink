#!/usr/bin/env python3
"""Plays complete games between two UCI engines and checks them with python-chess.

This is a functional test harness (protocol, legality, game termination, clock handling),
not a rating tool: the game counts are far too small for any strength conclusion.

Every move is validated by python-chess (an illegal or missing move ends the run with an
error); the harness keeps its own clocks so a time forfeit is detected and counted.

Example:
  tools/match.py --engine1 build/blackthink --engine2 /usr/games/stockfish \
      --opt2 "Skill Level=0" --games 10 --tc 10+0.1 --pgn out.pgn
"""
import argparse
import sys
import time

import chess
import chess.engine
import chess.pgn

# Short, balanced opening lines so games differ; each is played with both colours.
OPENINGS = [
    "e2e4 e7e5 g1f3 b8c6",
    "d2d4 d7d5 c2c4 e7e6",
    "e2e4 c7c5 g1f3 d7d6",
    "d2d4 g8f6 c2c4 g7g6",
    "c2c4 e7e5 b1c3 g8f6",
    "e2e4 e7e6 d2d4 d7d5",
    "g1f3 d7d5 g2g3 g8f6",
    "e2e4 c7c6 d2d4 d7d5",
]


def parse_opts(items):
    opts = {}
    for it in items or []:
        k, v = it.split("=", 1)
        if v.lower() in ("true", "false"):
            opts[k] = v.lower() == "true"
        else:
            opts[k] = int(v) if v.lstrip("-").isdigit() else v
    return opts


def play_game(e1, e2, white_is_1, opening, base, inc, ponder, max_plies):
    board = chess.Board()
    for mv in opening.split():
        board.push_uci(mv)
    engines = {chess.WHITE: e1 if white_is_1 else e2, chess.BLACK: e2 if white_is_1 else e1}
    clock = {chess.WHITE: base, chess.BLACK: base}
    result, reason = None, None
    while result is None:
        outcome = board.outcome(claim_draw=True)
        if outcome:
            result = outcome.result()
            reason = outcome.termination.name.lower()
            break
        if max_plies and board.ply() >= max_plies:
            result, reason = "1/2-1/2", "adjudicated_max_plies"
            break
        side = board.turn
        limit = chess.engine.Limit(white_clock=clock[chess.WHITE], black_clock=clock[chess.BLACK],
                                   white_inc=inc, black_inc=inc)
        t0 = time.monotonic()
        res = engines[side].play(board, limit, ponder=ponder, info=chess.engine.INFO_SCORE)
        used = time.monotonic() - t0
        clock[side] -= used
        if clock[side] < 0:
            result = "0-1" if side == chess.WHITE else "1-0"
            reason = "time_forfeit"
            break
        clock[side] += inc
        if res.move is None or res.move not in board.legal_moves:
            raise RuntimeError(f"illegal/missing move {res.move} in {board.fen()}")
        board.push(res.move)
    return board, result, reason


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--engine1", required=True)
    ap.add_argument("--engine2", required=True)
    ap.add_argument("--opt1", action="append", help="UCI option for engine1, e.g. 'Move Overhead=50'")
    ap.add_argument("--opt2", action="append")
    ap.add_argument("--games", type=int, default=8)
    ap.add_argument("--tc", default="10+0.1", help="base+inc in seconds")
    ap.add_argument("--ponder", action="store_true", help="let engines ponder on the opponent's time")
    ap.add_argument("--max-plies", type=int, default=0, help="adjudicate a draw after this many plies (0=off)")
    ap.add_argument("--pgn")
    a = ap.parse_args()

    base, inc = (float(x) for x in a.tc.split("+"))
    e1 = chess.engine.SimpleEngine.popen_uci(a.engine1)
    e2 = chess.engine.SimpleEngine.popen_uci(a.engine2)
    e1.configure(parse_opts(a.opt1))
    e2.configure(parse_opts(a.opt2))
    name1, name2 = e1.id.get("name", a.engine1), e2.id.get("name", a.engine2)
    if name1 == name2:
        name1, name2 = name1 + " (1)", name2 + " (2)"
    wdl = [0, 0, 0]  # engine1 wins, draws, losses
    reasons = {}
    pgn_out = open(a.pgn, "w") if a.pgn else None
    print(f"{name1} vs {name2}, {a.games} games, tc {a.tc}, ponder={a.ponder}")
    try:
        for g in range(a.games):
            opening = OPENINGS[(g // 2) % len(OPENINGS)]
            white_is_1 = g % 2 == 0
            for e in (e1, e2):
                e.ping()
            board, result, reason = play_game(e1, e2, white_is_1, opening, base, inc, a.ponder, a.max_plies)
            score1 = {"1-0": 1, "0-1": 0, "1/2-1/2": 0.5}[result]
            if not white_is_1:
                score1 = 1 - score1
            wdl[0 if score1 == 1 else 1 if score1 == 0.5 else 2] += 1
            reasons[reason] = reasons.get(reason, 0) + 1
            w, b = (name1, name2) if white_is_1 else (name2, name1)
            print(f"game {g + 1:3d}: {w} - {b}  {result:7s} {reason:22s} plies {board.ply()}  [{opening}]", flush=True)
            if pgn_out:
                game = chess.pgn.Game.from_board(board)
                game.headers.update({"Event": "Blackthink functional match", "Round": str(g + 1), "White": w,
                                     "Black": b, "Result": result, "Termination": reason, "TimeControl": a.tc})
                print(game, file=pgn_out, end="\n\n")
                pgn_out.flush()
    finally:
        e1.quit()
        e2.quit()
    print(f"\n{name1}: +{wdl[0]} ={wdl[1]} -{wdl[2]}  (W/D/L from engine1's view)")
    print("terminations:", ", ".join(f"{k}={v}" for k, v in sorted(reasons.items())))
    print("note: functional test only; game count too small for a strength estimate")
    return 0


if __name__ == "__main__":
    sys.exit(main())
