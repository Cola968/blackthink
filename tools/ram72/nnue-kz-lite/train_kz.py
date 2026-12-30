#!/usr/bin/env python3
"""Research prototype BTK1 trainer (own independently cleared data only): mirrored king-bucket feature transformer with a shared (factorised) part, pairwise products,
8 output buckets of 16 -> 32 -> 1. Exports the engine file "BTK1". Resumable (checkpoint.pt).
usage: train_a4.py --pack DIR --out DIR --hidden 768 --epochs N [--lr 1e-3] [--lam 0.0] [--init ckpt] [--export-only ckpt out.bnn]"""
import argparse, hashlib, json, math, os, struct, sys, time
from pathlib import Path
import numpy as np, torch
import torch.nn.functional as F
NF, KB, B, L1, L2, SCALE = 768, 8, 8, 16, 32, 400.0
W1MAX = 63 / 64   # two u8*i8 pair sums then fit into int16 (faster inference)


class Net(torch.nn.Module):
    def __init__(s, H, seed=1):
        super().__init__(); s.H = H; g = torch.Generator().manual_seed(seed); r = lambda *z: torch.randn(*z, generator=g)
        s.ft = torch.nn.Parameter(r(NF * KB, H) * 0.02); s.fac = torch.nn.Parameter(r(NF, H) * 0.06); s.b0 = torch.nn.Parameter(torch.full((H,), 0.3))
        s.w1 = torch.nn.Parameter(r(B, L1, H) * (1.0 / math.sqrt(H)) * 1.5); s.b1 = torch.nn.Parameter(torch.zeros(B, L1) + 0.1)
        s.w2 = torch.nn.Parameter(r(B, 2 * L1, L2) * (1 / math.sqrt(2 * L1))); s.b2 = torch.nn.Parameter(torch.zeros(B, L2) + 0.2)
        s.w3 = torch.nn.Parameter(r(B, L2) * (1 / math.sqrt(L2))); s.b3 = torch.nn.Parameter(torch.zeros(B))
        s.kz = torch.nn.Parameter(torch.zeros(B, 36, L1))

    def weights(s):
        w = (s.ft + s.fac.repeat(KB, 1)).clamp(-1.98, 1.98); q = lambda x, k: x + ((x.detach() * k).round() / k - x.detach())
        return q(w, 255), q(s.b0, 255), q(s.w1.clamp(-W1MAX, W1MAX), 64)

    def forward(s, fs, fn, off, bucket, kz):
        w, b0, w1 = s.weights(); h = s.H // 2
        def side(f):
            a = (F.embedding_bag(f, w, off, mode='sum') + b0).clamp(0, 1); return a[:, :h] * a[:, h:] * (255 * 255 / 512 / 127)
        x = torch.cat([side(fs), side(fn)], 1); s.act = x.mean(); x = x + ((x.detach() * 127 + 1e-4).floor() / 127 - x.detach()); n = torch.arange(len(bucket), device=x.device)
        y = F.linear(x, w1.reshape(B * L1, s.H), s.b1.reshape(-1)).view(-1, B, L1)[n, bucket]
        kw = s.kz.clamp(-2, 2)
        for j in range(4): y = y + kw[bucket, kz[:, j]]
        a = torch.cat([y.clamp(0, 1), (y * y).clamp(max=1)], 1)
        z = (torch.einsum('ni,nij->nj', a, s.w2[bucket]) + s.b2[bucket]).clamp(0, 1) ** 2
        return (z * s.w3[bucket]).sum(1) + s.b3[bucket]


NPM = torch.tensor([0, 3, 3, 5, 9, 0] * 2)
SH = torch.arange(8)

# Board coordinates rank0 bottom, file0 left. No wrapping, no attack multiplicity.
def shift_mask(src, df, dr):
    dst = torch.zeros_like(src)
    rf, rt = max(0, -dr), min(8, 8-dr)
    ff, ft = max(0, -df), min(8, 8-df)
    dst[:, rf+dr:rt+dr, ff+df:ft+df] = src[:, rf:rt, ff:ft]
    return dst

