#!/usr/bin/env python3
"""Teacher depth study: how close is a shallower own search (and the static net) to a 200k-node own search on the same rows?
usage: study.py NET.pt ROWS.btd LABEL_ROOT INDEX.npy  (LABEL_ROOT/nNODES/part-00000.npy). Win-expectation scale sigmoid(cp/400). RESEARCH_ONLY."""
import sys, json
from pathlib import Path
import numpy as np, torch
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import nnue_train as T  # noqa: E402
pt, rows, root, idx = sys.argv[1], sys.argv[2], Path(sys.argv[3]), np.load(sys.argv[4])[:20000]
lab = {int(d.name[1:]): np.load(d / 'part-00000.npy') for d in root.glob('n*')}; ref = lab.pop(200000)
d = np.memmap(rows, np.uint8, 'r').reshape(-1, 32)[idx]
c = torch.load(pt, weights_only=True); cfg = c['config']; net = T.BTNet(cfg['hidden'], 1, qat=True, arch=int(cfg['arch'][-1]), scheme=cfg['bucket_scheme']); net.load_state_dict(c['model'])
with torch.no_grad():
    q = T.decode(torch.from_numpy(d.copy()), net.arch, net.scheme, need_classical=False); static = net(q['f_stm'], q['f_nstm'], q['bucket']).numpy() * 400
m = (ref[:, 4] == 0) & (ref[:, 5] & 4 == 0)
for x in lab.values(): m &= (x[:, 4] == 0) & (x[:, 5] & 4 == 0)
sg = lambda x: 1 / (1 + np.exp(-np.clip(x, -2000, 2000) / 400)); r = sg(ref[m, 0].astype(float))
out = dict(rows=int(m.sum()), reference_nodes=200000)
for name, v in [('static', static[m])] + [(str(n), lab[n][m, 0].astype(float)) for n in sorted(lab)]:
    e = (sg(v) - r) ** 2; out[name] = dict(mse=round(float(e.mean()), 6), mse_se=round(float(e.std() / len(e) ** 0.5), 6), mean_abs_cp=round(float(np.abs(np.clip(v, -2000, 2000) - np.clip(ref[m, 0], -2000, 2000)).mean()), 1))
print(json.dumps(out, indent=1))
