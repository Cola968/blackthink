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
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import nnue_data as nd  # noqa: E402


def _play(job):
    engine, config, index, path = job
    stats = {}
    t0 = time.perf_counter()
    record = nd.validate_game(nd.simulate(engine, config, index, stats), config)
    stats.update(index=index, game_seconds=time.perf_counter() - t0, plies=len(record["moves"]), samples=len(record["samples"]))
    nd.atomic_text(path, nd.canonical(record))
    # measured cost sidecar (never read by export/verify): <out>/stats/<game file name>
    sdir = Path(path).parent.parent / "stats"
    sdir.mkdir(exist_ok=True)
    nd.atomic_text(sdir / Path(path).name, nd.canonical(stats))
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
        for fut in as_completed([pool.submit(_play, j) for j in todo]):
            index, result, plies, samples = fut.result()
            done += 1
            positions += samples
            rate = done / max(1e-9, time.time() - t0) * 60
            print(f"game {index}: {result} ({plies} plies, {samples} samples) [{done}/{len(todo)}, {rate:.1f} games/min]", flush=True)
    dt = time.time() - t0
    print(f"finished {done} games, {positions} sampled positions in {dt:.1f} s", flush=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--engine", required=True, type=Path)
    p.add_argument("--source-commit", required=True)
    p.add_argument("--out", required=True, type=Path)
    p.add_argument("--games", required=True, type=int)
    p.add_argument("--workers", type=int, default=2)
    p.add_argument("--seed", type=int, default=20261207)
    p.add_argument("--nodes", type=int, default=2000)
    p.add_argument("--fast-nodes", type=int, default=None,
                   help="playout-cap randomisation: node cap of the plies that are NOT sampled (sampled plies keep --nodes); docs/V0.5/PCR-PLAN.md")
    p.add_argument("--hash-mb", type=int, default=16)
    p.add_argument("--random-plies", type=int, default=8)
    p.add_argument("--max-plies", type=int, default=300)
    p.add_argument("--sample-every", type=int, default=3, help="odd, so that both colours are sampled (default 3)")
    p.add_argument("--allow-single-colour", action="store_true",
                   help="permit an even --sample-every (every sampled position then has the same side to move; see docs/V0.5/N1-RESULTS.md)")
    a = p.parse_args()
    if a.sample_every % 2 == 0 and not a.allow_single_colour:
        p.error("--sample-every is even: every sampled position would have the same side to move (white, for an even --random-plies). "
                "Use an odd step (default 3) or pass --allow-single-colour")
    run(a)


if __name__ == "__main__":
    main()
