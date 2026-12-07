#!/usr/bin/env python3
"""Independent PGN/state audit for the archived V0.3 A/B campaign.

Uses python-chess for PGN parsing and reimplements the reported paired score,
normal CI, and harness LLR from results (not the project's replay utility).
"""
import collections
import json
import math
import pathlib
import re
import sys

import chess.pgn


def elo(score):
    score = min(max(score, 1e-6), 1 - 1e-6)
    return -400 * math.log10(1 / score - 1)


def expected(elo_diff):
    return 1 / (1 + 10 ** (-elo_diff / 400))


def parse_pgn(path):
    games, openings, errors = {}, {}, 0
    with path.open(encoding="utf-8") as stream:
        while (game := chess.pgn.read_game(stream)) is not None:
            errors += len(game.errors)
            headers = game.headers
            rnd, result = headers.get("Round", ""), headers.get("Result", "*")
            if "." not in rnd or result not in ("1-0", "0-1", "1/2-1/2"):
                continue
            pair, color_game = map(int, rnd.split(".", 1))
            points = {"1-0": 1.0, "0-1": 0.0, "1/2-1/2": 0.5}[result]
            if headers.get("White") != "candidate":
                points = 1 - points
            key = (pair - 1, color_game)
            if key in games:
                raise ValueError(f"duplicate game round {rnd} in {path.name}")
            games[key] = points
            openings[key] = " ".join(move.uci() for move in list(game.mainline_moves())[:8])
    return games, openings, errors


def check_run(log_path):
    name = log_path.stem
    log = log_path.read_text(encoding="utf-8")
    final = re.search(
        r"^final: pairs\s+(\d+) games\s+(\d+)\s+W/D/L\s+(\d+)/(\d+)/(\d+)"
        r"\s+penta \[([^\]]+)\]\s+Elo ([+-]?\d+\.\d+) \[([+-]?\d+\.\d+), ([+-]?\d+\.\d+)\]"
        r"\s+LLR ([+-]?\d+\.\d+).*?forfeits c/b (\d+)/(\d+)", log, re.M)
    if not final:
        return None
    pairs, ngames, w, d, losses = map(int, final.groups()[:5])
    target_penta = list(map(int, final.group(6).split(",")))
    target_elo, target_lo, target_hi, target_llr = map(float, final.groups()[6:10])
    forfeits = tuple(map(int, final.groups()[10:12]))
    games, openings, errors = parse_pgn(log_path.with_suffix(".pgn"))
    by_pair = collections.defaultdict(dict)
    for (pair, color_game), points in games.items():
        by_pair[pair][color_game] = points
    complete_pgn = {pair: sum(scores.values()) for pair, scores in by_pair.items()
                    if set(scores) == {1, 2}}
    opening_pairs = collections.defaultdict(dict)
    for (pair, color_game), seq in openings.items():
        opening_pairs[pair][color_game] = seq
    if any(len(sides) == 2 and sides[1] != sides[2] for sides in opening_pairs.values()):
        raise ValueError(f"color-swapped opening mismatch: {name}")

    state_path = log_path.with_suffix(".state.jsonl")
    records = [json.loads(row) for row in state_path.read_text(encoding="utf-8").splitlines()
               if row.strip()] if state_path.exists() else []
    if records:
        if len({r["idx"] for r in records}) != len(records):
            raise ValueError(f"duplicate state pair: {name}")
        if any(r["penta"] != round(2 * sum(r["game_points"])) for r in records):
            raise ValueError(f"state game_points/penta mismatch: {name}")
        penta_by_pair = {r["idx"]: r["penta"] for r in records}
        pair_points = [p for r in records for p in r["game_points"]]
        # Cross-check every finished pair present in the PGN against the state log.
        for pair, total in complete_pgn.items():
            if pair in penta_by_pair and round(2 * total) != penta_by_pair[pair]:
                raise ValueError(f"state/PGN pair mismatch {name} pair {pair + 1}")
    else:
        penta_by_pair = {pair: round(2 * total) for pair, total in complete_pgn.items()}
        pair_points = [p for pair in complete_pgn for p in by_pair[pair].values()]

    penta = [0] * 5
    for score_bin in penta_by_pair.values():
        penta[score_bin] += 1
    observed_wdl = (sum(x == 1 for x in pair_points), sum(x == .5 for x in pair_points),
                    sum(x == 0 for x in pair_points))
    if (len(penta_by_pair), len(pair_points), observed_wdl, penta, forfeits) != (
            pairs, ngames, (w, d, losses), target_penta, (0, 0)):
        raise ValueError(f"final raw-data mismatch: {name}: pairs={len(penta_by_pair)}, games={len(pair_points)}, "
                         f"WDL={observed_wdl}, penta={penta}, forfeits={forfeits}")
    if errors:
        raise ValueError(f"python-chess PGN errors={errors}: {name}")

    mean = sum(i * .25 * count for i, count in enumerate(penta)) / pairs
    variance = sum(count * (i * .25 - mean) ** 2 for i, count in enumerate(penta)) / pairs
    se = math.sqrt(variance / pairs)
    result_elo, lo, hi = elo(mean), elo(mean - 1.96 * se), elo(mean + 1.96 * se)
    elo0, elo1 = (-15, 5) if name.startswith("B_s1") else (0, 20)
    llr = pairs * (expected(elo1) - expected(elo0)) * (
        2 * mean - expected(elo0) - expected(elo1)) / (2 * variance)
    reported = (target_elo, target_lo, target_hi, target_llr)
    recomputed = (result_elo, lo, hi, llr)
    if any(abs(a - b) > .11 for a, b in zip(reported, recomputed)):
        raise ValueError(f"stats mismatch {name}: report={reported}, recomputed={recomputed}")
    missing = ngames - len(games)
    return (f"{name}: {pairs} pairs, W/D/L {w}/{d}/{losses}, Elo {result_elo:+.1f} "
            f"[{lo:+.1f},{hi:+.1f}], LLR {llr:+.2f}, PGN {len(games)}/{ngames}, "
            f"missing PGN games {missing}; state={'yes' if records else 'no'}")


def main():
    root = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else
                        "v0.3/docs/test-logs/v0.3/matches")
    failures, done = [], 0
    for log_path in sorted(root.glob("*.txt")):
        if "interrupted" in log_path.stem or log_path.stem.startswith("null_test"):
            continue
        try:
            result = check_run(log_path)
            if result:
                print(result)
                done += 1
        except Exception as error:
            failures.append(f"{log_path.name}: {error}")
    if failures:
        print("FAIL:\n" + "\n".join(failures))
        return 1
    print(f"PASS: {done} campaign runs internally consistent; raw pair score/CI/LLR independently recomputed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
