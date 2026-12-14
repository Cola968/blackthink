#!/usr/bin/env python3
"""Exact output-scale variant of a trained run: multiplies the output layer (w1, b1) of best.pt/checkpoint.pt by FACTOR.
cp = out * SCALE, so this is an exact float rescale of every evaluation by FACTOR (no retraining, no data change). The
original run is never modified; export the new run with tools/nnue_export.py (its fidelity/parity gates decide).
  python tools/n6_scale_net.py --run RUN --out-run RUN-s078 --factor 0.78
"""
import argparse, json, shutil, torch
from pathlib import Path
p = argparse.ArgumentParser(); p.add_argument('--run', type=Path, required=True); p.add_argument('--out-run', type=Path, required=True); p.add_argument('--factor', type=float, required=True)
a = p.parse_args()
if a.out_run.exists(): raise SystemExit('output run exists; refusing to overwrite')
if not 0.5 <= a.factor <= 1.5: raise SystemExit('factor outside the plausible 0.5..1.5 range')
a.out_run.mkdir(parents=True)
for n in ('config.json',): shutil.copy2(a.run / n, a.out_run / n)
for n in ('best.pt', 'checkpoint.pt'):
    c = torch.load(a.run / n, map_location='cpu', weights_only=False)
    for k in ('w1', 'b1'): c['model'][k] = c['model'][k] * a.factor
    torch.save(c, a.out_run / n)
(a.out_run / 'SCALE.json').write_text(json.dumps(dict(source_run=str(a.run), factor=a.factor, layers=['w1', 'b1'])))
print('ok', a.out_run)
