#!/usr/bin/env python3
"""Reproducible NPS A/B for NNUE-optimised builds: `bench <depth> <net> [lazy]` (8 fixed positions, 1 thread) repeated with the
arms in ALTERNATING order; reports per-arm NPS (median, mean, min, max, CV), the node count of every run (must be identical across arms
-> same search tree) and the median speed-up. Needs an exclusive CPU slot (--cpu-released-confirmed); process priority normal; no other
load. Arms: --arm NAME=EXE[|extra bench args] e.g. base=ref.exe  lazy=opt.exe|lazy"""
import argparse, json, re, statistics as st, subprocess, time
from pathlib import Path


def one(exe, extra, net, depth):
    r = subprocess.run([exe, "bench", str(depth), net, *extra], capture_output=True, text=True, timeout=900)
    nodes = int(re.search(r"Nodes searched: (\d+)", r.stdout).group(1)); ms = int(re.search(r"Time \(ms\): (\d+)", r.stdout).group(1))
    return nodes, ms


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--net", required=True); ap.add_argument("--arm", action="append", required=True)
    ap.add_argument("--depth", type=int, default=9); ap.add_argument("--reps", type=int, default=9); ap.add_argument("--out", required=True)
    ap.add_argument("--cpu-released-confirmed", action="store_true")
    a = ap.parse_args()
    if not a.cpu_released_confirmed: raise SystemExit("run only with an exclusive, released CPU slot")
    arms = {}
    for s in a.arm:
        name, rest = s.split("=", 1); exe, *extra = rest.split("|")
        arms[name] = (exe, extra)
    res = {n: [] for n in arms}
    for _ in arms: pass
    for rep in range(a.reps):
        order = list(arms) if rep % 2 == 0 else list(reversed(list(arms)))
        for n in order:
            nodes, ms = one(arms[n][0], arms[n][1], a.net, a.depth)
            res[n].append({"nodes": nodes, "ms": ms, "nps": nodes * 1000 / max(ms, 1)})
    rep = {"net": a.net, "depth": a.depth, "reps": a.reps, "arms": {}}
    for n, rs in res.items():
        nps = [r["nps"] for r in rs]
        rep["arms"][n] = {"exe": arms[n][0], "extra": arms[n][1], "median_nps": st.median(nps), "mean_nps": st.mean(nps), "min": min(nps), "max": max(nps),
                          "cv_pct": 100 * st.pstdev(nps) / st.mean(nps), "node_counts": sorted({r["nodes"] for r in rs}), "runs": rs}
    names = list(arms)
    rep["identical_node_counts_all_arms"] = len({tuple(rep["arms"][n]["node_counts"]) for n in names}) == 1 and all(len(rep["arms"][n]["node_counts"]) == 1 for n in names)
    base = rep["arms"][names[0]]["median_nps"]
    rep["speedup_vs_first_arm_median"] = {n: rep["arms"][n]["median_nps"] / base for n in names}
    Path(a.out).write_text(json.dumps(rep, indent=1))
    print(json.dumps({"speedup": rep["speedup_vs_first_arm_median"], "identical_node_counts": rep["identical_node_counts_all_arms"]}))


if __name__ == "__main__":
    main()
