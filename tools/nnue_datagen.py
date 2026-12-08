#!/usr/bin/env python3
"""Parallel driver for Codex's deterministic self-play generator (tools/nnue_data.py).

No second generator: this file only runs nnue_data.simulate / validate_game / atomic_text for the missing game indices in a
process pool. The output directory (config.json + games/*.json) is byte-compatible with `nnue_data.py generate`, so either
tool can resume the other's run; every game is written atomically after its replay validation, so a killed run loses at most
the games in flight. Use a frozen, accepted engine binary only (docs/V0.5/CONTRACT.md section 5).
"""
import argparse
import sys
import time
from concurrent.futures import FIRST_COMPLETED, ProcessPoolExecutor, wait
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import nnue_data as nd  # noqa: E402


def _play(job):
    engine, config, index, path = job
    record = nd.validate_game(nd.simulate(engine, config, index), config)
    nd.atomic_text(path, nd.canonical(record))
    return index, record["result"], len(record["moves"]), len(record["samples"])


def run(args):
    config = nd.make_config(args)
    out = Path(args.out)
    cfg_path = out / "config.json"
    if cfg_path.exists():
        if nd.read_json(cfg_path) != config:
            raise ValueError("resume rejected: configuration or binary/generator hash differs")
    else:
        if out.exists() and any(out.iterdir()):
            raise ValueError("new run requires empty output directory")
        nd.atomic_text(cfg_path, nd.canonical(config))
    todo = []
    for index in range(args.games):
        path = nd.game_path(out, index)
        if path.exists():
            if nd.validate_game(nd.read_json(path), config)["index"] != index:
                raise ValueError("record index differs from filename")
        else:
            todo.append((str(args.engine), config, index, path))
    t0, done, positions = time.time(), 0, 0
    print(f"{args.games - len(todo)} games already complete, {len(todo)} to play with {args.workers} workers", flush=True)
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        jobs = iter(todo)
        # Keep the Windows process-pool queue bounded. Submitting tens of thousands of
        # Future objects at once delays visible progress and needlessly retains pickled jobs.
        pending = set()
        queue_limit = max(args.workers, args.workers * 2)
        for _ in range(min(queue_limit, len(todo))):
            pending.add(pool.submit(_play, next(jobs)))
        while pending:
            finished, pending = wait(pending, return_when=FIRST_COMPLETED)
            for fut in finished:
                index, result, plies, samples = fut.result()
                done += 1
                positions += samples
                rate = done / max(1e-9, time.time() - t0) * 60
                print(f"game {index}: {result} ({plies} plies, {samples} samples) [{done}/{len(todo)}, {rate:.1f} games/min]", flush=True)
                try:
                    pending.add(pool.submit(_play, next(jobs)))
                except StopIteration:
                    pass
    dt = time.time() - t0
    print(f"finished {done} games, {positions} sampled positions in {dt:.1f} s", flush=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--engine", required=True, type=Path)
    p.add_argument("--eval-file", required=True, type=Path)
    p.add_argument("--source-commit", default="", help="40-character engine source commit, if available")
    p.add_argument("--out", required=True, type=Path)
    p.add_argument("--games", required=True, type=int)
    p.add_argument("--workers", type=int, default=2)
    p.add_argument("--seed", type=int, default=20261207)
    p.add_argument("--nodes", type=int, default=2000)
    p.add_argument("--hash-mb", type=int, default=16)
    p.add_argument("--random-plies", type=int, default=8)
    p.add_argument("--max-plies", type=int, default=300)
    p.add_argument("--sample-every", type=int, default=4)
    run(p.parse_args())


if __name__ == "__main__":
    main()
