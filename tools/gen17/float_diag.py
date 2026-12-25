#!/usr/bin/env python3
"""Float checkpoints against their start: per layer the float change in quantisation steps, changed integers, saturation; on one position
file the float, fake-quant and integer evaluations and the loss per material phase. usage: float_diag.py START.pt VAL.btd OUT.json CKPT.pt ..."""
import json, sys
from pathlib import Path
import numpy as np, torch
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import nnue_train as T, nnue_export as E  # noqa: E401,E402
torch.set_num_threads(1)
def load(p):
    c = torch.load(p, map_location='cpu', weights_only=True); cfg = c['config']
    n = T.BTNet(cfg['hidden'], 1, qat=True, arch=int(cfg['arch'][-1]), scheme=cfg.get('bucket_scheme', 0)); n.load_state_dict(c['model']); n.eval()
    return n, c['model'], c.get('step')
rec = np.fromfile(sys.argv[2], np.uint8).reshape(-1, 32)
start, s0m, _ = load(sys.argv[1]); d = T.decode(torch.from_numpy(rec.copy()), start.arch, start.scheme, need_classical=False)
men = d['pieces'].numpy(); phase = {'all': men > 0, '25-32': men >= 25, '13-24': (men >= 13) & (men < 25), '2-12': men < 13}
lab = d['score'].double().numpy(); sig = lambda x: 1 / (1 + np.exp(-x / 400))
STEP = {'ft.weight': T.QA, 'b0': T.QA, 'w1': T.QB, 'b1': T.QA * T.QA * T.QB}
@torch.no_grad()
def evals(n, state):
    out = {}
    for mode, qat in (('float', False), ('fake', True)):
        out[mode] = np.concatenate([n(d['f_stm'][i:i + 4096], d['f_nstm'][i:i + 4096], d['bucket'][i:i + 4096], qat=qat).double().numpy() for i in range(0, len(lab), 4096)]) * 400
    out['integer'] = E.quantised_cp_batch(E.quantise(state, n.scheme if n.arch != 3 else n.scheme), d).double().numpy()
    return out
base = evals(start, s0m); rows = []
def summary(name, step, state, ev):
    r = dict(checkpoint=name, step=step, layers={})
    for k, q in STEP.items():
        a, b = state[k].double().numpy(), s0m[k].double().numpy(); delta = np.abs(a - b) * q
        r['layers'][k] = dict(mean_steps=float(delta.mean()), p99_steps=float(np.quantile(delta, 0.99)), max_steps=float(delta.max()),
                              ints_changed=float((np.rint(a * q) != np.rint(b * q)).mean()), saturated=float((np.abs(a) >= T.CLIP * 0.999).mean()) if k != 'b1' else 0.0)
    mid = np.abs(base['integer']) < 600
    for mode, v in ev.items():
        k, c = np.linalg.lstsq(np.stack([base[mode][mid], np.ones(mid.sum())], 1), v[mid], rcond=None)[0]
        r[mode] = dict(slope=float(k), offset=float(c), mean_abs_vs_start=float(np.abs(v - base[mode]).mean()),
                       loss={p: float(((sig(v[m]) - sig(lab[m])) ** 2).mean()) for p, m in phase.items()},
                       loss_after_removing_affine={p: float(((sig((v[m] - c) / k) - sig((lab[m] - 28.5) / 1.134)) ** 2).mean()) for p, m in phase.items()})
    r['fake_vs_integer_max_cp'] = float(np.abs(ev['fake'] - ev['integer']).max()); r['float_vs_integer_mean_cp'] = float(np.abs(ev['float'] - ev['integer']).mean())
    return r
rows.append(summary('start', 0, s0m, base))
for p in sys.argv[4:]:
    n, state, step = load(p); rows.append(summary(f'{Path(p).parent.name}/{Path(p).stem}', step, state, evals(n, state)))
    r = rows[-1]; print(r['checkpoint'], r['step'], ' '.join(f"{k}:{v['mean_steps']:.3f}/{v['ints_changed']:.4f}" for k, v in r['layers'].items()),
                        f"float loss {r['float']['loss']['all']:.6f} fake {r['fake']['loss']['all']:.6f} int {r['integer']['loss']['all']:.6f} slope {r['integer']['slope']:.4f} off {r['integer']['offset']:+.1f} affine-free {r['integer']['loss_after_removing_affine']['all']:.6f}", flush=True)
Path(sys.argv[3]).write_text(json.dumps(rows, indent=1) + '\n')
