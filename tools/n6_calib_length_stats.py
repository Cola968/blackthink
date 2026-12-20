#!/usr/bin/env python3
"""Independent check of game-length statistics from raw calibration state files (read-only). usage: n6_calib_length_stats.py <dir>..."""
import json, re, sys, collections
from pathlib import Path
B = [(0, 40, '<40'), (40, 80, '40-79'), (80, 999, '>=80')]
tot = collections.defaultdict(lambda: collections.defaultdict(lambda: [0, 0, 0])); allwdl = [0, 0, 0]; losses_len = collections.defaultdict(list)
for d in sys.argv[1:]:
    for st in Path(d).glob('*.state.jsonl'):
        k = st.name.split('.state')[0]
        for line in st.read_text().splitlines():
            r = json.loads(line)
            for g, pts in zip(r['pgn'], r['game_points']):
                nm = max([int(x) for x in re.findall(r'(\d+)\.\s', g)] or [0]); idx = 0 if pts == 1 else (1 if pts == 0.5 else 2)
                allwdl[idx] += 1
                for lo, hi, n in B:
                    if lo <= nm < hi: tot[k][n][idx] += 1
                if idx == 2: losses_len[k].append(nm)
print('total W/D/L', allwdl, sum(allwdl))
for k in tot:
    row = []
    for _, _, n in B:
        w, d, l = tot[k][n]; t = w + d + l; row.append(f"{n}: {w}/{d}/{l} ({100*(w+d/2)/t:.2f} %)" if t else f"{n}: -")
    L = losses_len[k]; ge80 = sum(1 for x in L if x >= 80)
    print(f"{k:18s} " + ' | '.join(row) + f" | losses>=80 moves: {ge80}/{len(L)}")
