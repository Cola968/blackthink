#!/usr/bin/env python3
"""Preliminary CCRL-Blitz-anchored performance estimate from sprt.py state files (NOT a CCRL rating).
usage: calib_elo.py MATCHDIR"""
import json, sys
from pathlib import Path
import numpy as np
# verbatim values from docs/V0.7/CALIB-MIRROR-AVG3-2026-12-22.md (CCRL Blitz 12.12.2026); +/- taken as a 95 % interval
REF = {'drofa-4.1.0': (3287, 10), 'cadie-2.1': (3283, 11), 'stash-33.0': (3273, 14), 'stash-37.0': (3419, 11)}


def ml(scores, refs):
    n = sum(len(s) for s in scores); total = sum(s.sum() for s in scores)
    if total <= 0 or total >= 2 * n:
        return float('nan')
    lo, hi = 1000.0, 5000.0
    for _ in range(50):
        mid = (lo + hi) / 2
        exp = sum(2 * len(s) / (1 + 10 ** ((r - mid) / 400)) for s, r in zip(scores, refs))
        lo, hi = (mid, hi) if exp < total else (lo, mid)
    return lo


rng = np.random.default_rng(1)
data = {}
for name in REF:
    f = Path(sys.argv[1]) / f'{name}.jsonl'
    if not f.exists():
        continue
    pts, wdl, lost = [], [0, 0, 0], {'candidate': 0, 'baseline': 0}
    for line in f.read_text().splitlines():
        try:
            d = json.loads(line)
        except json.JSONDecodeError:
            continue
        pts.append(d['penta'] / 2)
        for p in d['game_points']:
            wdl[0 if p == 1 else 1 if p == 0.5 else 2] += 1
        for who in d['forfeits']:
            lost[who] += 1
    if pts:
        data[name] = (np.array(pts), wdl, lost)


def report(names, label):
    names = [n for n in names if n in data]
    if not names:
        return
    scores = [data[n][0] for n in names]
    point = ml(scores, [REF[n][0] for n in names])
    boot = [ml([rng.choice(s, len(s)) for s in scores], [rng.normal(REF[n][0], REF[n][1] / 1.96) for n in names]) for _ in range(1500)]
    lo, hi = np.nanpercentile(boot, [2.5, 97.5])
    print(f'{label}: {point:.0f} [95 % {lo:.0f} .. {hi:.0f}] games {int(2 * sum(map(len, scores)))}')


for n, (s, w, lost) in data.items():
    print(f'{n} (ref {REF[n][0]}): games {2 * len(s)}, pair score {s.sum():.1f}/{2 * len(s)}, candidate W/D/L {w[0]}/{w[1]}/{w[2]}, time forfeits candidate {lost["candidate"]} opponent {lost["baseline"]}')
report(['drofa-4.1.0', 'cadie-2.1', 'stash-33.0'], 'MAIN (3 references)')
report(['stash-37.0'], 'extra, stronger reference only')
