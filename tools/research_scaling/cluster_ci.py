#!/usr/bin/env python3
"""Re-analyse pooled matches whose seeds shared one opening book: the opening, not the pair, is the sampling unit.
usage: cluster_ci.py WORKDIR"""
import glob, json, math, re, sys
from collections import defaultdict
from pathlib import Path


def elo(s):
    return -400 * math.log10(1 / min(max(s, 1e-6), 1 - 1e-6) - 1)


work = Path(sys.argv[1])
for summary in sorted(work.glob('summary-*.json')):
    for m in json.loads(summary.read_text())['matches']:
        tag = f"{m['cand']}-vs-{m['base']}-{m['budget']}".replace('/', '_')
        files = sorted(glob.glob(str(work / 'match' / f'{tag}-s*.jsonl')))
        clusters = defaultdict(list)
        for f in files:
            for line in open(f):
                r = json.loads(line)
                clusters[r['idx'] % 400].append(r['penta'] / 4)
        xs = [x for c in clusters.values() for x in c]
        n, k = len(xs), len(clusters)
        mean = sum(xs) / n
        se = math.sqrt(sum(sum(x - mean for x in c) ** 2 for c in clusters.values()) / n / n * k / (k - 1))
        naive = math.sqrt(sum((x - mean) ** 2 for x in xs) / n / n)
        print(f"{summary.stem[8:]:20s} {m['cand']:>12s} vs {m['base']:<12s} [{m['budget']}] {elo(mean):+7.1f} [{elo(mean - 1.96 * se):+.1f}, {elo(mean + 1.96 * se):+.1f}] "
              f"pairs {n} openings {k} width x{se / naive:.2f}")
