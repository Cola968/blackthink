#!/usr/bin/env python3
"""Aggregate-only, read-only diagnostics for the private Mirror AVG3 holdout ZIP.

The tool verifies the archive and each PGN against MANIFEST.json, then emits only
grouped statistics. It never writes PGNs, FENs, moves, opening IDs, or per-game
rows. Its move-event counters are descriptive proxies, not engine-quality or
causal labels; use a separate, newly authorized analysis for evaluation losses.
Requires python-chess from the project's pinned analysis environment.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import re
import statistics
import sys
import zipfile
from collections import Counter, defaultdict
from pathlib import Path

try:
    import chess
    import chess.pgn
except ImportError as exc:
    raise SystemExit("python-chess is required; use the existing pinned project environment") from exc

MATERIAL = {chess.KNIGHT: 3, chess.BISHOP: 3, chess.ROOK: 5, chess.QUEEN: 9}


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def npm(board: chess.Board) -> int:
    return sum(value * len(board.pieces(kind, color))
               for kind, value in MATERIAL.items() for color in (chess.WHITE, chess.BLACK))


def game_stage(board: chess.Board) -> str:
    if npm(board) <= 13:
        return "endgame_npm_le_13"
    if board.fullmove_number <= 10:
        return "opening_moves_1_10"
    if board.fullmove_number <= 25:
        return "early_middlegame_moves_11_25"
    if board.fullmove_number <= 40:
        return "late_middlegame_moves_26_40"
    return "long_middlegame_after_move_40"


def result_for_candidate(result: str, candidate_white: bool) -> str:
    if result == "1/2-1/2":
        return "D"
    if result == "1-0":
        return "W" if candidate_white else "L"
    if result == "0-1":
        return "L" if candidate_white else "W"
    return "unknown"


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--archive", required=True, type=Path)
    p.add_argument("--manifest", required=True, type=Path)
    p.add_argument("--expected-archive-sha256", required=True)
    p.add_argument("--candidate-pattern", required=True,
                   help="case-insensitive regex matching exactly one PGN player header")
    p.add_argument("--output", required=True, type=Path, help="aggregate JSON output path")
    return p.parse_args()


def main() -> int:
    args = parse_args()
    archive_bytes = args.archive.read_bytes()
    archive_hash = sha256(archive_bytes)
    if archive_hash.lower() != args.expected_archive_sha256.lower():
        raise SystemExit(f"archive SHA-256 mismatch: got {archive_hash}")
    manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
    if manifest.get("holdout") is not True:
        raise SystemExit("refusing: manifest does not declare this archive as holdout")
    files = manifest.get("files")
    if not isinstance(files, list):
        raise SystemExit("manifest has no files list")
    manifest_by_name = {item["file"]: item for item in files if isinstance(item, dict) and "file" in item}

    all_results = Counter()
    by_opponent: dict[str, Counter] = defaultdict(Counter)
    by_color: dict[str, Counter] = defaultdict(Counter)
    by_length: dict[str, Counter] = defaultdict(Counter)
    by_termination: dict[str, Counter] = defaultdict(Counter)
    candidate_events = Counter()
    stage_events: dict[str, Counter] = defaultdict(Counter)
    pgn_count = 0
    parse_errors = 0
    all_pgn_hashes = set()

    with zipfile.ZipFile(io.BytesIO(archive_bytes)) as zf:
        names = set(zf.namelist())
        pgn_names = sorted(name for name in names if name.lower().endswith(".pgn"))
        if not pgn_names:
            raise SystemExit("archive contains no PGNs")
        for name in pgn_names:
            entry = manifest_by_name.get(name)
            if entry is None:
                raise SystemExit(f"PGN missing from manifest: {name}")
            raw = zf.read(name)
            if len(raw) != int(entry["bytes"]) or sha256(raw) != entry["sha256"]:
                raise SystemExit(f"PGN manifest mismatch: {name}")
            all_pgn_hashes.add(sha256(raw))
            text = raw.decode("utf-8-sig")
            stream = io.StringIO(text)
            while True:
                game = chess.pgn.read_game(stream)
                if game is None:
                    break
                pgn_count += 1
                if game.errors:
                    parse_errors += 1
                    continue
                headers = game.headers
                players = [headers.get("White", ""), headers.get("Black", "")]
                rx = re.compile(args.candidate_pattern, re.IGNORECASE)
                matches = [i for i, player in enumerate(players) if rx.search(player)]
                if len(matches) != 1:
                    raise SystemExit("candidate pattern must match exactly one player in every PGN")
                candidate_white = matches[0] == 0
                opponent = players[1 if candidate_white else 0] or "unknown"
                event = result_for_candidate(headers.get("Result", "*"), candidate_white)
                all_results[event] += 1
                by_opponent[opponent][event] += 1
                by_color["white" if candidate_white else "black"][event] += 1
                termination = headers.get("Termination", "unspecified").split(":", 1)[0].strip().lower()
                by_termination[termination or "unspecified"][event] += 1

                board = game.board()
                plies = 0
                final_stage = "unknown"
                for move in game.mainline_moves():
                    if board.turn == candidate_white:
                        stage = game_stage(board)
                        legal = list(board.legal_moves)
                        before_check = board.is_check()
                        capture = board.is_capture(move)
                        quiet_available = any(not board.is_capture(m) for m in legal)
                        candidate_events["decisions"] += 1
                        candidate_events["in_check_moves"] += int(before_check)
                        candidate_events["captures"] += int(capture)
                        candidate_events["voluntary_capture_opportunities"] += int(capture and quiet_available)
                        candidate_events["pawn_moves"] += int(board.piece_type_at(move.from_square) == chess.PAWN)
                        candidate_events["promotions"] += int(move.promotion is not None)
                        board.push(move)
                        gives_check = board.is_check()
                        candidate_events["checking_moves"] += int(gives_check)
                        stage_events[stage]["decisions"] += 1
                        stage_events[stage]["captures"] += int(capture)
                        stage_events[stage]["checking_moves"] += int(gives_check)
                        stage_events[stage]["in_check_moves"] += int(before_check)
                    else:
                        board.push(move)
                    plies += 1
                    final_stage = game_stage(board)
                bucket = ("0_60_plies" if plies <= 60 else "61_100_plies" if plies <= 100
                          else "101_140_plies" if plies <= 140 else "141_200_plies" if plies <= 200
                          else "over_200_plies")
                by_length[bucket][event] += 1
                by_termination.setdefault("final_material_stage:" + final_stage, Counter())[event] += 1

    if parse_errors:
        raise SystemExit(f"refusing aggregate: {parse_errors} PGNs contained parse errors")
    if sum(all_results.values()) != pgn_count:
        raise SystemExit("unclassified PGN result detected")
    def pack(counter: Counter) -> dict[str, int]:
        return {key: int(counter.get(key, 0)) for key in ("W", "D", "L", "unknown")}
    total = sum(all_results.values())
    output = {
        "scope": "aggregate holdout diagnostics only; no positions or per-game records",
        "archive_sha256": archive_hash,
        "manifest_holdout": True,
        "pgn_files": len(pgn_names),
        "games": pgn_count,
        "distinct_pgn_hashes": len(all_pgn_hashes),
        "results": pack(all_results),
        "by_opponent": {key: pack(value) for key, value in sorted(by_opponent.items())},
        "by_candidate_color": {key: pack(value) for key, value in sorted(by_color.items())},
        "by_game_length_plies": {key: pack(value) for key, value in sorted(by_length.items())},
        "terminations_and_final_material_stage": {
            key: pack(value) for key, value in sorted(by_termination.items())
        },
        "candidate_move_event_counts": dict(sorted(candidate_events.items())),
        "candidate_move_events_by_coarse_stage": {
            key: dict(sorted(value.items())) for key, value in sorted(stage_events.items())
        },
        "interpretation_limit": (
            "Move-event rates cannot establish aggressiveness, sacrifice quality, blunders, "
            "evaluation error, or search causality. They require independent evaluation and "
            "matched-position analysis; do not use this holdout for tuning or training."
        ),
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(output, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"verified {pgn_count} PGNs; wrote aggregate-only report to {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
