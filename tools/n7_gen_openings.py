#!/usr/bin/env python3
"""Generate N distinct, balanced 8-ply openings (random legal plies, filtered by |eval| <= 60 cp at 5000 nodes of Gen13 c0 on the release exe). Own generation, no holdout data. Format = balanced_8ply.txt (FEN lines? see head of that file)."""
import random, subprocess, sys, chess
from pathlib import Path
W = Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work'); N = int(sys.argv[1]); out = Path(sys.argv[2]); seed = int(sys.argv[3]) if len(sys.argv) > 3 else 20261220
EXE = str(W / 'gen2-run/release-test/pkg-gen13c0/blackthink.exe'); NET = str(W / 'gen2-run/champions/h512-a13c0.bnn')
p = subprocess.Popen([EXE], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1)
def tx(s): p.stdin.write(s + '\n'); p.stdin.flush()
tx(f'setoption name EvalFile value {NET}'); tx('isready')
while 'readyok' not in p.stdout.readline(): pass
random.seed(seed); seen = set(); res = []
while len(res) < N:
    b = chess.Board()
    for _ in range(8):
        m = list(b.legal_moves)
        if not m: break
        b.push(random.choice(m))
    if b.is_game_over() or b.fen().split(' ')[0] in seen: continue
    tx('position fen ' + b.fen()); tx('go nodes 5000'); sc = None
    while True:
        ln = p.stdout.readline()
        if ln.startswith('info') and ' score cp ' in ln: sc = int(ln.split(' score cp ')[1].split()[0])
        if ln.startswith('bestmove'): break
    if sc is not None and abs(sc) <= 60: seen.add(b.fen().split(' ')[0]); res.append(' '.join(m.uci() for m in b.move_stack))
tx('quit'); out.write_text('\n'.join(res) + '\n'); print(len(res), 'openings ->', out)
