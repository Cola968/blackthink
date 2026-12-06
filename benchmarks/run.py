#!/usr/bin/env python3
"""Play two sequential, colour-paired UCI matches and retain raw telemetry."""

import argparse
from contextlib import contextmanager, ExitStack
import csv
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import re
import statistics
import sys
import time

import chess
import chess.engine
import chess.pgn


ROOT = Path(__file__).resolve().parent
FIELDS = ("phase", "game", "opponent", "opening", "ply", "side", "engine",
          "move", "depth", "nodes", "nps", "uci_ms", "wall_ms")
PHASES = [("Pilot", range(0, 5)), ("Hauptlauf", range(5, 30))]


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def opening_positions(path):
    positions = []
    seen = set()
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        board = chess.Board()
        for move in line.split():
            board.push_uci(move)
        key = " ".join(board.fen().split()[:4])
        if board.ply() != 4 or board.outcome(claim_draw=True) or key in seen:
            raise ValueError(f"Ungültige oder doppelte Eröffnung: {line}")
        seen.add(key)
        positions.append(board)
    if len(positions) != 30:
        raise ValueError("Die Eröffnungsdatei muss genau 30 Positionen enthalten.")
    return positions


@contextmanager
def engine(path, settings, timeout, move_overhead_ms=None):
    process = chess.engine.SimpleEngine.popen_uci(
        str(path), cwd=str(path.parent), timeout=timeout)
    try:
        options = {name: value for name, value in {"Threads": 1, "Hash": 16}.items()
                   if name in process.options}
        if move_overhead_ms is not None and "Move Overhead" in process.options:
            options["Move Overhead"] = move_overhead_ms
        options.update(settings)
        process.configure(options)
        process.ping()
        yield process, {
            "id": process.id,
            "options": options,
            "advertised_defaults": {name: option.default
                                    for name, option in process.options.items()},
        }
    finally:
        try:
            process.quit()
        except (TimeoutError, chess.engine.EngineError):
            pass
        finally:
            process.close()


def search(process, board, limit, game):
    started = time.perf_counter()
    result = process.play(board, limit, game=game, info=chess.engine.INFO_ALL)
    elapsed_ms = (time.perf_counter() - started) * 1000
    legal = result.move in board.legal_moves if result.move else not any(board.legal_moves)
    if not legal:
        raise ValueError(f"Ungültiges bestmove {result.move} für {board.fen()}")
    return result, elapsed_ms


def smoke(process, move_ms):
    start = chess.Board()
    played = start.copy()
    for move in ("e2e4", "e7e5", "g1f3"):
        played.push_uci(move)
    tests = [
        ("startpos / go depth 1", start, chess.engine.Limit(depth=1)),
        ("startpos moves / go movetime", played, chess.engine.Limit(time=move_ms / 1000)),
        ("FEN / Matt", chess.Board("7k/6Q1/6K1/8/8/8/8/8 b - - 0 1"),
         chess.engine.Limit(depth=1)),
        ("FEN / Patt", chess.Board("7k/5Q2/6K1/8/8/8/8/8 b - - 0 1"),
         chess.engine.Limit(depth=1)),
    ]
    results = [{"case": "uci / isready", "status": "ok"}]
    for name, board, limit in tests:
        result, wall_ms = search(process, board, limit, object())
        results.append({"case": name, "bestmove": result.move.uci() if result.move else None,
                        "wall_ms": round(wall_ms, 3)})
    return results


