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
import time
import sqlite3
import subprocess
from concurrent.futures import ProcessPoolExecutor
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


def random_opening_move(board,rng,config):
    moves=sorted(board.legal_moves,key=lambda m:m.uci())
    if not config.get("diverse_openings"):
        return rng.choice(moves)
    # Own simple material/central-development heuristic, no external labels.
    values={chess.PAWN:1,chess.KNIGHT:3,chess.BISHOP:3,chess.ROOK:5,chess.QUEEN:9,chess.KING:0}
    candidates=[];weights=[]
    for move in moves:
        piece=board.piece_type_at(move.from_square)
        capture=board.is_capture(move)
        board.push(move)
        material=sum(v*(len(board.pieces(t,chess.WHITE))-len(board.pieces(t,chess.BLACK))) for t,v in values.items())
        terminal=board.is_game_over(claim_draw=False)
        board.pop()
        if abs(material)>1 or terminal:continue
        central=chess.square_file(move.to_square) in (2,3,4,5) and chess.square_rank(move.to_square) in (2,3,4,5)
        weight=2+2*int(central)+2*int(piece in (chess.KNIGHT,chess.BISHOP))+int(piece==chess.PAWN)
        if capture:weight=max(1,weight//2)
        candidates.append(move);weights.append(weight)
    # Deterministic fallback preserves legal replay if all choices fail heuristic.
    return rng.choices(candidates,weights=weights,k=1)[0] if candidates else rng.choice(moves)

def make_config(args):
    if not re.fullmatch(r"[0-9a-f]{40}", args.source_commit):
        raise ValueError("source commit must be an exact 40-character Git SHA")
    if not (args.nodes > 0 and args.hash_mb > 0 and args.max_plies > args.random_plies >= 0
            and args.sample_every > 0 and args.games > 0):
        raise ValueError("invalid generation limits")
    fast = getattr(args, "fast_nodes", None)
    if fast is not None and not 0 < fast < args.nodes:
        raise ValueError("fast_nodes must be positive and smaller than nodes")
    config = {"schema": SCHEMA, "engine_sha256": file_digest(args.engine),
              "source_commit": args.source_commit, "generator_sha256": file_digest(__file__),
              "python_chess": chess.__version__, "python": platform.python_version(), "seed": args.seed, "nodes": args.nodes,
              "hash_mb": args.hash_mb, "random_plies": args.random_plies,
              "max_plies": args.max_plies, "sample_every": args.sample_every}
    if fast is not None:  # playout-cap randomisation (docs/V0.5/PCR-PLAN.md); absent key = every ply searched with `nodes`
        config["fast_nodes"] = fast
    if getattr(args,"diverse_openings",False):
        if not 8<=args.random_plies<=10:raise ValueError("diverse openings require 8–10 random plies")
        config["diverse_openings"]=True
    eval_file = getattr(args, "eval_file", None)
    if eval_file is not None:
        config["eval_file_sha256"] = file_digest(eval_file)
    return config


def verify_teacher_file(config, eval_file):
    expected = config.get("eval_file_sha256")
    if (expected is None) != (eval_file is None):
        raise ValueError("teacher file/config mismatch")
    if expected is not None and file_digest(eval_file) != expected:
        raise ValueError("teacher network hash mismatch")


def preflight_teacher(engine_path, config, eval_file):
    verify_teacher_file(config, eval_file)
    if eval_file is None:
        return
    path = str(Path(eval_file).resolve())
    if "\n" in path or "\r" in path:
        raise ValueError("teacher path contains newline")
    proc = subprocess.run([str(Path(engine_path).resolve())], input=
                          f"uci\nsetoption name EvalFile value {path}\nisready\nquit\n",
                          capture_output=True, text=True, timeout=30)
    lines = proc.stdout.splitlines()
    if proc.returncode or "readyok" not in lines or not any(
            line.startswith("info string EvalFile loaded: hidden ") for line in lines):
        raise ValueError("UCI teacher network failed to load (no classical fallback allowed)")


def simulate(engine_path, config, index, stats=None, eval_file=None):
    # `stats` (optional dict) receives measured cost: real search nodes and wall time of sampled / fast plies (docs/V0.5/STRENGTH-PLAN.md).
    # It is a side channel; the returned record (and therefore every hash and validator) is unchanged.
    preflight_teacher(engine_path, config, eval_file)
    rng = random.Random(game_seed(config["seed"], index))
    board, moves, samples = chess.Board(), [], []
    # A fresh process per game prevents hash/history leakage across games or resumes.
    with chess.engine.SimpleEngine.popen_uci(str(Path(engine_path).resolve()), timeout=30) as engine:
        if not engine.id.get("name", "").lower().startswith("blackthink"):
            raise ValueError("generator accepts a Blackthink UCI executable only")
        options = {"Hash": config["hash_mb"]}
        if "Threads" in engine.options:
            options["Threads"] = 1
        if eval_file is not None:
            options["EvalFile"] = str(Path(eval_file).resolve())
        engine.configure(options)
        identity = engine.id.get("name", "")
        game = object()
        while len(moves) < config["max_plies"] and not board.is_game_over(claim_draw=True):
            ply = len(moves)
            if ply < config["random_plies"]:
                move = random_opening_move(board,rng,config)
            else:
                sampled = (ply - config["random_plies"]) % config["sample_every"] == 0
                cap = config["nodes"] if sampled or "fast_nodes" not in config else config["fast_nodes"]
                t_search = time.perf_counter()
                reply = engine.play(board, chess.engine.Limit(nodes=cap),
                                    game=game, info=chess.engine.INFO_SCORE | chess.engine.INFO_BASIC)
                if stats is not None:
                    kind = "sampled" if sampled else "fast"
                    stats[f"searches_{kind}"] = stats.get(f"searches_{kind}", 0) + 1
                    stats[f"nodes_{kind}"] = stats.get(f"nodes_{kind}", 0) + int(reply.info.get("nodes", 0))
                    stats[f"seconds_{kind}"] = stats.get(f"seconds_{kind}", 0.0) + (time.perf_counter() - t_search)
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


class _ReplayClaims:
    """Skip expensive claim replay only while no exact position has occurred twice.

    Keep the canonical python-chess outcome for any history with a duplicate.
    A next-move threefold claim is impossible before the first duplicate.
    Unknown python-chess versions always use the original implementation.
    """
    def __init__(self, board):
        self.enabled = chess.__version__ == "1.11.2"
        self.keys = {board._transposition_key()} if self.enabled else set()
        self.repeated = False

    def outcome(self, board):
        if not self.enabled or self.repeated:
            return board.outcome(claim_draw=True)
        outcome = board.outcome(claim_draw=False)
        if outcome is None and board.can_claim_fifty_moves():
            return chess.Outcome(chess.Termination.FIFTY_MOVES, None)
        return outcome

    def before_legal_move(self, board, move):
        # parse_uci already proved legality for a non-null move. For standard
        # chess this rules out checkmate and stalemate. With no repeated key
        # and a clock below 99, no repetition or fifty/75-move draw can apply.
        if (self.enabled and not self.repeated and move
                and board.halfmove_clock < 99):
            return (chess.Outcome(chess.Termination.INSUFFICIENT_MATERIAL, None)
                    if board.is_insufficient_material() else None)
        return self.outcome(board)

    def push(self, board, move):
        # Only if the slow path is active, detect a history barrier exactly
        # as python-chess does when replaying claimable repetitions.
        barrier = self.enabled and self.repeated and board.is_irreversible(move)
        board.push(move)
        if barrier:
            self.keys = {board._transposition_key()}
            self.repeated = False
        else:
            self.pushed(board)

    def pushed(self, board):
        if self.enabled and not self.repeated:
            key = board._transposition_key()
            if key in self.keys:
                self.repeated = True
            else:
                self.keys.add(key)


def validate_game(record, config, *, on_sample=None):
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
    claims = _ReplayClaims(board)
    for ply, uci in enumerate(moves):
        move = board.parse_uci(uci)
        if claims.before_legal_move(board, move) is not None:
            raise ValueError("moves after terminal position")
        if ply < config["random_plies"]:
            if move != random_opening_move(board,rng,config):
                raise ValueError("random opening/seed mismatch")
        if ply in by_ply:
            s = by_ply[ply]
            fen = board.fen()
            fields = fen.split()
            if (s["fen"], s["position_id"], s["bestmove"]) != (fen, digest(" ".join(fields[:5]).encode()), uci):
                raise ValueError("sample does not match game replay")
            cp, mate = s["score_cp"], s["mate"]
            if not ((cp is None and mate is None) or
                    ((cp is None) != (mate is None) and isinstance(cp if cp is not None else mate, int))):
                raise ValueError("expected no score or exactly one integer cp/mate score")
            if on_sample is not None:
                on_sample(s, board, move, fields)
        claims.push(board, move)
    outcome = claims.outcome(board)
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
    eval_file = getattr(args, "eval_file", None)
    preflight_teacher(args.engine, config, eval_file)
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
        record = validate_game(simulate(args.engine, config, index, eval_file=eval_file), config)
        atomic_text(path, canonical(record))
        print(f"game {index}: {record['result']} ({len(record['moves'])} plies, {len(record['samples'])} samples)", flush=True)


_PREP = {}


def _prep_init(config, settings, excluded_ids):
    _PREP.update(config=config, settings=settings, excluded=excluded_ids)


def _prep_job(job):
    """One game -> (index, file sha256, split, events); events are ("drop", reason) or ("row", leakage id, phase, row bytes, shard) in sample order."""
    path_s, _expected = job
    path = Path(path_s)
    config, (seed, validation_percent, max_cp, include_unfinished, shards), excluded_ids = _PREP["config"], _PREP["settings"], _PREP["excluded"]
    raw = path.read_bytes()
    r = json.loads(raw.decode("utf-8"))
    events = []
    def on_sample(s, board, move, fields):
        if r["result"] == "*" and not include_unfinished:
            events.append(("drop", "unfinished")); return
        if board.is_check():
            events.append(("drop", "check")); return
        if config.get("diverse_openings") and board.move_stack:
            prev=board.copy(stack=1);last=prev.pop()
            if prev.is_capture(last):
                events.append(("drop","after_capture"));return
        if board.is_capture(move) or move.promotion:
            events.append(("drop", "tactical_bestmove")); return
        if s["mate"] is not None:
            events.append(("drop", "mate")); return
        if s["score_cp"] is None:
            events.append(("drop", "missing_score")); return
        if abs(s["score_cp"]) > max_cp:
            events.append(("drop", "large_score")); return
        lid = digest(" ".join(fields[:4]).encode())
        if lid in excluded_ids:
            events.append(("drop", "opening_overlap")); return
        ph = phase(board)
        row = {**s, "game_index": r["index"], "result_stm": result_stm(r["result"], board.turn), "phase": ph}
        events.append(("row", lid, ph, canonical(row).encode(), int(s["position_id"][:16], 16) % shards))
    # Events are local only; nothing is returned until the entire game has
    # passed replay, including the verified outcome and termination.
    validate_game(r, config, on_sample=on_sample)
    split = "validation" if int(digest(f"{seed}:split:{r['index']}".encode())[:16], 16) % 100 < validation_percent else "train"
    return r["index"], digest(raw), split, events


def export_dataset(source, out, *, seed=0, validation_percent=10, shards=8, max_cp=1000,
                   include_unfinished=False, exclude_openings=None, workers=1):
    source, out = Path(source), Path(out)
    if out.exists():
        raise ValueError("export directory must not exist; never overwrite a dataset")
    if not 0 < validation_percent < 100 or not 1 <= shards <= 256 or max_cp <= 0:
        raise ValueError("invalid export settings")
    config = read_json(source / "config.json")
    opening_raw, excluded_ids = opening_positions(exclude_openings) if exclude_openings else (b"", set())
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
            # Disposable index: no durability requirement; final shards are fsynced
            # and atomically published only on successful export.
            db.execute("PRAGMA journal_mode=MEMORY")
            db.execute("PRAGMA synchronous=OFF")
            db.execute("PRAGMA cache_size=-65536")
            db.execute("CREATE TABLE seen (key TEXT PRIMARY KEY) WITHOUT ROWID")
            streams = {k: stack.enter_context(open(temp / f"{k[0]}-{k[1]:03d}.jsonl", "wb")) for k in counts}
            # Per-game work (replay validation, filters, row construction) is independent of the other games and runs in a process pool
            # (--workers); the order-dependent part (first occurrence wins in game order, counters, streams) stays sequential, so the output
            # is byte-identical for every worker count (tests/test_nnue_data.py).
            settings = (seed, validation_percent, max_cp, include_unfinished, shards)
            jobs = [(str(path), expected_index) for expected_index, path in enumerate(paths)]
            pool = None
            if workers > 1:
                pool = stack.enter_context(ProcessPoolExecutor(max_workers=workers, initializer=_prep_init, initargs=(config, settings, excluded_ids)))
                results = pool.map(_prep_job, jobs, chunksize=32)
            else:
                _prep_init(config, settings, excluded_ids)
                results = map(_prep_job, jobs)
            for (path_s, expected_index), (index, game_sha, split, events) in zip(jobs, results):
                path = Path(path_s)
                if index != expected_index or path != game_path(source, index):
                    raise ValueError("missing, duplicate or misnamed game index")
                games.append({"index": index, "sha256": game_sha})
                for ev in events:
                    if ev[0] == "drop":
                        drop(ev[1]); continue
                    _, lid, ph, rowbytes, shard = ev
                    if db.execute("INSERT OR IGNORE INTO seen VALUES (?)", (lid,)).rowcount == 0:
                        drop("duplicate"); continue
                    phases[f"{split}:{ph}"] = phases.get(f"{split}:{ph}", 0) + 1
                    bucket = (split, shard)
                    streams[bucket].write(rowbytes)
                    counts[bucket] += 1
                if (index + 1) % 4096 == 0:
                    db.commit()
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
                               "exporter_sha256": file_digest(__file__)},
                    "filters": filters, "phase_counts": phases, "files": files}
        atomic_text(temp / "manifest.json", canonical(manifest))
        os.rename(temp, out)
    return manifest


