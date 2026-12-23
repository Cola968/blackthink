#!/usr/bin/env python3
"""Exact integer evaluation of exported nets on the common validation pack, separately for White and Black to move.
usage: eval_by_side.py VALIDATION.btd OUT.json NET.bnn..."""
import json, sys
from pathlib import Path
import numpy as np
import torch
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import nnue_export as ex, nnue_train as nt  # noqa: E402,E401

rec = np.fromfile(sys.argv[1], np.uint8).reshape(-1, 32)
score = rec[:, 24:26].copy().view('<i2').reshape(-1).astype(np.float64)
stm = rec[:, 27]
sig = lambda x: 1 / (1 + np.exp(-x / 400))
out = {}
for path in sys.argv[3:]:
    q = ex.read_btnn(path)
    d = nt.decode(torch.from_numpy(rec.copy()), 1, 0, need_classical=False)
    pred = np.concatenate([np.asarray(ex.quantised_cp_batch(q, {k: d[k][i:i + 8192] for k in ('f_stm', 'f_nstm', 'bucket')})) for i in range(0, len(rec), 8192)]).astype(np.float64)
    out[Path(path).stem] = {name: dict(rows=int(m.sum()), mse=float(np.mean((sig(pred[m]) - sig(score[m])) ** 2)), mae_cp=float(np.mean(np.abs(pred[m] - score[m]))),
                                        bias_cp=float(np.mean(pred[m] - score[m]))) for name, m in (('white', stm == 0), ('black', stm == 1), ('all', stm >= 0))}
Path(sys.argv[2]).write_text(json.dumps(out, indent=1))