def play_game(args, board, candidate, reference, opponent, phase, opening, candidate_color,
              number, pgn, moves):
    names = {candidate_color: args.candidate_name, not candidate_color: opponent}
    processes = {candidate_color: candidate, not candidate_color: reference}
    game = chess.pgn.Game(headers={
        "Event": f"{phase} - {opponent}",
        "Site": "local",
        "Date": datetime.now(timezone.utc).strftime("%Y.%m.%d"),
        "Round": str(number), "White": names[chess.WHITE], "Black": names[chess.BLACK],
        "OpeningID": str(opening), "MoveTimeMs": str(args.move_ms),
    })
    node = game
    for move in board.move_stack:
        node = node.add_variation(move)
    limit = chess.engine.Limit(time=args.move_ms / 1000)
    rows = []
    outcome = board.outcome(claim_draw=True)
    while outcome is None:
        side = board.turn
        identity = f"Partie {number}, {names[side]}, Halbzug {board.ply() + 1}"
        if len(rows) >= args.max_plies:
            raise ValueError(f"{identity}: Halbzuggrenze ohne reguläres Ergebnis erreicht")
        try:
            result, wall_ms = search(processes[side], board, limit, game)
        except (TimeoutError, chess.engine.EngineError, ValueError) as error:
            raise ValueError(f"{identity}: {type(error).__name__} {error}") from error
        if wall_ms > args.move_ms + args.grace_ms:
            raise ValueError(f"{identity}: Zeitüberschreitung ({wall_ms:.1f} ms)")
        info = result.info
        rows.append({
            "phase": phase, "game": number, "opponent": opponent, "opening": opening,
            "ply": board.ply() + 1, "side": chess.COLOR_NAMES[side], "engine": names[side],
            "move": result.move.uci(), "depth": info.get("depth"), "nodes": info.get("nodes"),
            "nps": info.get("nps"),
            "uci_ms": round(info["time"] * 1000) if "time" in info else None,
            "wall_ms": round(wall_ms, 3),
        })
        node = node.add_variation(result.move)
        board.push(result.move)
        outcome = board.outcome(claim_draw=True)
    game.headers["Result"] = outcome.result()
    game.headers["Termination"] = outcome.termination.name
    print(game, file=pgn, end="\n\n", flush=True)
    moves.writerows(rows)
    score = 0.5 if outcome.winner is None else float(outcome.winner == candidate_color)
    return {"phase": phase, "game": number, "opponent": opponent, "opening": opening,
            "candidate_color": chess.COLOR_NAMES[candidate_color], "score": score,
            "termination": outcome.termination.name, "moves": len(rows)}


def elo(score):
    return 400 * math.log10(score / (1 - score)) if 0 < score < 1 else None


def score_line(games):
    scores = [game["score"] for game in games]
    mean = statistics.mean(scores)
    # Each opening is one bounded observation, with two correlated games.
    pairs = len({game["opening"] for game in games})
    margin = math.sqrt(math.log(40) / (2 * pairs))
    low, high = max(0, mean - margin), min(1, mean + margin)
    estimate = elo(mean)
    lower_elo, upper_elo = elo(low), elo(high)
    return (len(scores), scores.count(1), scores.count(0.5), scores.count(0),
            f"{mean:.1%}", f"{estimate:+.0f}" if estimate is not None else "Randwert",
            f"{lower_elo:+.0f}" if lower_elo is not None else "−∞",
            f"{upper_elo:+.0f}" if upper_elo is not None else "+∞")


