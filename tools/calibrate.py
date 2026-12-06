#!/usr/bin/env python3
"""Calibrated Elo of Blackthink versions from gauntlet results and verified reference ratings.

Inputs: <gauntlet>/games.jsonl (tools/gauntlet.py) and a ratings file (JSON list):
  {"id", "rating", "error" (CCRL +/- , 95 %), "list", "list_date", "engine_version", "source_url",
   "verified": true, "verified_installed_version": "<version string reported by the binary>"}
REFUSES to produce a number unless every opponent used has verified == true, a source URL and
list date, and its engine_version equals the installed one. No rating is ever guessed.

Method: logistic maximum likelihood over all opponents (draws count 1/2): find x with
sum_i N_i * E(x - R_i) = total points. 95 % CI by a percentile bootstrap (fixed seed) that
resamples the games of each opponent and perturbs each reference rating by its stated error.
Result is a self-measured CCRL-calibrated strength, NOT an official CCRL rating: it depends on
the time control, hardware, opening set and the pool of opponents.
"""
import argparse
import collections
import json
import math
import random
import sys


def expected(d):
    return 1.0 / (1.0 + 10.0 ** (-d / 400.0))


def solve(points, ratings, counts):
    """Rating x such that sum N_i E(x - R_i) == total points (bisection)."""
    total = sum(points)
    lo, hi = -1000.0, 6000.0
    for _ in range(100):
        mid = (lo + hi) / 2
        if sum(n * expected(mid - r) for n, r in zip(counts, ratings)) < total:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def estimate(games_by_opp, rating_by_opp):
    opps = sorted(games_by_opp)
    counts = [len(games_by_opp[o]) for o in opps]
    pts = [sum(games_by_opp[o]) for o in opps]
    return solve(pts, [rating_by_opp[o] for o in opps], counts)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--games", required=True)
    ap.add_argument("--ratings", required=True)
    ap.add_argument("--min-games", type=int, default=100, help="minimum games per Blackthink version")
    ap.add_argument("--boot", type=int, default=10000)
    ap.add_argument("--seed", type=int, default=20261207)
    a = ap.parse_args()

    ratings = {r["id"]: r for r in json.load(open(a.ratings))}
    games = collections.defaultdict(lambda: collections.defaultdict(list))
    forfeits = collections.Counter()
    for line in open(a.games):
        r = json.loads(line)
        games[r["version"]][r["opponent"]].append(r["blackthink_points"])
        forfeits[(r["version"], r["forfeit"])] += r["forfeit"] is not None

    used = sorted({o for v in games.values() for o in v})
    problems = []
    for o in used:
        r = ratings.get(o)
        if not r:
            problems.append(f"{o}: no entry in ratings file")
            continue
        for k in ("rating", "error", "list", "list_date", "engine_version", "source_url", "verified_installed_version"):
            if r.get(k) in (None, ""):
                problems.append(f"{o}: missing '{k}'")
        if r.get("verified") is not True:
            problems.append(f"{o}: not marked verified")
        if r.get("engine_version") != r.get("verified_installed_version"):
            problems.append(f"{o}: CCRL version {r.get('engine_version')!r} != installed {r.get('verified_installed_version')!r}")
    if len(used) < 5:
        problems.append(f"only {len(used)} opponents with games, at least 5 required")
    for v, d in games.items():
        n = sum(len(x) for x in d.values())
        if n < a.min_games:
            problems.append(f"{v}: only {n} games (< {a.min_games})")
    if problems:
        print("NO ELO REPORTED - prerequisites not met:")
        for p in problems:
            print("  -", p)
        return 2

    rng = random.Random(a.seed)
    rating_by_opp = {o: float(ratings[o]["rating"]) for o in used}
    for v in sorted(games):
        d = games[v]
        point = estimate(d, rating_by_opp)
        boots = []
        for _ in range(a.boot):
            rb = {o: rng.gauss(rating_by_opp[o], ratings[o]["error"] / 1.96) for o in used}
            gb = {o: [rng.choice(g) for _ in g] for o, g in d.items()}
            boots.append(estimate(gb, {o: rb[o] for o in gb}))
        boots.sort()
        lo, hi = boots[int(0.025 * a.boot)], boots[int(0.975 * a.boot) - 1]
        n = sum(len(x) for x in d.values())
        print(f"{v}: {point:.1f} Elo (CCRL-calibrated, self-measured), 95% CI [{lo:.1f}, {hi:.1f}], {n} games")
        for o in sorted(d):
            s = sum(d[o]) / len(d[o])
            flag = "  <- extreme score, little information" if s < 0.05 or s > 0.95 else ""
            print(f"    vs {o:20s} {len(d[o]):4d} games  score {s * 100:5.1f} %  (opp CCRL {rating_by_opp[o]:.0f}){flag}")
    print("\nSelf-measured, CCRL-calibrated strength: not an official CCRL rating.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
