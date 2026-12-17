#!/usr/bin/env python3
"""Export Blackthink candidate moves from losses for later engine judging.

This is a read-only PGN utility: it records the pre-move FEN and actual played
move for each candidate turn in games where the candidate lost. It does not
assign a mistake label or run an engine. PGNs without clock annotations remain
explicitly marked as having no recoverable per-move clock data.
"""
from __future__ import annotations

import argparse
import csv
import glob
from pathlib import Path

import chess.pgn


FIELDS = [
    "match_file", "game_index", "round", "candidate_color", "result",
    "termination", "fullmove", "ply", "fen_before", "played_uci",
    "played_san", "clock_comment_present",
]


def rows_from_pgn(path: Path):
    with path.open("r", encoding="utf-8", errors="replace") as stream:
        game_index = 0
        while game := chess.pgn.read_game(stream):
            game_index += 1
            h = game.headers
            white, black = h.get("White"), h.get("Black")
            if {white, black} != {"candidate", "baseline"}:
                raise ValueError(f"{path.name} game {game_index}: unexpected engine tags {white!r}/{black!r}")
            cand_color = "white" if white == "candidate" else "black"
            candidate_lost = (h.get("Result") == "0-1" and cand_color == "white") or (
                h.get("Result") == "1-0" and cand_color == "black"
            )
            if not candidate_lost:
                continue
            board = game.board()
            node = game
            for ply, move in enumerate(game.mainline_moves(), start=1):
                next_node = node.variation(0)
                is_candidate_turn = (board.turn == chess.WHITE and cand_color == "white") or (
                    board.turn == chess.BLACK and cand_color == "black"
                )
                if is_candidate_turn:
                    san = board.san(move)
                    yield {
                        "match_file": path.name,
                        "game_index": game_index,
                        "round": h.get("Round", ""),
                        "candidate_color": cand_color,
                        "result": h.get("Result", ""),
                        "termination": h.get("Termination", ""),
                        "fullmove": board.fullmove_number,
                        "ply": ply,
                        "fen_before": board.fen(),
                        "played_uci": move.uci(),
                        "played_san": san,
                        "clock_comment_present": bool(next_node and "%clk" in next_node.comment),
                    }
                board.push(move)
                node = next_node


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--input-glob", required=True, help="glob of completed match PGNs")
    ap.add_argument("--output", required=True, type=Path)
    args = ap.parse_args()
    paths = sorted(Path(p) for p in glob.glob(args.input_glob))
    if not paths:
        ap.error("input glob matched no PGNs")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    count = games = 0
    with args.output.open("w", newline="", encoding="utf-8") as out:
        writer = csv.DictWriter(out, fieldnames=FIELDS)
        writer.writeheader()
        seen_games = set()
        for path in paths:
            for row in rows_from_pgn(path):
                writer.writerow(row)
                count += 1
                seen_games.add((row["match_file"], row["game_index"]))
        games = len(seen_games)
    print(f"pgn_files={len(paths)} candidate_lost_games={games} candidate_moves={count} output={args.output}")
    print("No engine judging or mistake labels were produced.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