def kz_features(bits, row, sq, col, typ, kings, stm):
    N = len(bits); d = bits.device
    attack = []
    for c in (0, 1):
        maps = []
        for t in (0, 1):
            b = torch.zeros(N, 64, dtype=torch.bool, device=d)
            sel = (col == c) & (typ == t)
            b[row[sel], sq[sel]] = True
            b = b.reshape(N, 8, 8)
            av = torch.zeros_like(b)
            offsets = [(df, 1-2*c) for df in (-1,1)] if t == 0 else [(i,j) for i in (-2,-1,1,2) for j in (-2,-1,1,2) if abs(i*j)==2]
            for df,dr in offsets: av |= shift_mask(b, df, dr)
            maps.append(av.reshape(N,64))
        attack.append(maps)
    coord = torch.arange(64, device=d)
    counts = []
    for c in (0,1):
        k = kings[:, c:c+1]
        df = (coord % 8 - k % 8).abs()
        dr = (coord // 8 - k // 8).abs()
        zone = (torch.maximum(df,dr) == 1) & ~bits
        counts.append(torch.stack([(zone & attack[c^1][t]).sum(1) for t in (0,1)], 1))
    by_color = torch.stack(counts,1)
    n = torch.arange(N,device=d)
    own, other = by_color[n,stm], by_color[n,1-stm]
    return torch.stack([own[:,0],9+own[:,1],18+other[:,0],27+other[:,1]],1)


def decode(r):
    """uint8 (N,32) -> flat feature lists of both sides with offsets, bucket, score, wdl. Same features as BT-A3."""
    d = r.device; N = len(r); bits = (r[:, :8].unsqueeze(-1) >> SH.to(d)) & 1; bits = bits.reshape(N, 64).bool()
    row, sq = bits.nonzero(as_tuple=True); cnt = bits.sum(1); off = torch.cumsum(cnt, 0) - cnt
    k = torch.arange(len(row), device=d) - off[row]; nib = r[:, 8:24][row, k >> 1].long(); code = torch.where((k & 1) == 1, nib >> 4, nib & 15)
    col, typ = code // 6, code % 6; stm = r[:, 27].long()
    kings = torch.zeros(N, 2, dtype=torch.long, device=d); ki = typ == 5; kings[row[ki], col[ki]] = sq[ki]
    def feats(p):
        ko = kings[torch.arange(N, device=d), p] ^ (56 * p); f = ko & 7; mir = f >= 4; fb = torch.where(mir, 7 - f, f); bk = ((ko >> 3) >> 1) * 2 + (fb >> 1)
        return bk[row] * 768 + (col != p[row]).long() * 384 + typ * 64 + (sq ^ (56 * p[row]) ^ (7 * mir[row].long()))
    npm = torch.zeros(N, dtype=torch.long, device=d).index_add_(0, row, NPM.to(d)[code])
    sc = r[:, 24].long() | (r[:, 25].long() << 8); sc = torch.where(sc >= 32768, sc - 65536, sc)
    return feats(stm), feats(1 - stm), off, (npm // 8).clamp(0, 7), sc.float(), r[:, 26].float() / 2, kz_features(bits,row,sq,col,typ,kings,stm)


def loss_of(net, r, lam, pw=2.0):
    fs, fn, off, b, sc, wdl, kz = decode(r); t = torch.sigmoid(sc / SCALE) * (1 - lam) + wdl * lam
    return ((torch.sigmoid(net(fs, fn, off, b, kz)) - t).abs() ).abs().pow(pw).mean()


def export(net, path):
    with torch.no_grad(): w, b0, w1 = [x.double().cpu() for x in net.weights()]
    H = net.H; w1i = (w1 * 64).round().numpy().astype(np.int8)                     # [B][L1][H] -> [B][H/4][L1][4]
    f = lambda x: x.detach().float().cpu().numpy().astype('<f4').tobytes()
    pay = (w * 255).round().numpy().astype('<i2').tobytes() + (b0 * 255).round().numpy().astype('<i2').tobytes() + \
        w1i.reshape(B, L1, H // 4, 4).transpose(0, 2, 1, 3).tobytes() + f(net.b1) + f(net.w2) + f(net.b2) + f(net.w3) + f(net.b3) + f(net.kz.clamp(-2,2))
    Path(path).write_bytes(b'BTK1' + struct.pack('<III', H, L1, L2) + hashlib.sha256(pay).digest() + pay)


def load(files, rng=None):
    out = []
    for p in files:
        a = np.fromfile(p, dtype=np.uint8); out.append(a[:len(a) // 32 * 32].reshape(-1, 32))
    return out


def main():
    ap = argparse.ArgumentParser(); a = ap.add_argument
    a('--cleared-manifest'); a('--pack', nargs='+', default=['pack-all']); a('--out', required=True); a('--hidden', type=int, default=768); a('--epochs', type=int, default=30); a('--batch', type=int, default=16384)
    a('--lr', type=float, default=1e-3); a('--final', type=float, default=0.005); a('--lam', type=float, default=0.0); a('--init'); a('--seed', type=int, default=1); a('--export-only'); a('--max-steps', type=int, default=0); a('--steps', type=int, default=0, help='total steps incl. learning rate schedule, for equal runs on packs of different size'); a('--reg', type=float, default=0.0); a('--pow', type=float, default=2.0); a('--val', nargs='+', help='validation folders (default: those of --pack)')
    o = ap.parse_args(); dev = 'cuda'; out = Path(o.out); torch.backends.cuda.matmul.allow_tf32 = True
    if o.export_only:
        c = torch.load(o.export_only, map_location='cpu', weights_only=True); n = Net(c['hidden']); n.load_state_dict(c['model']); export(n, out); return
    if not o.cleared_manifest: ap.error('training blocked: explicitly cleared manifest required')
    gate = json.loads(Path(o.cleared_manifest).read_text())
    if gate.get('status') != 'CLEARED_OWN_LABELS' or gate.get('own_only') is not True: ap.error('training blocked: clearance status')
    tr = [f for p in o.pack for f in sorted(Path(p).glob('t*.btd'))]; vp = o.val or o.pack; va = [f for p in vp for f in sorted(Path(p).glob('v*.btd'))]
    if not tr or not va: ap.error('missing train/validation')
    def filehash(p):
        with open(p,'rb') as f:
            h=hashlib.sha256()
            for chunk in iter(lambda:f.read(1<<20),b''): h.update(chunk)
            return h.hexdigest()
    got={str(p.resolve()):filehash(p) for p in tr+va}
    if got != gate.get('files_sha256'): ap.error('training blocked: cleared paths/digests differ')
    if any(p.stat().st_size % 32 for p in tr+va): ap.error('bad record length')
    out.mkdir(parents=True, exist_ok=True); torch.set_num_threads(1)
    identity = hashlib.sha256(Path(o.cleared_manifest).read_bytes()).hexdigest()
    stamp = out / 'BTK1-cleared-manifest.sha256'
    if stamp.exists():
        if stamp.read_text().strip() != identity: ap.error('resume clearance identity mismatch')
    else:
        if any(out.iterdir()): ap.error('new empty output directory required')
        stamp.write_text(identity + '\n')
    n = sum(f.stat().st_size // 32 for f in tr); data = torch.empty((n, 32), dtype=torch.uint8, device=dev); i = 0
    for f in tr:
        x = torch.from_numpy(load([f])[0]); data[i:i + len(x)] = x.to(dev); i += len(x)
    val = {(f.stem if len(vp) == 1 else f.parent.name + '/' + f.stem): torch.from_numpy(load([f])[0][::4].copy()).to(dev) for f in va}; assert len(val) == len(va), 'validation files with the same name'
    net = Net(o.hidden, o.seed).to(dev); steps = o.steps or n // o.batch * o.epochs; per = n // o.batch
    if o.init:
        base=torch.load(o.init, map_location=dev, weights_only=True)['model']
        missing, unexpected = net.load_state_dict(base, strict=False)
        if set(missing) != {'kz'} or unexpected: raise ValueError('expected exactly base A4 model without kz')
    opt = torch.optim.AdamW([dict(params=list(net.parameters()))], lr=o.lr, weight_decay=0.0, betas=(0.9, 0.999), fused=True)
    ema = {k: v.detach().clone() for k, v in net.state_dict().items()}; step = 0; ck = out / 'checkpoint.pt'
    if ck.exists():
        c = torch.load(ck, map_location=dev, weights_only=True); net.load_state_dict(c['model']); opt.load_state_dict(c['opt']); ema = c['ema']; step = c['step']; print('resumed at', step, flush=True)
    print(f'{n} positions, {steps} steps, {o}', flush=True); t0, s0, run, pe = time.time(), step, torch.zeros((), device=dev), -1
    def save(p, st): torch.save(dict(model=st, hidden=o.hidden, step=step), str(p) + '.tmp'); os.replace(str(p) + '.tmp', p)
    while step < steps:
        e, k = divmod(step, per)
        if e != pe: perm = torch.randperm(n, device=dev, generator=torch.Generator(dev).manual_seed(o.seed * 1000 + e), dtype=torch.int32 if n < 2**31 else torch.int64); pe = e
        p = step / steps; lr = o.lr * min(1, (step + 1) / 1000) * (o.final + (1 - o.final) * 0.5 * (1 + math.cos(math.pi * p)))
        for g in opt.param_groups: g['lr'] = lr
        loss = loss_of(net, data[perm[k * o.batch:(k + 1) * o.batch].long()], o.lam, o.pow); opt.zero_grad(set_to_none=True); (loss + o.reg * net.act).backward(); opt.step(); step += 1; run += loss.detach()
        if step % 10 == 0:
            with torch.no_grad():
                net.ft.clamp_(-1.98, 1.98); net.w1.clamp_(-W1MAX, W1MAX); net.kz.clamp_(-2,2); torch._foreach_lerp_([ema[k] for k in ema], [v for v in net.state_dict().values()], 0.01)
        if step % 1000 == 0: print(f'step {step} loss {run.item() / 1000:.6f} lr {lr:.2e} {(step - s0) * o.batch / (time.time() - t0) / 1e3:.0f} kpos/s', flush=True); run.zero_()
        if step % 3000 == 0: torch.save(dict(model=net.state_dict(), opt=opt.state_dict(), ema=ema, hidden=o.hidden, step=step), str(ck) + '.tmp'); os.replace(str(ck) + '.tmp', ck)
        if step % per == 0 or step == steps or step == o.max_steps:
            m = Net(o.hidden).to(dev); r = {}
            with torch.no_grad():
                for nm, st in (('raw', net.state_dict()), ('ema', ema)):
                    m.load_state_dict(st)
                    for vk, v in val.items(): r[f'{nm}-{vk}'] = round(sum(loss_of(m, v[j:j + 65536], 0.0).item() * len(v[j:j + 65536]) for j in range(0, len(v), 65536)) / len(v), 6)
            r['mean-act'] = round(m.act.item(), 4); print(f'epoch {step / per:.2f} val {json.dumps(r)}', flush=True); save(out / f'ema-{round(step / per):02d}.pt', ema); m.load_state_dict(ema); export(m, out / 'latest.bnn')
            if step == o.max_steps: return
    print('finished', flush=True)


if __name__ == '__main__': main()
