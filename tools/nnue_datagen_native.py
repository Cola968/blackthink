#!/usr/bin/env python3
"""Native-engine variant of tools/nnue_datagen.py (docs/V0.5/STRENGTH-PLAN.md amendment 2).

The searches run in-process in `bt_selfplay` (src/selfplay_main.cpp): no UCI text, no process per game. Everything that defines the dataset
stays Codex' code: the configuration (nnue_data.make_config, same hash), the random opening (same RNG), the FEN/position_id/result/termination
of every record (python-chess replay) and the acceptance test (nnue_data.validate_game). A game that the validator rejects, or whose
opening/termination the native tool did not reproduce, is played again by the Python generator (nnue_data.simulate), so the output
directory is byte-compatible with `nnue_data.py generate` (including --eval-file). Classical runs also remain compatible with nnue_datagen.py.

  nnue_datagen_native.py --engine UCI_BINARY --native bt_selfplay --source-commit SHA --out DIR --games N [same options as nnue_datagen.py]
`--engine` is the UCI executable that the configuration hashes (it must be built from the same source as --native); both hashes are
recorded in <out>/native.json. `--verify-python K` additionally replays K games with the Python generator and reports whether the native
records are identical (the acceptance test of this tool; see tests/test_nnue_datagen_native.py).
"""
import argparse
import json
import random
import subprocess
import sys
import time
from concurrent.futures import ProcessPoolExecutor, wait, FIRST_COMPLETED
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import chess  # noqa: E402
import nnue_data as nd  # noqa: E402


def opening(config, index):
    """The random opening plies, exactly as nnue_data.simulate chooses them. Returns (moves, board) or None if the game ended inside it."""
    rng = random.Random(nd.game_seed(config["seed"], index))
    board, moves = chess.Board(), []
    while len(moves) < config["random_plies"]:
        if len(moves) >= config["max_plies"] or board.is_game_over(claim_draw=True):
            return None
        move = nd.random_opening_move(board,rng,config)
        moves.append(move.uci())
        board.push(move)
    return moves


def assemble(config, index, native):
    """Codex' record from the native tool's moves and samples (FEN, ids, result come from python-chess)."""
    by_ply = {s["ply"]: s for s in native["samples"]}
    board = chess.Board()
    samples = []
    for ply, uci in enumerate(native["moves"]):
        if ply in by_ply:
            s = by_ply[ply]
            fen=board.fen()
            samples.append({"ply": ply, "fen": fen, "position_id": nd.digest(" ".join(fen.split()[:5]).encode()), "score_cp": s["cp"], "mate": s["mate"],
                            "bestmove": s["bestmove"]})
        board.push(board.parse_uci(uci))
    outcome = board.outcome(claim_draw=True)
    return {"schema": nd.SCHEMA, "index": index, "engine_name": native["engine"], "config_sha256": nd.digest(nd.canonical(config).encode()),
            "moves": native["moves"], "samples": samples, "result": outcome.result() if outcome else "*",
            "termination": outcome.termination.name if outcome else "PLY_LIMIT"}


def _chunk(job):
    engine, native, config, indices, out, eval_file = job
    nd.verify_teacher_file(config, eval_file)
    cmd = [str(native), "--nodes", str(config["nodes"]), "--fast-nodes", str(config.get("fast_nodes", 0)), "--hash", str(config["hash_mb"]),
           "--random-plies", str(config["random_plies"]), "--max-plies", str(config["max_plies"]), "--sample-every", str(config["sample_every"])]
    if eval_file is not None:
        cmd.extend(["--eval-file", str(Path(eval_file).resolve())])
    jobs = []
    for i in indices:
        op = opening(config, i)
        if op is not None:jobs.append((i,op))
    results = {}
    if jobs:
        proc = subprocess.run(cmd, input="".join(f"{i} {' '.join(op) if op else '-'}\n" for i, op in jobs), capture_output=True, text=True)
        if not proc.returncode:
            expected={i for i,_ in jobs}
            try:
                for line in proc.stdout.splitlines():
                    g=json.loads(line);idx=g["index"]
                    if idx not in expected or idx in results:
                        raise ValueError("unexpected/duplicate native game index")
                    results[idx]=g
            except (ValueError,TypeError,KeyError):
                results.clear()  # malformed output: replay every requested index once
    done = []
    # Iterate the requested indices exactly once, including opening failures.
    # Previous code appended failed native jobs to fallback, then replayed
    # jobs + fallback, writing the same game and stats twice.
    for i in indices:
        record, stats, how = None, {}, "native"
        if i in results:
            try:
                record = nd.validate_game(assemble(config, i, results[i]), config)
                stats = dict(results[i]["stats"], generator="native", native_over=results[i]["over"])
            except (ValueError,KeyError,TypeError) as exc:
                how = f"python-fallback ({exc})"
        else:
            how = "python-fallback (native tool did not return the game)"
        if record is None:
            stats = {}
            t0 = time.perf_counter()
            record = nd.validate_game(nd.simulate(engine, config, i, stats, eval_file=eval_file), config)
            stats.update(generator="python", game_seconds=time.perf_counter() - t0)
        stats.update(index=i, plies=len(record["moves"]), samples=len(record["samples"]), how=how)
        path = nd.game_path(out, i)
        nd.atomic_text(path, nd.canonical(record))
        sdir = Path(out) / "stats"
        sdir.mkdir(exist_ok=True)
        nd.atomic_text(sdir / path.name, nd.canonical(stats))
        done.append((i, record["result"], len(record["moves"]), len(record["samples"]), how))
    return done


