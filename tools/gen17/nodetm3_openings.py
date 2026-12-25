#!/usr/bin/env python3
"""Openings for the preregistered NodeTM test: generate with calib_openings.py, then drop every start position
already used by an earlier local panel (opening lists, match PGN/JSONL files under SCRATCHPAD).
usage: nodetm3_openings.py SCRATCHPAD COUNT OUT.txt"""
import glob, io, json, re, subprocess, sys
from pathlib import Path
import chess, chess.pgn
S, count, out = Path(sys.argv[1]), int(sys.argv[2]), Path(sys.argv[3])
T = Path(__file__).resolve().parents[1]

def key(moves):
    b = chess.Board()
    for m in moves:
        b.push_uci(m)
    return b.epd()

used, files = set(), 0
for f in glob.glob(str(S / '**/*openings*.txt*'), recursive=True):
    if '/venv/' in f or Path(f) == out:
        continue
    files += 1
    for line in Path(f).read_text(errors='ignore').splitlines():
        try:
            used.add(key(line.split()))
        except ValueError:
            pass
starts = set()
for f in glob.glob(str(S / '**/*.pgn'), recursive=True):
    files += 1
    with open(f, errors='ignore') as h:
        while (g := chess.pgn.read_game(h)) is not None:
            b = g.board()
            for i, m in enumerate(g.mainline_moves()):
                b.push(m)
                if i == 7:
                    starts.add(b.epd()); break
used |= starts
raw = out.with_suffix('.raw')
subprocess.run([sys.executable, str(T / 'research_scaling/calib_openings.py'), str(S / 'build-wide/blackthink'),
                str(T.parent / 'docs/holdout/20261223'), str(count + 300), str(raw), str(S / 'scale/pool*.btd'), '2026122594'], check=True)
fresh, seen = [], set()
for line in raw.read_text().splitlines():
    k = key(line.split())
    if k not in used and k not in seen:
        seen.add(k); fresh.append(line)
if len(fresh) < count:
    raise SystemExit(f'only {len(fresh)} fresh openings')
out.write_text('\n'.join(fresh[:count]) + '\n')
print(f'{count} openings; {files} earlier files, {len(used)} used start positions, {count + 300 - len(fresh)} dropped')
