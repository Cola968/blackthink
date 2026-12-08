#!/usr/bin/env python3
"""Reproducible CPU self-play and an audited, sharded NNUE research dataset.
Uses only the selected Blackthink executable, not external teacher labels.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import random
import platform
import re
import tempfile
import sqlite3
from contextlib import ExitStack

import chess
import chess.engine


SCHEMA = 1


def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True) + "\n"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def file_digest(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def atomic_text(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".tmp-")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(text.encode("utf-8"))
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def position_id(board):
    # Include halfmove clock (50-move rule); ignore irrelevant fullmove number.
    return digest(" ".join(board.fen().split()[:5]).encode())


def leakage_id(board):
    # Deduplicate the same chess position even with a different move counter.
    return digest(" ".join(board.fen().split()[:4]).encode())


def opening_positions(path):
    """Return every canonical position traversed by a UCI opening suite."""
    path = Path(path)
    raw = path.read_bytes()
    positions = set()
    for line_no, line in enumerate(raw.decode("utf-8").splitlines(), 1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        board = chess.Board()
        positions.add(leakage_id(board))
        try:
            for token in line.split():
                board.push(board.parse_uci(token))
                positions.add(leakage_id(board))
        except (ValueError, chess.IllegalMoveError, chess.InvalidMoveError) as exc:
            raise ValueError(f"invalid UCI opening at {path}:{line_no}: {exc}") from exc
    if not positions:
        raise ValueError(f"opening suite is empty: {path}")
    return raw, positions


def game_seed(seed, index):
    return int(digest(f"{seed}:game:{index}".encode())[:16], 16)


def result_stm(result, turn):
    if result == "*":
        return None
    white = {"1-0": 1.0, "0-1": 0.0, "1/2-1/2": 0.5}[result]
    return white if turn == chess.WHITE else 1.0 - white


def phase(board):
    count = len(board.piece_map())
    return "endgame" if count <= 12 else "middlegame" if count <= 24 else "opening"


def make_config(args):
    if args.source_commit and not re.fullmatch(r"[0-9a-f]{40}", args.source_commit):
        raise ValueError("source commit must be an exact 40-character Git SHA when supplied")
    if not (args.nodes > 0 and args.hash_mb > 0 and args.max_plies > args.random_plies >= 0
            and args.sample_every > 0 and args.games > 0):
        raise ValueError("invalid generation limits")
    if not args.eval_file.is_file():
        raise ValueError("an existing EvalFile network is required for N3 self-play")
    return {"schema": SCHEMA, "engine_sha256": file_digest(args.engine),
            "engine_source_commit": args.source_commit or None,
            "eval_file_path": str(args.eval_file.resolve()), "eval_file_sha256": file_digest(args.eval_file),
            "generator_sha256": file_digest(__file__),
            "python_chess": chess.__version__, "python": platform.python_version(), "seed": args.seed, "nodes": args.nodes,
            "hash_mb": args.hash_mb, "random_plies": args.random_plies,
            "max_plies": args.max_plies, "sample_every": args.sample_every}


def simulate(engine_path, config, index):
    rng = random.Random(game_seed(config["seed"], index))
    board, moves, samples = chess.Board(), [], []
    # A fresh process per game prevents hash/history leakage across games or resumes.
    with chess.engine.SimpleEngine.popen_uci(str(Path(engine_path).resolve()), timeout=30) as engine:
        if not engine.id.get("name", "").lower().startswith("blackthink"):
            raise ValueError("generator accepts a Blackthink UCI executable only")
        options = {"Hash": config["hash_mb"]}
        if "EvalFile" not in engine.options:
            raise ValueError("N3 generation engine must expose the EvalFile UCI option")
        options["EvalFile"] = config["eval_file_path"]
        if "Threads" in engine.options:
            options["Threads"] = 1
        engine.configure(options)
        identity = engine.id.get("name", "")
        game = object()
        while len(moves) < config["max_plies"] and not board.is_game_over(claim_draw=True):
            ply = len(moves)
            if ply < config["random_plies"]:
                move = rng.choice(sorted(board.legal_moves, key=lambda m: m.uci()))
            else:
                reply = engine.play(board, chess.engine.Limit(nodes=config["nodes"]),
                                    game=game, info=chess.engine.INFO_SCORE)
                move = reply.move
                if move is None or not board.is_legal(move):
                    raise ValueError(f"game {index}, ply {ply}: engine returned illegal move")
                if (ply - config["random_plies"]) % config["sample_every"] == 0:
                    score = reply.info.get("score")
                    pov = score.pov(board.turn) if score is not None else None
                    samples.append({"ply": ply, "fen": board.fen(), "position_id": position_id(board),
                                    "score_cp": pov.score() if pov is not None else None,
                                    "mate": pov.mate() if pov is not None else None, "bestmove": move.uci()})
            moves.append(move.uci())
            board.push(move)
    outcome = board.outcome(claim_draw=True)
    return {"schema": SCHEMA, "index": index, "engine_name": identity,
            "config_sha256": digest(canonical(config).encode()), "moves": moves, "samples": samples,
            "result": outcome.result() if outcome else "*",
            "termination": outcome.termination.name if outcome else "PLY_LIMIT"}


def validate_game(record, config):
    if record.get("schema") != SCHEMA or record.get("config_sha256") != digest(canonical(config).encode()):
        raise ValueError("game config/schema mismatch")
    index = record["index"]
    if not isinstance(index, int) or index < 0:
        raise ValueError("invalid game index")
    if not record.get("engine_name", "").lower().startswith("blackthink"):
        raise ValueError("unexpected engine identity")
    moves, samples = record["moves"], record["samples"]
    if len(moves) > config["max_plies"]:
        raise ValueError("game exceeds ply limit")
    expected = list(range(config["random_plies"], len(moves), config["sample_every"]))
    if [s["ply"] for s in samples] != expected:
        raise ValueError("missing, duplicate or unexpected sampled plies")
    by_ply = {s["ply"]: s for s in samples}
    board = chess.Board()
    rng = random.Random(game_seed(config["seed"], index))
    for ply, uci in enumerate(moves):
        if board.is_game_over(claim_draw=True):
            raise ValueError("moves after terminal position")
        move = board.parse_uci(uci)
        if ply < config["random_plies"]:
            if move != rng.choice(sorted(board.legal_moves, key=lambda m: m.uci())):
                raise ValueError("random opening/seed mismatch")
        if ply in by_ply:
            s = by_ply[ply]
            if (s["fen"], s["position_id"], s["bestmove"]) != (board.fen(), position_id(board), uci):
                raise ValueError("sample does not match game replay")
            cp, mate = s["score_cp"], s["mate"]
            if not ((cp is None and mate is None) or
                    ((cp is None) != (mate is None) and isinstance(cp if cp is not None else mate, int))):
                raise ValueError("expected no score or exactly one integer cp/mate score")
        board.push(move)
    outcome = board.outcome(claim_draw=True)
    if not outcome and len(moves) != config["max_plies"]:
        raise ValueError("unfinished game before ply limit")
    if record["result"] != (outcome.result() if outcome else "*"):
        raise ValueError("result does not match game replay")
    if record["termination"] != (outcome.termination.name if outcome else "PLY_LIMIT"):
        raise ValueError("termination does not match game replay")
    return record


def game_path(out, index):
    return Path(out) / "games" / f"{index:09d}.json"


def generate(args):
    config = make_config(args)
    out = Path(args.out)
    manifest = out / "config.json"
    if manifest.exists():
        if read_json(manifest) != config:
            raise ValueError("resume rejected: configuration or binary/generator hash differs")
    else:
        if out.exists() and any(out.iterdir()):
            raise ValueError("new run requires empty output directory")
        atomic_text(manifest, canonical(config))
    for index in range(args.games):
        path = game_path(out, index)
        if path.exists():
            record = validate_game(read_json(path), config)
            if record["index"] != index:
                raise ValueError("record index differs from filename")
            continue
        record = validate_game(simulate(args.engine, config, index), config)
        atomic_text(path, canonical(record))
        print(f"game {index}: {record['result']} ({len(record['moves'])} plies, {len(record['samples'])} samples)", flush=True)


def export_dataset(source, out, *, seed=0, validation_percent=10, shards=8, max_cp=1000,
                   include_unfinished=False, exclude_openings=None, exclude_datasets=None):
    source, out = Path(source), Path(out)
    if out.exists():
        raise ValueError("export directory must not exist; never overwrite a dataset")
    if not 0 < validation_percent < 100 or not 1 <= shards <= 256 or max_cp <= 0:
        raise ValueError("invalid export settings")
    config = read_json(source / "config.json")
    opening_raw, excluded_ids = opening_positions(exclude_openings) if exclude_openings else (b"", set())
    prior_exclusions = []
    for prior in exclude_datasets or []:
        prior = Path(prior)
        prior_manifest = read_json(prior / "manifest.json")
        if prior_manifest.get("schema") != SCHEMA:
            raise ValueError(f"unsupported prior dataset schema: {prior}")
        prior_exclusions.append({"manifest_sha256": file_digest(prior / "manifest.json"),
                                 "positions": sum(int(x["rows"]) for x in prior_manifest["files"])})
    paths = sorted((source / "games").glob("*.json"))
    if not paths:
        raise ValueError("no games in source")
    out.parent.mkdir(parents=True, exist_ok=True)
    # Stream records and rows; disk-backed deduplication avoids keeping millions of positions in RAM.
    # A single writer owns each output directory.
    with tempfile.TemporaryDirectory(dir=out.parent, prefix=".dataset-") as tmp:
        temp = Path(tmp) / "data"
        temp.mkdir()
        filters, phases, games = {}, {}, []
        counts = {(split, j): 0 for split in ("train", "validation") for j in range(shards)}
        def drop(reason):
            filters[reason] = filters.get(reason, 0) + 1
        with ExitStack() as stack:
            db = sqlite3.connect(Path(tmp) / "seen.sqlite")
            stack.callback(db.close)
            db.execute("CREATE TABLE seen (key TEXT PRIMARY KEY) WITHOUT ROWID")
            for prior in exclude_datasets or []:
                for shard in sorted(Path(prior).glob("*.jsonl")):
                    with shard.open(encoding="utf-8") as stream:
                        for line in stream:
                            row = json.loads(line)
                            key = digest(" ".join(row["fen"].split()[:4]).encode())
                            db.execute("INSERT OR IGNORE INTO seen VALUES (?)", (key,))
                    db.commit()
            streams = {k: stack.enter_context(open(temp / f"{k[0]}-{k[1]:03d}.jsonl", "wb")) for k in counts}
            for expected_index, path in enumerate(paths):
                r = validate_game(read_json(path), config)
                if r["index"] != expected_index or path != game_path(source, r["index"]):
                    raise ValueError("missing, duplicate or misnamed game index")
                games.append({"index": r["index"], "sha256": file_digest(path)})
                split = "validation" if int(digest(f"{seed}:split:{r['index']}".encode())[:16], 16) % 100 < validation_percent else "train"
                for s in r["samples"]:
                    board = chess.Board(s["fen"])
                    move = board.parse_uci(s["bestmove"])
                    if r["result"] == "*" and not include_unfinished:
                        drop("unfinished"); continue
                    if board.is_check():
                        drop("check"); continue
                    if board.is_capture(move) or move.promotion:
                        drop("tactical_bestmove"); continue
                    if s["mate"] is not None:
                        drop("mate"); continue
                    if s["score_cp"] is None:
                        drop("missing_score"); continue
                    if abs(s["score_cp"]) > max_cp:
                        drop("large_score"); continue
                    if leakage_id(board) in excluded_ids:
                        drop("opening_overlap"); continue
                    key = s["position_id"]
                    if db.execute("INSERT OR IGNORE INTO seen VALUES (?)", (leakage_id(board),)).rowcount == 0:
                        drop("duplicate"); continue
                    ph = phase(board)
                    phases[f"{split}:{ph}"] = phases.get(f"{split}:{ph}", 0) + 1
                    row = {**s, "game_index": r["index"], "result_stm": result_stm(r["result"], board.turn), "phase": ph}
                    bucket = (split, int(key[:16], 16) % shards)
                    streams[bucket].write(canonical(row).encode())
                    counts[bucket] += 1
                db.commit()
            for stream in streams.values():
                stream.flush()
                os.fsync(stream.fileno())
        files = []
        for (split, j), count in counts.items():
            name = f"{split}-{j:03d}.jsonl"
            files.append({"file": name, "rows": count, "sha256": file_digest(temp / name)})
        manifest = {"schema": SCHEMA, "source_config": config, "source_config_sha256": digest(canonical(config).encode()),
                    "games": games,
                    "export": {"seed": seed, "validation_percent": validation_percent, "shards": shards,
                               "max_cp": max_cp, "include_unfinished": include_unfinished,
                               "opening_exclusion_sha256": digest(opening_raw) if exclude_openings else None,
                               "opening_exclusion_positions": sorted(excluded_ids),
                               "prior_dataset_exclusions": prior_exclusions,
                               "exporter_sha256": file_digest(__file__)},
                    "filters": filters, "phase_counts": phases, "files": files}
        atomic_text(temp / "manifest.json", canonical(manifest))
        os.rename(temp, out)
    return manifest


def verify_dataset(out):
    out = Path(out)
    m = read_json(out / "manifest.json")
    if m["schema"] != SCHEMA or m["source_config_sha256"] != digest(canonical(m["source_config"]).encode()):
        raise ValueError("manifest schema/config hash mismatch")
    opts = m["export"]
    shards = opts["shards"]
    if not 1 <= shards <= 256 or not 0 < opts["validation_percent"] < 100 or opts["max_cp"] <= 0:
        raise ValueError("invalid manifest settings")
    excluded_ids = opts.get("opening_exclusion_positions", [])
    if excluded_ids != sorted(set(excluded_ids)) or any(not re.fullmatch(r"[0-9a-f]{64}", x) for x in excluded_ids):
        raise ValueError("invalid opening exclusion manifest")
    prior_exclusions = opts.get("prior_dataset_exclusions", [])
    if any(not re.fullmatch(r"[0-9a-f]{64}", x.get("manifest_sha256", ""))
           or not isinstance(x.get("positions"), int) or x["positions"] < 0 for x in prior_exclusions):
        raise ValueError("invalid prior dataset exclusion manifest")
    expected_names = {f"{split}-{j:03d}.jsonl" for split in ("train", "validation") for j in range(shards)}
    if set(f["file"] for f in m["files"]) != expected_names or len(m["files"]) != len(expected_names):
        raise ValueError("missing/duplicate shard manifest entries")
    if {f.name for f in out.glob("*.jsonl")} != expected_names:
        raise ValueError("missing/extra shards on disk")
    indices = [g["index"] for g in m["games"]]
    if indices != list(range(len(indices))):
        raise ValueError("invalid source game index sequence")
    phases = {}
    total = 0
    with tempfile.TemporaryDirectory() as tmp:
        with ExitStack() as stack:
            db = sqlite3.connect(Path(tmp) / "audit.sqlite")
            stack.callback(db.close)
            db.execute("CREATE TABLE seen (key TEXT PRIMARY KEY) WITHOUT ROWID")
            for f in m["files"]:
                path = out / f["file"]
                if file_digest(path) != f["sha256"]:
                    raise ValueError(f"shard checksum mismatch: {path.name}")
                split, number = path.stem.split("-")
                count = 0
                with path.open(encoding="utf-8") as stream:
                    for line in stream:
                        row = json.loads(line)
                        board = chess.Board(row["fen"])
                        move = board.parse_uci(row["bestmove"])
                        game_index = row["game_index"]
                        wanted = "validation" if int(digest(f"{opts['seed']}:split:{game_index}".encode())[:16], 16) % 100 < opts["validation_percent"] else "train"
                        if not isinstance(game_index, int) or not 0 <= game_index < len(indices) or split != wanted:
                            raise ValueError("wrong game split/index")
                        if (position_id(board) != row["position_id"] or phase(board) != row["phase"]
                                or int(row["position_id"][:16], 16) % shards != int(number)):
                            raise ValueError("position identity/phase/shard mismatch")
                        if leakage_id(board) in excluded_ids:
                            raise ValueError("evaluation opening leakage")
                        if (not board.is_valid() or board.is_check() or board.is_capture(move) or move.promotion
                                or row["mate"] is not None or not isinstance(row["score_cp"], int)
                                or abs(row["score_cp"]) > opts["max_cp"]):
                            raise ValueError("filtered position present")
                        result = row["result_stm"]
                        if result not in (0.0, 0.5, 1.0) and not (result is None and opts["include_unfinished"]):
                            raise ValueError("invalid WDL label")
                        if db.execute("INSERT OR IGNORE INTO seen VALUES (?)", (leakage_id(board),)).rowcount == 0:
                            raise ValueError("duplicate position / possible train-validation leakage")
                        ph = f"{split}:{row['phase']}"
                        phases[ph] = phases.get(ph, 0) + 1
                        count += 1
                if count != f["rows"]:
                    raise ValueError("shard row count mismatch")
                total += count
                db.commit()
    if phases != m["phase_counts"]:
        raise ValueError("phase count mismatch")
    return {"games": len(indices), "positions": total, "phase_counts": phases}



def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("generate")
    g.add_argument("--engine", required=True, type=Path)
    g.add_argument("--eval-file", required=True, type=Path)
    g.add_argument("--source-commit", default="", help="40-character engine source commit, if available")
    g.add_argument("--out", required=True, type=Path)
    g.add_argument("--games", required=True, type=int)
    g.add_argument("--seed", type=int, default=20261207)
    g.add_argument("--nodes", type=int, default=2000)
    g.add_argument("--hash-mb", type=int, default=16)
    g.add_argument("--random-plies", type=int, default=8)
    g.add_argument("--max-plies", type=int, default=300)
    g.add_argument("--sample-every", type=int, default=4)
    e = sub.add_parser("export")
    e.add_argument("--source", required=True, type=Path)
    e.add_argument("--out", required=True, type=Path)
    e.add_argument("--seed", type=int, default=0)
    e.add_argument("--validation-percent", type=int, default=10)
    e.add_argument("--shards", type=int, default=8)
    e.add_argument("--max-cp", type=int, default=1000)
    e.add_argument("--exclude-openings", type=Path, help="exclude every position in these UCI opening lines")
    e.add_argument("--exclude-dataset", action="append", type=Path, default=[],
                   help="exclude every position in a verified prior dataset; repeat for multiple datasets")
    e.add_argument("--include-unfinished", action="store_true", help="export eval-only samples with null result_stm")
    v = sub.add_parser("verify")
    v.add_argument("--dataset", required=True, type=Path)
    a = p.parse_args()
    if a.cmd == "generate":
        generate(a)
    elif a.cmd == "verify":
        print(canonical(verify_dataset(a.dataset)), end="")
    else:
        m = export_dataset(a.source, a.out, seed=a.seed, validation_percent=a.validation_percent,
                           shards=a.shards, max_cp=a.max_cp, include_unfinished=a.include_unfinished,
                           exclude_openings=a.exclude_openings, exclude_datasets=a.exclude_dataset)
        print(canonical({"games": len(m["games"]), "positions": sum(f["rows"] for f in m["files"]),
                         "filters": m["filters"], "phase_counts": m["phase_counts"]}), end="")


if __name__ == "__main__":
    main()
