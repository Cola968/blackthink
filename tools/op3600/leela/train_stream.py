#!/usr/bin/env python3
"""Separate experiment with external data (owner's approval 2026-12-30): same network, loss and export as train_a4.py, but the data is streamed from disk and
mixed in fixed shares. Results stay in the leela folder; nothing here may enter the candidate without the owner's decision.
usage: train_stream.py --out leela/runs/B --own DIR... --ext DIR... --share 0.25 --map map.json --steps N [--pool 48] [--init ckpt]
Every arm sees the same number of steps, the same schedule, seed and starting weights; only --share (external part of each batch) differs."""
import argparse, json, math, os, sys, time, threading, queue
from pathlib import Path
import numpy as np, torch
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import train_a4 as A
ROW, CH = 32, 4096   # rows per chunk: consecutive rows stem from few games, so chunks are drawn at random and mixed in a large pool


class Source:
    """endless random chunks of a set of files, every chunk once per pass; reads only what it returns (no whole file in RAM)"""
    def __init__(s, dirs, seed, table=None):
        fs = [f for d in dirs for f in sorted(Path(d).glob('*.btd')) if 'val' not in f.name and (f.name[0] == 't' or 'train' in f.name)]; assert fs, dirs
        s.m = [np.memmap(f, np.uint8, 'r') for f in fs]; s.ix = np.array([(i, j) for i, m in enumerate(s.m) for j in range(len(m) // ROW // CH)], dtype=np.int64); assert len(s.ix), 'files too small'
        s.rows = sum(len(m) // ROW for m in s.m); s.rng = np.random.default_rng(seed); s.table = table; s.at = len(s.ix); s.passes = 0
    def take(s, n):
        out, got = [], 0
        while got < n:
            if s.at >= len(s.ix): s.rng.shuffle(s.ix); s.at = 0; s.passes += 1
            i, j = s.ix[s.at]; s.at += 1; r = np.array(s.m[i][j * CH * ROW:(j + 1) * CH * ROW]).reshape(-1, ROW)
            if s.table is not None: r = s.rescale(r)
            out.append(r); got += len(r)
        return np.concatenate(out)[:n]
    def rescale(s, r):  # score to our scale; then the generator's own rule: below 4000, above 1000 only one in eight
        sc = np.interp(r[:, 24:26].copy().view('<i2')[:, 0].astype(np.float64), *s.table).round().astype('<i2'); r[:, 24:26] = sc[:, None].view(np.uint8); a = np.abs(sc.astype(np.int32))
        return r[(a < 4000) & ((a <= 1000) | (s.rng.random(len(a)) < .125))]


def main():
    ap = argparse.ArgumentParser(); a = ap.add_argument
    a('--out', required=True); a('--own', nargs='*', default=[]); a('--ext', nargs='*', default=[]); a('--share', type=float, required=True); a('--map'); a('--val', nargs='+', required=True); a('--init')
    a('--steps', type=int, required=True); a('--hidden', type=int, default=768); a('--batch', type=int, default=16384); a('--pool', type=int, default=48, help='million rows on the GPU'); a('--lr', type=float, default=1e-3)
    a('--final', type=float, default=.005); a('--seed', type=int, default=1); a('--every', type=int, default=3000); o = ap.parse_args()
    out = Path(o.out).resolve(); assert Path(__file__).resolve().parent in out.parents, 'results of this experiment must stay in the leela folder'
    assert 0 <= o.share <= 1 and (o.share == 0 or (o.ext and o.map)) and (o.share == 1 or o.own); dev = 'cuda'; torch.backends.cuda.matmul.allow_tf32 = True; torch.set_num_threads(1); out.mkdir(parents=True, exist_ok=True)
    net = A.Net(o.hidden, o.seed).to(dev)
    if o.init: net.load_state_dict(torch.load(o.init, map_location=dev, weights_only=True)['model'])
    opt = torch.optim.AdamW(net.parameters(), lr=o.lr, weight_decay=0., betas=(.9, .999), fused=True); ema = {k: v.detach().clone() for k, v in net.state_dict().items()}; step = 0; ck = out / 'checkpoint.pt'
    if ck.exists(): c = torch.load(ck, map_location=dev, weights_only=True); net.load_state_dict(c['model']); opt.load_state_dict(c['opt']); ema = c['ema']; step = c['step']; print('resumed at', step, '(the data stream starts anew with another seed)', flush=True)
    tab = None
    if o.map: t = json.load(open(o.map)); tab = (np.array(t['x'], float), np.array(t['y'], float)); assert (np.diff(tab[0]) > 0).all() and (np.diff(tab[1]) >= 0).all()
    src = []
    if o.share < 1: src.append((Source(o.own, o.seed + step), 1 - o.share))
    if o.share > 0: src.append((Source(o.ext, o.seed + 7919 + step, tab), o.share))
    val = {Path(v).parent.name + '/' + Path(v).stem: torch.from_numpy(np.fromfile(v, np.uint8).reshape(-1, ROW)[::4].copy()).to(dev) for v in o.val}; assert len(val) == len(o.val)
    N = o.pool * 1000000; PART = 1 << 20; q = queue.Queue(2); err = []
    def reader():
        try:
            while True: q.put(np.concatenate([s.take(round(PART * w)) for s, w in src]))
        except Exception as e: err.append(e); q.put(None)
    threading.Thread(target=reader, daemon=True).start()
    def part():
        x = q.get()
        if x is None: raise err[0]
        return torch.from_numpy(x).to(dev)
    g = torch.Generator(dev).manual_seed(o.seed + step); pool = torch.empty((N, ROW), dtype=torch.uint8, device=dev); i = 0
    while i < N: x = part()[:N - i]; pool[i:i + len(x)] = x; i += len(x)
    print(json.dumps(dict(share=o.share, steps=o.steps, rows=[s.rows for s, _ in src], pool=N, args=vars(o))), flush=True); t0, s0, run, used = time.time(), step, torch.zeros((), device=dev), 0
    while step < o.steps:
        # a used row is replaced soon: after every PART rows trained, PART random places of the pool get new data
        ix = torch.randint(N, (o.batch,), device=dev, generator=g); lr = o.lr * min(1, (step + 1) / 1000) * (o.final + (1 - o.final) * .5 * (1 + math.cos(math.pi * step / o.steps)))
        for p in opt.param_groups: p['lr'] = lr
        loss = A.loss_of(net, pool[ix], 0.); opt.zero_grad(set_to_none=True); loss.backward(); opt.step(); step += 1; run += loss.detach(); used += o.batch
        if used >= PART: used -= PART; x = part(); pool[torch.randint(N, (len(x),), device=dev, generator=g)] = x
        if step % 10 == 0:
            with torch.no_grad(): net.ft.clamp_(-1.98, 1.98); net.w1.clamp_(-A.W1MAX, A.W1MAX); torch._foreach_lerp_([ema[k] for k in ema], list(net.state_dict().values()), .01)
        if step % 1000 == 0: print(f'step {step} loss {run.item() / 1000:.6f} lr {lr:.2e} {(step - s0) * o.batch / (time.time() - t0) / 1e3:.0f} kpos/s passes {[s.passes for s, _ in src]}', flush=True); run.zero_()
        if step % o.every == 0 or step == o.steps:
            torch.save(dict(model=net.state_dict(), opt=opt.state_dict(), ema=ema, hidden=o.hidden, step=step), str(ck) + '.tmp'); os.replace(str(ck) + '.tmp', ck); m = A.Net(o.hidden).to(dev); m.load_state_dict(ema)
            with torch.no_grad(): r = {k: round(sum(A.loss_of(m, v[j:j + 65536], 0.).item() * len(v[j:j + 65536]) for j in range(0, len(v), 65536)) / len(v), 6) for k, v in val.items()}
            print(f'step {step} val {json.dumps(r)}', flush=True); torch.save(dict(model=ema, hidden=o.hidden, step=step), out / 'ema.pt'); A.export(m, out / 'latest.bnn')
    print('finished', flush=True)


if __name__ == '__main__': main()