def bounded_completed(pool, jobs, max_pending):
    """Keep only a small bounded window of submitted chunks on large runs."""
    it=iter(jobs);pending=set()
    def fill():
        while len(pending)<max_pending:
            try:job=next(it)
            except StopIteration:break
            pending.add(pool.submit(_chunk,job))
    fill()
    while pending:
        done,pending=wait(pending,return_when=FIRST_COMPLETED)
        for fut in done:yield fut
        fill()


def run(args):
    config = nd.make_config(args)
    eval_file = getattr(args, "eval_file", None)
    nd.preflight_teacher(args.engine, config, eval_file)
    if eval_file is not None:
        check = subprocess.run([str(args.native.resolve()), "--eval-file", str(eval_file.resolve())],
                               input="", capture_output=True, text=True, timeout=30)
        if check.returncode:
            raise ValueError("native teacher network failed to load: " + check.stderr.strip())
    provenance = {"native_sha256": nd.file_digest(args.native), "uci_engine_sha256": nd.file_digest(args.engine)}
    if eval_file is not None:
        provenance["eval_file_sha256"] = config["eval_file_sha256"]
    out = Path(args.out)
    cfg_path = out / "config.json"
    if cfg_path.exists():
        if nd.read_json(cfg_path) != config:
            raise ValueError("resume rejected: configuration or binary/generator hash differs")
        if (out / "native.json").exists() and nd.read_json(out / "native.json") != provenance:
            raise ValueError("resume rejected: native binary or teacher changed")
    else:
        if out.exists() and any(out.iterdir()):
            raise ValueError("new run requires empty output directory")
        nd.atomic_text(cfg_path, nd.canonical(config))
        nd.atomic_text(out / "native.json", nd.canonical(provenance))
    todo = []
    for i in range(args.games):
        path = nd.game_path(out, i)
        if not path.exists():
            todo.append(i)
        elif nd.validate_game(nd.read_json(path), config)["index"] != i:
            raise ValueError("record index differs from filename")
    if not (out / "native.json").exists():
        nd.atomic_text(out / "native.json", nd.canonical(provenance))
    print(f"{args.games - len(todo)} games already complete, {len(todo)} to play with {args.workers} workers (native)", flush=True)
    if args.chunk<1 or args.workers<1:raise ValueError("positive chunk/workers required")
    chunks = (todo[k:k + args.chunk] for k in range(0, len(todo), args.chunk))
    t0, done, fallbacks = time.time(), 0, 0
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        jobs=((str(args.engine),str(args.native),config,c,str(out),str(eval_file.resolve()) if eval_file is not None else None) for c in chunks)
        for fut in bounded_completed(pool,jobs,max_pending=max(1,args.workers*4)):
            for index, result, plies, samples, how in fut.result():
                done += 1
                fallbacks += how != "native"
                if how != "native":
                    print(f"game {index}: {how}", flush=True)
            print(f"[{done}/{len(todo)}, {done / max(1e-9, time.time() - t0) * 60:.1f} games/min, {fallbacks} python fallbacks]", flush=True)
    print(f"finished {done} games in {time.time() - t0:.1f} s, {fallbacks} replayed by the Python generator", flush=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--engine", required=True, type=Path)
    ap.add_argument("--native", required=True, type=Path)
    ap.add_argument("--eval-file", type=Path, help="own verified NNUE teacher; hash bound to run")
    ap.add_argument("--source-commit", required=True)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--games", required=True, type=int)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--chunk", type=int, default=20, help="games per native process call (restart granularity)")
    ap.add_argument("--seed", type=int, default=4242001)
    ap.add_argument("--nodes", type=int, default=2000)
    ap.add_argument("--fast-nodes", type=int, default=None)
    ap.add_argument("--hash-mb", type=int, default=16)
    ap.add_argument("--random-plies", type=int, default=8)
    ap.add_argument("--diverse-openings",action="store_true")
    ap.add_argument("--max-plies", type=int, default=300)
    ap.add_argument("--sample-every", type=int, default=3)
    ap.add_argument("--allow-single-colour", action="store_true")
    args = ap.parse_args()
    if args.sample_every % 2 == 0 and not args.allow_single_colour:
        raise SystemExit("--sample-every must be odd so that both colours are sampled (or pass --allow-single-colour)")
    run(args)


if __name__ == "__main__":
    main()


