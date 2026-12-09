#!/usr/bin/env python3
"""Read a bounded sample of existing N4 per-game statistics without modifying the run."""
import argparse
import json
import math
import random
from pathlib import Path
from statistics import median

def finite(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value) and value >= 0

def profile(run, start, stop, sample_size, seed=4, workers=None, games_per_min=None):
    if not 0 <= start < stop or not 1 <= sample_size <= 10000:
        raise ValueError("Invalid index range or sample size (max 10,000)")
    if (workers is None) != (games_per_min is None):
        raise ValueError("Provide both workers and a contemporaneous games/min or neither")
    if workers is not None and (workers < 1 or not finite(games_per_min) or games_per_min == 0):
        raise ValueError("Invalid throughput")
    config = json.loads((run / "config.json").read_text(encoding="utf-8"))
    indices = sorted(random.Random(seed).sample(range(start, stop), min(stop-start, sample_size)))
    counts = dict(missing=0, fallback=0, invalid=0)
    rows = []
    fields = ("game_seconds", "seconds_sampled", "seconds_fast", "nodes_sampled",
              "nodes_fast", "searches_sampled", "searches_fast", "samples", "plies")
    for idx in indices:
        path = run / "stats" / f"{idx:09d}.json"
        try:
            row = json.loads(path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            counts["missing"] += 1
            continue
        except (OSError, ValueError):
            counts["invalid"] += 1
            continue
        if not isinstance(row, dict) or row.get("index") != idx:
            counts["invalid"] += 1
            continue
        if row.get("generator") != "native":
            counts["fallback"] += 1
            continue
        if any(not finite(row.get(k)) for k in fields) or row["game_seconds"] <= 0:
            counts["invalid"] += 1
            continue
        # Stats are rounded to 1e-4 sec separately.
        if row["seconds_sampled"] + row["seconds_fast"] > row["game_seconds"] + .0002:
            counts["invalid"] += 1
            continue
        rows.append(row)
    result = {"range": [start, stop], "sample_requested": len(indices), "native_games": len(rows),
              "excluded": counts, "seed": seed,
              "policy": {k: config.get(k) for k in ("nodes", "fast_nodes", "sample_every", "random_plies", "max_plies")}}
    if not rows:
        return result
    totals = {k: sum(row[k] for row in rows) for k in fields}
    duration = totals["game_seconds"]
    search = totals["seconds_sampled"] + totals["seconds_fast"]
    nodes = totals["nodes_sampled"] + totals["nodes_fast"]
    result.update({"native_seconds": duration, "native_search_seconds": search,
                   "native_nonsearch_seconds": max(0, duration-search),
                   "native_search_share": min(1, search/duration),
                   "sampled_search_share": totals["seconds_sampled"]/search if search else None,
                   "search_nodes_per_second": nodes/search if search else None,
                   "mean_native_game_seconds": duration/len(rows),
                   "median_native_game_seconds": median(row["game_seconds"] for row in rows),
                   "mean_raw_samples_per_game": totals["samples"]/len(rows),
                   "mean_plies": totals["plies"]/len(rows),
                   "nodes_per_raw_sample": nodes/totals["samples"] if totals["samples"] else None,
                   "note": "Search/native timings exclude Python opening generation, JSON replay, validation, writes and scheduling. Raw samples are not filtered/deduplicated rows."})
    if workers is not None:
        worker_seconds = workers*60/games_per_min
        result["capacity_model"] = {"workers": workers, "games_per_min": games_per_min,
            "worker_seconds_per_completed_game": worker_seconds,
            "native_seconds_divided_by_worker_capacity": duration/len(rows)/worker_seconds,
            "unaccounted_worker_seconds_estimate": worker_seconds-duration/len(rows),
            "note": "Only a rough capacity estimate if the reported throughput covers this sample and workers stayed busy; includes idle, host overhead and sampling differences. Not measured Python/I/O time."}
    return result

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("run", type=Path, help="N4 campaign data/ directory")
    p.add_argument("--start", type=int, default=0)
    p.add_argument("--stop", type=int, required=True, help="Exclusive upper bound of a completed game-index range")
    p.add_argument("--sample", type=int, default=1000)
    p.add_argument("--seed", type=int, default=4)
    p.add_argument("--workers", type=int)
    p.add_argument("--games-per-min", type=float)
    a = p.parse_args()
    print(json.dumps(profile(a.run,a.start,a.stop,a.sample,a.seed,a.workers,a.games_per_min),indent=2,allow_nan=False))

if __name__ == "__main__":
    main()