def _audit_shard(job):
    """Independent full legality/label audit; return compact binary digests."""
    out,f,opts,ngames,excluded=job
    path=Path(out)/f["file"]
    split,number=path.stem.split("-")
    if file_digest(path)!=f["sha256"]:raise ValueError("shard checksum mismatch: "+path.name)
    ph={};keys=bytearray();h=hashlib.sha256();count=0
    with path.open("rb") as stream:
        for line in stream:
            h.update(line)
            row=json.loads(line)
            board=chess.Board(row["fen"])
            move=board.parse_uci(row["bestmove"])
            gi=row["game_index"]
            if not isinstance(gi,int) or not 0<=gi<ngames:
                raise ValueError("wrong game split/index")
            wanted="validation" if int(digest(f"{opts['seed']}:split:{gi}".encode())[:16],16)%100<opts["validation_percent"] else "train"
            if split!=wanted:raise ValueError("wrong game split/index")
            fields=board.fen().split()
            lid=digest(" ".join(fields[:4]).encode())
            if (digest(" ".join(fields[:5]).encode())!=row["position_id"] or phase(board)!=row["phase"]
                    or int(row["position_id"][:16],16)%opts["shards"]!=int(number)):
                raise ValueError("position identity/phase/shard mismatch")
            if lid in excluded:raise ValueError("evaluation opening leakage")
            if (not board.is_valid() or board.is_check() or board.is_capture(move) or move.promotion
                    or row["mate"] is not None or not isinstance(row["score_cp"],int) or abs(row["score_cp"])>opts["max_cp"]):
                raise ValueError("filtered position present")
            result=row["result_stm"]
            if result not in (0.0,0.5,1.0) and not (result is None and opts["include_unfinished"]):
                raise ValueError("invalid WDL label")
            keys.extend(bytes.fromhex(lid))
            key=f"{split}:{row['phase']}";ph[key]=ph.get(key,0)+1
            count+=1
    if h.hexdigest()!=f["sha256"]:raise ValueError("shard checksum mismatch: "+path.name)
    if count!=f["rows"]:raise ValueError("shard row count mismatch")
    return bytes(keys),ph

