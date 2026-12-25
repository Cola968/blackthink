#!/usr/bin/env python3
"""Why does a fine-tuned net play differently? Compare exported nets with their start net on one labelled position file:
share of quantised weights changed, mean evaluation change, evaluation scale (slope against the start net) and error against the label.
usage: diag_net.py START.bnn VAL.btd NET.bnn ...   (RESEARCH_ONLY)"""
import json, sys
from pathlib import Path
import numpy as np, torch
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import nnue_train as T, nnue_export as E  # noqa: E401,E402
torch.set_num_threads(1)
loader = E.read_btnn
base = loader(sys.argv[1]); rec = np.fromfile(sys.argv[2], np.uint8).reshape(-1, 32)
d = T.decode(torch.from_numpy(rec.copy()), 3 if base.mirrored else 2, base.scheme, need_classical=False)
ev = lambda q: E.quantised_cp_batch(q, d).double().numpy()
s0 = ev(base); label = d['score'].double().numpy(); sig = lambda x: 1 / (1 + np.exp(-x / 400)); mid = np.abs(s0) < 600
slope = lambda y, x: float((x[mid] * y[mid]).sum() / (x[mid] ** 2).sum())
print(json.dumps(dict(net=Path(sys.argv[1]).name, mse=float(((sig(s0) - sig(label)) ** 2).mean()), label_slope_vs_start=slope(label, s0))))
for p in sys.argv[3:]:
    q = loader(p); s = ev(q)
    ch = {k: round(float((getattr(q, k) != getattr(base, k)).mean()), 4) for k in ('w0', 'b0', 'w1')}
    print(json.dumps(dict(net=Path(p).name, changed=ch, mean_abs_cp=round(float(np.abs(s - s0).mean()), 2), slope=round(slope(s, s0), 4), mse=round(float(((sig(s) - sig(label)) ** 2).mean()), 6))))
