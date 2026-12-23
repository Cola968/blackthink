#!/usr/bin/env python3
"""H768 v4 initialisation (research, default-off; changes nothing in the engine or the trainer).

Why: in the trained H768 v2 net the 256 added units carry about 0.1 % of the evaluation variance and use only 7 of 127 output
steps (analysis/h768-20261223/AGENT-3-neuronen.md). v2 started them far below the scale of the inherited units (output +-1/64,
input std 0.05). Hypothesis (not proven): starting them on the parent's own scale lets them take part.

v4 keeps the v2 property that makes widening exactly function preserving for ANY output magnitude: new units come in pairs with
identical input column and bias and negated output weights, so both activations are equal and the contributions cancel. Unlike v2
  input column : Gaussian, per-column RMS drawn from the parent's columns (times --input-scale)
  bias         : drawn from the parent's biases
  output       : |value| drawn per (bucket, half) from the parent's |w1| (times --output-scale), random sign, partner negated,
                 at least one grid step so that gradient passes the fake quantisation from step 1
All values are on the QAT export grid; the parent is put on the grid first (that is the net the engine plays).

usage: n7_h768v4_init.py --parent avg3.pt --out init-v4/checkpoint.pt [--hidden 768 --seed 6 --input-scale 1 --output-scale 1]
Then: nnue_train.py ... --hidden 768 --init-checkpoint init-v4/checkpoint.pt   (never --widen-init)."""
import argparse, hashlib, json
from pathlib import Path
import torch

QA, QB, CLIP = 255, 64, 1.98


def widen(state, hidden, seed=6, input_scale=1.0, output_scale=1.0):
    ft, b0, w1, b1 = (state[k].double() for k in ('ft.weight', 'b0', 'w1', 'b1'))
    old = b0.shape[0]; new = hidden - old
    if new <= 0 or new % 2 or hidden % 16 or hidden > 1024:
        raise ValueError('need an even number of new units and H <= 1024, H % 16 == 0')
    grid = lambda x, q: torch.round(x * q) / q
    ft, b0, w1 = grid(ft, QA), grid(b0, QA), grid(w1, QB)
    g = torch.Generator().manual_seed(seed * 7919 + hidden); half = new // 2
    pick = lambda n: torch.randint(0, old, (n,), generator=g)
    rms = ft[:-1].pow(2).mean(0).sqrt()[pick(half)] * input_scale
    col = grid((torch.randn(ft.shape[0], half, generator=g, dtype=torch.float64) * rms).clamp(-CLIP, CLIP), QA)
    col = col.clamp(-int(CLIP * QA) / QA, int(CLIP * QA) / QA); col[-1] = 0          # padding row stays zero
    bias = b0[pick(half)]
    nft = torch.zeros((ft.shape[0], hidden), dtype=torch.float64); nft[:, :old] = ft; nft[:, old::2] = col; nft[:, old + 1::2] = col
    nb0 = torch.zeros(hidden, dtype=torch.float64); nb0[:old] = b0; nb0[old::2] = bias; nb0[old + 1::2] = bias
    nw = torch.zeros((w1.shape[0], 2 * hidden), dtype=torch.float64); nw[:, :old] = w1[:, :old]; nw[:, hidden:hidden + old] = w1[:, old:]
    top = int(CLIP * QB)
    for k in range(w1.shape[0]):
        for src, dst in ((0, old), (old, hidden + old)):                               # side-to-move half, other half
            mag = torch.round(w1[k, src:src + old].abs()[pick(half)] * QB * output_scale).clamp(1, top)
            sign = torch.randint(0, 2, (half,), generator=g, dtype=torch.float64) * 2 - 1
            v = sign * mag / QB
            nw[k, dst:dst + new:2] = v; nw[k, dst + 1:dst + new:2] = -v
    return {'ft.weight': nft.float(), 'b0': nb0.float(), 'w1': nw.float(), 'b1': state['b1'].clone().float()}


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--parent', type=Path, required=True); p.add_argument('--out', type=Path, required=True)
    p.add_argument('--hidden', type=int, default=768); p.add_argument('--seed', type=int, default=6)
    p.add_argument('--input-scale', type=float, default=1.0); p.add_argument('--output-scale', type=float, default=1.0)
    a = p.parse_args(argv)
    ck = torch.load(a.parent, map_location='cpu', weights_only=True)
    if ck['config'].get('arch') != 'BT-A3' or 'vft' in ck['model']:
        raise SystemExit('parent must be a plain (folded) BT-A3 checkpoint')
    state = widen(ck['model'], a.hidden, a.seed, a.input_scale, a.output_scale)
    cfg = dict(ck['config'], hidden=a.hidden)
    sha = hashlib.sha256(a.parent.read_bytes()).hexdigest()
    a.out.parent.mkdir(parents=True, exist_ok=True)
    with a.out.open('xb') as f:
        torch.save({'model': state, 'config': cfg, 'step': 0, 'widened_from_sha256': sha}, f)
    print(json.dumps(dict(parent_sha256=sha, out_sha256=hashlib.sha256(a.out.read_bytes()).hexdigest(), hidden=a.hidden, seed=a.seed,
                          input_scale=a.input_scale, output_scale=a.output_scale)))


if __name__ == '__main__':
    main()