def write_report(output, meta, games, completed_phases):
    path = output / "report.md"
    with path.open("w", encoding="utf-8") as report:
        title = "Blackthink-Benchmark" if not meta["validation"] else "Turnier-Probelauf mit Referenzengines"
        print(f"# {title}\n", file=report)
        print(f"**Status** {meta['status']} · **Partien** {len(games)} · "
              f"**Zeitbudget** {meta['move_ms']} ms/Zug\n", file=report)
        if meta["validation"]:
            print("Der Kandidatenplatz ist mit einer Referenzengine besetzt. "
                  "Die Wertung misst ausschließlich die Teilnehmer des Probelaufs.\n", file=report)
        if "error" in meta:
            print(f"**Abbruchgrund** {meta['error']}\n", file=report)
        print("| Phase | Gegner | Partien | S | R | N | Score | Δ Elo | 95-%-Intervall* |", file=report)
        print("|---|---|---:|---:|---:|---:|---:|---:|---|", file=report)
        groups = [(phase, [g for g in games if g["phase"] == phase]) for phase in completed_phases]
        if len(completed_phases) == len(PHASES):
            groups.append(("Gesamt", games))
        for phase, group in groups:
            for opponent in dict.fromkeys(game["opponent"] for game in group):
                values = score_line([game for game in group if game["opponent"] == opponent])
                cells = [phase, opponent, *map(str, values[:6]), f"[{values[6]}, {values[7]}]"]
                print("| " + " | ".join(cells) + " |", file=report)
        print("\n*Konservatives Hoeffding-Intervall auf Farbpaarebene unter der Annahme "
              "unabhängiger Eröffnungspaare. Der Elo-Punktschätzer ist bei 0 % und 100 % unbeschränkt. "
              "Die Ergebnisse gelten für dieses Setup und diesen Eröffnungssatz.\n", file=report)
        print("| Phase | Gegner | Engine | Züge | Ø Tiefe | Ø NPS | Ø UCI ms | Ø real ms |", file=report)
        print("|---|---|---|---:|---:|---:|---:|---:|", file=report)
        buckets = {}
        with (output / "moves.csv").open(newline="", encoding="utf-8") as stream:
            for row in csv.DictReader(stream):
                key = (row["phase"], row["opponent"], row["engine"])
                buckets.setdefault(key, []).append(row)
        for key, rows in buckets.items():
            metrics = []
            for field in ("depth", "nps", "uci_ms", "wall_ms"):
                samples = [float(row[field]) for row in rows if row[field] != ""]
                metrics.append(f"{statistics.mean(samples):.2f} ({len(samples)})" if samples else "–")
            print("| " + " | ".join([*key, str(len(rows)), *metrics]) + " |", file=report)
        print("\nZahlen in Klammern geben den Stichprobenumfang je Metrik an. "
              "Die reale Zugzeit enthält Protokoll- und Planungsaufwand. "
              "Details stehen in `run.json`, Einzelzüge in `moves.csv`, Partien in `games.pgn`. ",
              file=report)


