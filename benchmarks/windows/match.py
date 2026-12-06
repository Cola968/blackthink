import argparse
from collections import defaultdict
import datetime
import hashlib
import json
import math
import os
from pathlib import Path
import random
import re
import subprocess

import chess
import chess.engine
import chess.pgn


PROFILES = {
    "sf19-1320": {"UCI_LimitStrength": True, "UCI_Elo": 1320},
    "sf19-1800": {"UCI_LimitStrength": True, "UCI_Elo": 1800},
    "sf19-2400": {"UCI_LimitStrength": True, "UCI_Elo": 2400},
    "sf19-full": {},
}


def describe(path):
    with path.open("rb") as binary:
        return {"path": str(path), "sha256": hashlib.file_digest(binary, "sha256").hexdigest()}


def engine_args(path, profile, name):
    with chess.engine.SimpleEngine.popen_uci(str(path), cwd=path.parent, timeout=10) as engine:
        board = chess.Board()
        options = {key: value for key, value in {"Threads": 1, "Hash": 16}.items()
                   if key in engine.options}
        if profile:
            if engine.id.get("name") != "Stockfish 19":
                raise ValueError(f"{profile} requires Stockfish 19: {engine.id}")
            options.update({"Move Overhead": 10, **PROFILES[profile]})
        engine.configure(options)
        engine.ping()
        result = engine.play(board, chess.engine.Limit(time=0.1))
        if result.move not in board.legal_moves:
            raise ValueError(f"{name} returned an illegal move: {result.move}")
        details = {**describe(path), "uci": engine.id, "options": options, "profile": profile}
    arguments = [f"name={name}", f"cmd={path}", f"dir={path.parent}", "restart=on"]
    for key, value in options.items():
        value = str(value).lower() if isinstance(value, bool) else str(value)
        arguments.append(f"option.{key}={value}")
    return arguments, details


def book(path, pairs, sample_seed):
    if pairs < 1:
        raise ValueError("At least one color pair is required")
    lines = path.read_text(encoding="utf-8").splitlines()
    if sample_seed is not None:
        random.Random(sample_seed).shuffle(lines)
    positions = {}
    for line in lines:
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        board = chess.Board()
        if path.suffix.lower() == ".epd":
            fields = line.split()
            if len(fields) == 6 and all(field.isdecimal() for field in fields[4:]):
                board.set_fen(line)
            else:
                board.set_epd(line)
        else:
            for san in line.split():
                board.push_san(san)
        if not board.is_valid() or board.is_game_over():
            raise ValueError(f"Invalid or terminal opening: {line}")
        positions[board.epd()] = None
        if len(positions) == pairs:
            return list(positions)
    raise ValueError(f"Book has only {len(positions)} unique openings")


def elo(score):
    if score == 0:
        return "-inf"
    if score == 1:
        return "+inf"
    return round(400 * math.log10(score / (1 - score)), 2)