def verify_dataset(out, workers=1):
    out = Path(out)
    raw_manifest=(out/"manifest.json").read_bytes()
    m=json.loads(raw_manifest)
    if m["schema"] != SCHEMA or m["source_config_sha256"] != digest(canonical(m["source_config"]).encode()):
        raise ValueError("manifest schema/config hash mismatch")
    opts = m["export"]
    shards = opts["shards"]
    if not 1 <= shards <= 256 or not 0 < opts["validation_percent"] < 100 or opts["max_cp"] <= 0:
        raise ValueError("invalid manifest settings")
    excluded_ids = opts.get("opening_exclusion_positions", [])
    if excluded_ids != sorted(set(excluded_ids)) or any(not re.fullmatch(r"[0-9a-f]{64}", x) for x in excluded_ids):
        raise ValueError("invalid opening exclusion manifest")
    expected_names = {f"{split}-{j:03d}.jsonl" for split in ("train", "validation") for j in range(shards)}
    if set(f["file"] for f in m["files"]) != expected_names or len(m["files"]) != len(expected_names):
        raise ValueError("missing/duplicate shard manifest entries")
    if {f.name for f in out.glob("*.jsonl")} != expected_names:
        raise ValueError("missing/extra shards on disk")
    indices = [g["index"] for g in m["games"]]
    if indices != list(range(len(indices))):
        raise ValueError("invalid source game index sequence")
    import numpy as np
    if workers<1:raise ValueError("positive audit workers required")
    if any(not isinstance(f["rows"],int) or f["rows"]<0 for f in m["files"]):
        raise ValueError("invalid shard row count")
    total=sum(f["rows"] for f in m["files"])
    # The entire exact digest index is 32 bytes per row; sort in place.
    # No Bloom filter or probabilistic shortcut. Same SHA256 ID as legacy SQLite.
    keys=np.empty((total,32),dtype=np.uint8)
    phases={};offset=0
    excluded=frozenset(excluded_ids)
    jobs=((str(out),f,opts,len(indices),excluded) for f in m["files"])
    with ExitStack() as stack:
        if workers>1:
            pool=stack.enter_context(ProcessPoolExecutor(max_workers=workers))
            # Batch windows bound the memory occupied by completed shard results.
            import itertools
            def batches():
                while batch:=list(itertools.islice(jobs,max(1,workers*2))):
                    yield from pool.map(_audit_shard,batch,chunksize=1)
            results=batches()
        else:results=map(_audit_shard,jobs)
        for raw,ph in results:
            block=np.frombuffer(raw,dtype=np.uint8).reshape(-1,32)
            end=offset+len(block);keys[offset:end]=block;offset=end
            for key,n in ph.items():phases[key]=phases.get(key,0)+n
    if offset!=total or phases!=m["phase_counts"]:raise ValueError("phase/row count mismatch")
    ks=keys.view("V32").ravel();ks.sort()
    for start in range(1,len(ks),250000):
        stop=min(len(ks),start+250000)
        if np.any(ks[start:stop]==ks[start-1:stop-1]):
            raise ValueError("duplicate position / possible train-validation leakage")
    if (out/"manifest.json").read_bytes()!=raw_manifest:raise ValueError("manifest changed during audit")
    return {"games":len(indices),"positions":total,"phase_counts":phases}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("generate")
    g.add_argument("--engine", required=True, type=Path)
    g.add_argument("--eval-file", type=Path, help="own verified NNUE teacher; hash bound to run")
    g.add_argument("--source-commit", required=True)
    g.add_argument("--out", required=True, type=Path)
    g.add_argument("--games", required=True, type=int)
    g.add_argument("--seed", type=int, default=20261207)
    g.add_argument("--nodes", type=int, default=2000)
    g.add_argument("--fast-nodes", type=int, default=None,
                   help="playout-cap randomisation: node cap of the plies that are NOT sampled (sampled plies keep --nodes)")
    g.add_argument("--hash-mb", type=int, default=16)
    g.add_argument("--random-plies", type=int, default=8)
    g.add_argument("--diverse-openings",action="store_true")
    g.add_argument("--max-plies", type=int, default=300)
    g.add_argument("--sample-every", type=int, default=4)
    e = sub.add_parser("export")
    e.add_argument("--source", required=True, type=Path)
    e.add_argument("--out", required=True, type=Path)
    e.add_argument("--seed", type=int, default=0)
    e.add_argument("--validation-percent", type=int, default=10)
    e.add_argument("--shards", type=int, default=8)
    e.add_argument("--workers", type=int, default=1, help="processes for the per-game work (replay, filters); the output is identical for every value")
    e.add_argument("--max-cp", type=int, default=1000)
    e.add_argument("--exclude-openings", type=Path, help="exclude every position in these UCI opening lines")
    e.add_argument("--include-unfinished", action="store_true", help="export eval-only samples with null result_stm")
    v = sub.add_parser("verify")
    v.add_argument("--dataset", required=True, type=Path)
    v.add_argument("--workers",type=int,default=1,help="parallel independent shard audits")
    a = p.parse_args()
    if a.cmd == "generate":
        generate(a)
    elif a.cmd == "verify":
        print(canonical(verify_dataset(a.dataset,workers=a.workers)), end="")
    else:
        m = export_dataset(a.source, a.out, seed=a.seed, validation_percent=a.validation_percent,
                           shards=a.shards, max_cp=a.max_cp, include_unfinished=a.include_unfinished,
                           exclude_openings=a.exclude_openings, workers=a.workers)
        print(canonical({"games": len(m["games"]), "positions": sum(f["rows"] for f in m["files"]),
                         "filters": m["filters"], "phase_counts": m["phase_counts"]}), end="")


if __name__ == "__main__":
    main()