def run(args):
    openings = opening_positions(ROOT / "openings.txt")
    stockfish_label = f"Stockfish 17.1 (UCI Elo {args.stockfish_elo})"
    specs = {
        args.candidate_name: (args.candidate, {}),
        "Devi 1.1": (args.devi, {}),
        stockfish_label: (args.stockfish, {"UCI_LimitStrength": True, "UCI_Elo": args.stockfish_elo}),
    }
    meta = {
        "status": "läuft", "started_utc": datetime.now(timezone.utc).isoformat(),
        "validation": args.validation, "candidate": args.candidate_name, "commit": args.commit,
        "build": args.build_info.read_text(encoding="utf-8-sig") if args.build_info else None,
        "platform": platform.platform(), "cpu": args.cpu or platform.processor(),
        "logical_cpus": os.cpu_count(), "gpu": "CPU-only profile", "python": platform.python_version(),
        "chess": chess.__version__, "opening_sha256": digest(ROOT / "openings.txt"),
        "runner_sha256": digest(Path(__file__)), "move_ms": args.move_ms, "grace_ms": args.grace_ms,
        "max_plies": args.max_plies, "parallel_games": 1,
        "move_overhead_ms": args.move_overhead_ms, "stop_on_sweep": args.stop_on_sweep,
        "engines": {name: {"binary": path.name, "sha256": digest(path)}
                    for name, (path, _) in specs.items()},
    }
    args.out.mkdir(parents=True, exist_ok=False)
    games, completed_phases = [], []

    def save():
        (args.out / "run.json").write_text(json.dumps({
            **meta, "completed_phases": completed_phases, "games": games,
        }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        write_report(args.out, meta, games, completed_phases)

    with ((args.out / "games.pgn").open("w", encoding="utf-8") as pgn,
          (args.out / "moves.csv").open("w", encoding="utf-8", newline="") as stream):
        moves = csv.DictWriter(stream, fieldnames=FIELDS)
        moves.writeheader()
        stream.flush()
        try:
            with ExitStack() as stack:
                processes = {}
                for name, (path, options) in specs.items():
                    try:
                        process, description = stack.enter_context(
                            engine(path, options, 3, args.move_overhead_ms))
                        processes[name] = process
                        meta["engines"][name].update(description)
                        meta["engines"][name]["uci"] = smoke(process, args.move_ms)
                    except (TimeoutError, chess.engine.EngineError, OSError, ValueError) as error:
                        raise ValueError(f"UCI-Prüfung {name}: {type(error).__name__} {error}") from error
                    print(f"UCI OK: {name}", flush=True)
                save()
                for phase, indices in PHASES:
                    for index in indices:
                        for opponent in list(specs)[1:]:
                            for color in (chess.WHITE, chess.BLACK):
                                game = play_game(
                                    args, openings[index].copy(), processes[args.candidate_name],
                                    processes[opponent], opponent, phase, index + 1, color,
                                    len(games) + 1, pgn, moves)
                                games.append(game)
                                stream.flush()
                                print(f"{phase} {game['game']}/120 {opponent}: "
                                      f"{game['score']} · {game['termination']}", flush=True)
                    completed_phases.append(phase)
                    if phase == "Pilot" and args.stop_on_sweep and all(
                            game["score"] == games[0]["score"] for game in games
                    ) and games[0]["score"] in (0, 1):
                        meta["status"] = "Kalibrierung erforderlich"
                        direction = "alle gewonnen" if games[0]["score"] else "alle verloren"
                        meta["error"] = f"Pilotpartien {direction}. Gegnerstärke anpassen."
                        break
                    save()
            if meta["status"] == "läuft":
                meta["status"] = "abgeschlossen"
        except (TimeoutError, chess.engine.EngineError, OSError, ValueError, KeyboardInterrupt) as error:
            meta["status"] = "abgebrochen"
            meta["error"] = f"{type(error).__name__} {error}"
            print(meta["error"], file=sys.stderr)
        finally:
            meta["finished_utc"] = datetime.now(timezone.utc).isoformat()
            save()
    return {"abgeschlossen": 0, "Kalibrierung erforderlich": 3}.get(meta["status"], 1)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("candidate", "devi", "stockfish"):
        parser.add_argument(f"--{key}", type=lambda value: Path(value).resolve(strict=True),
                            required=True)
    parser.add_argument("--out", type=Path, required=True, help="Neues Ausgabeverzeichnis")
    parser.add_argument("--commit", help="Vollständiger Commit des Release-Builds")
    parser.add_argument("--build-info", type=Path, help="Textdatei mit Compiler und Release-Flags")
    parser.add_argument("--cpu", help="CPU-Modell für den Bericht")
    parser.add_argument("--validation", action="store_true", help="Referenzengine als Kandidat")
    parser.add_argument("--move-ms", type=int, default=50)
    parser.add_argument("--move-overhead-ms", type=int, help="UCI Move Overhead, wenn angeboten")
    parser.add_argument("--stockfish-elo", type=int, default=1320, help="Stockfish-UCI-Zielwert")
    parser.add_argument("--stop-on-sweep", action="store_true",
                        help="Hauptlauf bei 20 Siegen oder Niederlagen im Pilotlauf aussetzen")
    parser.add_argument("--grace-ms", type=int, default=250)
    parser.add_argument("--max-plies", type=int, default=600)
    args = parser.parse_args()
    if not args.validation and (not re.fullmatch(r"[a-fA-F0-9]{40}", args.commit or "")
                                or not args.build_info):
        parser.error("Ein Blackthink-Lauf benötigt --commit und --build-info.")
    if min(args.move_ms, args.grace_ms, args.max_plies) <= 0 or args.grace_ms > 3000:
        parser.error("Zeit- und Halbzuggrenzen müssen positiv sein, Kulanz höchstens 3000 ms.")
    if args.move_overhead_ms is not None and args.move_overhead_ms < 0:
        parser.error("--move-overhead-ms muss mindestens 0 sein.")
    args.candidate_name = "Referenzkandidat" if args.validation else "Blackthink"
    try:
        return run(args)
    except (OSError, ValueError) as error:
        print(error, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
