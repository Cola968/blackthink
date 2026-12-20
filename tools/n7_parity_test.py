#!/usr/bin/env python3
"""N7-A parity: random BT-A3 net -> trainer decode (arch 3) -> quantise/export -> Python reference vs C++ engine `eval` on random positions.
usage: n7_parity_test.py --engine <exe> [--arch 3|2] [--positions 300]"""
import argparse, random, sys, tempfile, os
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent)); import numpy as np, torch, chess
import nnue_train as nt, nnue_export as ne
ap = argparse.ArgumentParser(); ap.add_argument('--engine', required=True); ap.add_argument('--arch', type=int, default=3); ap.add_argument('--positions', type=int, default=300); ap.add_argument('--hidden', type=int, default=64); a = ap.parse_args()
torch.manual_seed(5); net = nt.BTNet(a.hidden, 11, arch=a.arch, scheme=1)
with torch.no_grad():
    net.ft.weight[:-1].normal_(0, 0.15); net.w1.normal_(0, 0.05); net.b1.normal_(0, 0.02); net.b0.normal_(0, 0.05)
sd = net.state_dict(); q = ne.quantise({"ft.weight": sd["ft.weight"], "b0": sd["b0"], "w1": sd["w1"], "b1": sd["b1"]}, scheme=1); q.mirrored = (a.arch == 3)
f = Path(tempfile.mkdtemp()) / 'n.bnn'; ne.write_btnn(q, f); back = ne.read_btnn(f); assert back.mirrored == q.mirrored
rng = random.Random(3); fens = []
while len(fens) < a.positions:
    b = chess.Board()
    for _ in range(rng.randint(0, 120)):
        ms = list(b.legal_moves)
        if not ms or b.is_game_over(): break
        b.push(rng.choice(ms))
    if not b.is_game_over() and not b.is_check(): fens.append(b.fen())
bad = []
for fe in fens:
    r = ne.ref_cp_fen(back, fe); e = ne.engine_eval(a.engine, f, fe)
    if r != e: bad.append((fe, r, e))
print(f"arch {a.arch}: {len(fens)} positions, {len(bad)} mismatches", bad[:3])
sys.exit(1 if bad else 0)