def summarize(path, openings, tc):
    games = defaultdict(dict)
    wins = draws = losses = 0
    time_forfeits = {"Candidate": 0, "Reference": 0}
    with path.open(encoding="utf-8-sig") as pgn:
        while (game := chess.pgn.read_game(pgn)) is not None:
            result = game.headers["Result"]
            termination = game.headers.get("Termination")
            if (game.errors or result not in {"1-0", "0-1", "1/2-1/2"}
                    or termination not in {"normal", "time forfeit"}
                    or game.headers.get("TimeControl") != tc):
                raise ValueError(f"Invalid or abnormal game: {game.headers}, {game.errors}")
            white = game.headers["White"]
            black = game.headers["Black"]
            if {white, black} != {"Candidate", "Reference"}:
                raise ValueError(f"Unexpected players: {game.headers}")
            opening = game.board().epd()
            candidate_white = white == "Candidate"
            if opening not in openings or candidate_white in games[opening]:
                raise ValueError(f"Unexpected opening or duplicate color: {game.headers}")
            score = 0.5 if result == "1/2-1/2" else float((result == "1-0") == candidate_white)
            if termination == "time forfeit":
                if score == 0.5:
                    raise ValueError(f"Ambiguous time forfeit: {game.headers}")
                time_forfeits["Candidate" if score == 0 else "Reference"] += 1
            games[opening][candidate_white] = score
            wins += score == 1
            draws += score == 0.5
            losses += score == 0
    if set(games) != set(openings) or any(len(pair) != 2 for pair in games.values()):
        raise ValueError("Incomplete color pairs")
    pair_scores = [sum(pair.values()) / 2 for pair in games.values()]
    score = sum(pair_scores) / len(pair_scores)
    # Treat a color pair as a bounded observation and allow dependence within it.
    radius = math.sqrt(math.log(40) / (2 * len(pair_scores)))
    lower, upper = max(0, score - radius), min(1, score + radius)
    return {"time_control": tc, "pairs": len(pair_scores), "wins": wins, "draws": draws,
            "losses": losses, "score": score, "elo_difference": elo(score),
            "time_forfeits": time_forfeits,
            "score_ci95": [lower, upper], "elo_ci95": [elo(lower), elo(upper)],
            "interval_method": "Hoeffding bound on independent color-pair mean scores"}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--fastchess", required=True, type=Path)
    parser.add_argument("--candidate", required=True, type=Path)
    parser.add_argument("--candidate-profile", choices=PROFILES)
    parser.add_argument("--candidate-commit", help="Exact source commit of the candidate")
    parser.add_argument("--reference", required=True, type=Path)
    parser.add_argument("--reference-profile", choices=PROFILES)
    parser.add_argument("--reference-commit", help="Exact source commit of the reference")
    parser.add_argument("--openings", type=Path, default=Path(__file__).with_name("openings.txt"))
    parser.add_argument("--pairs", type=int, default=16)
    parser.add_argument("--tc", default="10+0.1")
    parser.add_argument("--concurrency", type=int, default=1)
    parser.add_argument("--seed", type=int, default=20261206)
    parser.add_argument("--sample-seed", type=int, help="Draw unique openings from the supplied book")
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    if args.concurrency < 1:
        parser.error("--concurrency must be positive")
    if not re.fullmatch(r"[1-9]\d*(?:\.\d+)?\+\d+(?:\.\d+)?", args.tc):
        parser.error("--tc must use base seconds plus increment, e.g. 10+0.1")
    openings = book(args.openings, args.pairs, args.sample_seed)
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    epd, pgn = out / "openings.epd", out / "games.pgn"
    epd.write_text("\n".join(openings) + "\n", encoding="ascii")
    candidate, candidate_details = engine_args(args.candidate.resolve(), args.candidate_profile, "Candidate")
    reference, reference_details = engine_args(args.reference.resolve(), args.reference_profile, "Reference")
    fastchess = args.fastchess.resolve()
    command = [str(fastchess), "-engine", *candidate, "-engine", *reference,
               "-each", "proto=uci", f"tc={args.tc}", "-concurrency", str(args.concurrency),
               "-rounds", str(args.pairs), "-repeat", "-srand", str(args.seed),
               "-openings", f"file={epd}", "format=epd", "order=sequential",
               "-pgnout", f"file={pgn}"]
    manifest = {"candidate": {**candidate_details, "commit": args.candidate_commit},
                "reference": {**reference_details, "commit": args.reference_commit},
                "fastchess": describe(fastchess),
                "openings": describe(epd), "source_book": describe(args.openings.resolve()),
                "sample_seed": args.sample_seed, "argv": command,
                "processor": os.environ.get("PROCESSOR_IDENTIFIER"),
                "started_utc": datetime.datetime.now(datetime.UTC).isoformat()}
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    with (out / "fastchess.log").open("w", encoding="utf-8") as log:
        subprocess.run(command, cwd=out, stdout=log, stderr=subprocess.STDOUT, check=True)
    result = summarize(pgn, openings, args.tc)
    report = json.dumps(result, indent=2, allow_nan=False)
    (out / "result.json").write_text(report + "\n", encoding="utf-8")
    print(report)


if __name__ == "__main__":
    main()
