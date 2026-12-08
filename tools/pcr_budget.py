#!/usr/bin/env python3
"""Nominal search budget of a generated run (docs/V0.5/PCR-PLAN.md): sum over all searched plies of the node cap that was requested
(`nodes` on sampled plies, `fast_nodes` — if the run uses playout-cap randomisation — on the others; random opening plies cost nothing).
Searches normally end at the cap, so this is an upper bound that is identical for every arm in the same way; the generation wall time is
the second, measured cost. Read-only.

  pcr_budget.py RUN [RUN ...]            -> per run: games, positions sampled, nominal nodes, nodes/game, nodes/sample
  pcr_budget.py RUN --budget-nodes N     -> how many games of this run's mean cost fit into N nominal nodes
"""
import argparse
import json
from pathlib import Path


def budget(run):
    run = Path(run)
    cfg = json.loads((run / "config.json").read_text())
    games = samples = nominal = plies = 0
    for p in sorted((run / "games").glob("*.json")):
        g = json.loads(p.read_text())
        games += 1
        samples += len(g["samples"])
        for ply in range(cfg["random_plies"], len(g["moves"])):
            sampled = (ply - cfg["random_plies"]) % cfg["sample_every"] == 0
            nominal += cfg["nodes"] if sampled or "fast_nodes" not in cfg else cfg["fast_nodes"]
            plies += 1
    return {"run": str(run), "games": games, "searched_plies": plies, "samples": samples, "nominal_nodes": nominal,
            "nodes_per_game": nominal / max(games, 1), "nodes_per_sample": nominal / max(samples, 1),
            "nodes_cap": cfg["nodes"], "fast_nodes": cfg.get("fast_nodes"), "sample_every": cfg["sample_every"]}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("runs", nargs="+", type=Path)
    ap.add_argument("--budget-nodes", type=float)
    a = ap.parse_args()
    for r in a.runs:
        b = budget(r)
        if a.budget_nodes:
            b["games_for_budget"] = int(a.budget_nodes // b["nodes_per_game"])
        print(json.dumps(b, sort_keys=True))


if __name__ == "__main__":
    main()
