#!/usr/bin/env python3
"""Teacher XL pilots: nets that never have to play. Own data only, random start, float weights (nothing is exported to the engine).
  python xl.py train KIND OUT --pack DIR --exam FILE.. [--steps 12000] [--lam 0] [--seed 1]     python xl.py exam OUT.json FILE.. -- CKPT..  (several checkpoints: also their mean)
KIND  ctl768 = structure of the playing net thr12 | w1024 w1536 w2048 = wider | deep768 = larger, residual head | atk768 = attack inputs by both squares, full width
      graph = pieces are nodes, attacks are edges, message passing | tform = pieces are tokens, attention that sees attacks and square distances
exam: mean squared error against the search score, share of errors > 0.25 expected points, log loss against the game result (rows with a valid result), intervals from blocks of neighbouring rows"""
import argparse, json, math, os, sys, time
os.environ['THR'] = '2'
from pathlib import Path
import numpy as np, torch, torch.nn as nn, torch.nn.functional as F
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import train_a4 as A, train_thr as T
DEV = 'cuda' if torch.cuda.is_available() else 'cpu'; KINDS = 'ctl768 w1024 w1536 w2048 deep768 atk768 graph tform'.split()


def target(r):
    sc = r[:, 24].long() | (r[:, 25].long() << 8); sc = torch.where(sc >= 32768, sc - 65536, sc).float(); return torch.sigmoid(sc / A.SCALE), A.R.points(r).float() / 2, A.known(r)


class Wide(nn.Module):
    def __init__(s, H, tw=192, both=False, deep=False):
        super().__init__(); s.H, s.tw, s.both, s.deep = H, tw, both, deep; L = 64 if deep else 16; s.L = L
        s.ft = nn.Parameter(torch.randn(A.NF * A.KB, H) * .02); s.fac = nn.Parameter(torch.randn(A.NF, H) * .06); s.b0 = nn.Parameter(torch.full((H,), .3)); s.thr = nn.Parameter(torch.zeros(T.NT * (2 if both else 1), tw))
        s.l1 = nn.Linear(H, A.B * L); nn.init.normal_(s.l1.weight, std=1.5 / math.sqrt(H)); nn.init.constant_(s.l1.bias, .1)
        if deep: s.inp = nn.Linear(2 * L, 128); s.blk = nn.ModuleList(nn.Sequential(nn.LayerNorm(128), nn.Linear(128, 256), nn.GELU(), nn.Linear(256, 128)) for _ in range(3)); s.out = nn.Linear(128, A.B)
        else: s.w2 = nn.Parameter(torch.randn(A.B, 32, 32) / math.sqrt(32)); s.b2 = nn.Parameter(torch.full((A.B, 32), .2)); s.w3 = nn.Parameter(torch.randn(A.B, 32) / math.sqrt(32)); s.b3 = nn.Parameter(torch.zeros(A.B))
    def forward(s, r):
        fs, fn, off, b, ts, tn, toff, _, _ = T.decode(r); w = s.ft + s.fac.repeat(A.KB, 1); h = s.H // 2; n = torch.arange(len(b), device=r.device)
        def side(f, t):
            a = F.embedding_bag(f, w, off, mode='sum') + s.b0
            for x in t[:2 if s.both else 1]: a = a + F.pad(F.embedding_bag(x, s.thr, toff, mode='sum'), (0, s.H - s.tw))
            a = a.clamp(0, 1); return a[:, :h] * a[:, h:]
        x = torch.cat([side(fs, ts), side(fn, tn)], 1); s.act = x.mean(); y = s.l1(x).view(-1, A.B, s.L)[n, b]; a = torch.cat([y.clamp(0, 1), (y * y).clamp(max=1)], 1)
        if s.deep:
            z = s.inp(a)
            for m in s.blk: z = z + m(z)
            return s.out(z)[n, b]
        z = (torch.einsum('ni,nij->nj', a, s.w2[b]) + s.b2[b]).clamp(0, 1) ** 2; return (z * s.w3[b]).sum(1) + s.b3[b]


def pieces(r):
    """pieces of all positions seen by the side to move (board turned, mirrored by its king) and the attack edges between them"""
    N, d = len(r), r.device; bits = ((r[:, :8].unsqueeze(-1) >> A.SH.to(d)) & 1).reshape(N, 64).bool(); row, sq = bits.nonzero(as_tuple=True); cnt = bits.sum(1); off = torch.cumsum(cnt, 0) - cnt
    k = torch.arange(len(row), device=d) - off[row]; nib = r[:, 8:24][row, k >> 1].long(); code = torch.where((k & 1) == 1, nib >> 4, nib & 15); stm = r[:, 27].long()
    g, a, s, v, t = T.attacks(row, sq, code, N); at = torch.full((N, 64), -1, dtype=torch.long, device=d); at[row, sq] = torch.arange(len(row), device=d)
    q = stm[row]; rel = (code // 6 != q).long() * 6 + code % 6; king = torch.zeros(N, dtype=torch.long, device=d); m = rel == 5; king[row[m]] = sq[m]; flip = 56 * stm ^ 7 * ((king & 7) >= 4).long()
    ra = (a // 6 != stm[g]).long() * 6 + a % 6; rv = (v // 6 != stm[g]).long() * 6 + v % 6
    return N, row, k, rel, sq ^ flip[row], at[g, s], at[g, t], ra * 12 + rv, (cnt - 1) // 4


class Graph(nn.Module):
    def __init__(s, d=160, L=5):
        super().__init__(); s.d = d; s.emb = nn.Embedding(768, d); s.edge = nn.ModuleList(nn.Embedding(288, d) for _ in range(L)); s.msg = nn.ModuleList(nn.Linear(d, d) for _ in range(L)); s.sum = nn.ModuleList(nn.Linear(d, d) for _ in range(L)); s.n = nn.ModuleList(nn.LayerNorm(d) for _ in range(L))
        s.up = nn.ModuleList(nn.Sequential(nn.LayerNorm(3 * d), nn.Linear(3 * d, 2 * d), nn.GELU(), nn.Linear(2 * d, d)) for _ in range(L)); s.head = nn.Sequential(nn.LayerNorm(2 * d), nn.Linear(2 * d, 256), nn.GELU(), nn.Linear(256, A.B))
    def forward(s, r):
        N, row, _, rel, sq, i, j, e, b = pieces(r); h = s.emb(rel * 64 + sq); src, dst, et = torch.cat([i, j]), torch.cat([j, i]), torch.cat([e, e + 144]); s.act = h.new_zeros(()); own = rel < 6
        for ed, ms, su, nm, up in zip(s.edge, s.msg, s.sum, s.n, s.up):
            x = nm(h); m = torch.zeros_like(h).index_add_(0, dst, (ms(x)[src] * (1 + ed(et))).to(h.dtype)); al = torch.zeros(N, s.d, device=h.device, dtype=h.dtype).index_add_(0, row, su(x).to(h.dtype)) / 8; h = h + up(torch.cat([x, m, al[row]], 1))
        p = torch.zeros(2 * N, s.d, device=h.device, dtype=h.dtype).index_add_(0, row * 2 + own.long(), h) / 8; return s.head(p.view(N, -1))[torch.arange(N, device=h.device), b.clamp(0, 7)]


class Tform(nn.Module):
    def __init__(s, d=160, L=4, hd=5):
        super().__init__(); s.d, s.hd = d, hd; s.emb = nn.Embedding(768, d); s.at = nn.ModuleList(nn.Embedding(289, hd, padding_idx=288) for _ in range(L)); s.rel = nn.ModuleList(nn.Embedding(225, hd) for _ in range(L)); s.qkv = nn.ModuleList(nn.Linear(d, 3 * d) for _ in range(L)); s.o = nn.ModuleList(nn.Linear(d, d) for _ in range(L))
        s.n1 = nn.ModuleList(nn.LayerNorm(d) for _ in range(L)); s.n2 = nn.ModuleList(nn.LayerNorm(d) for _ in range(L)); s.ff = nn.ModuleList(nn.Sequential(nn.Linear(d, 3 * d), nn.GELU(), nn.Linear(3 * d, d)) for _ in range(L)); s.head = nn.Sequential(nn.LayerNorm(2 * d), nn.Linear(2 * d, 256), nn.GELU(), nn.Linear(256, A.B))
        for m in list(s.at) + list(s.rel): nn.init.zeros_(m.weight)
    def forward(s, r):
        N, row, k, rel, sq, i, j, e, b = pieces(r); d = r.device; s.act = torch.zeros((), device=d); M = int(k.max()) + 1; x = torch.zeros(N, M, s.d, device=d); x[row, k] = s.emb(rel * 64 + sq); on = torch.zeros(N, M, dtype=torch.bool, device=d); on[row, k] = True; S = torch.zeros(N, M, dtype=torch.long, device=d); S[row, k] = sq; own = torch.zeros(N, M, device=d); own[row, k] = (rel < 6).float()
        f, y = S & 7, S >> 3; dist = (f[:, :, None] - f[:, None] + 7) * 15 + y[:, :, None] - y[:, None] + 7; E1 = torch.full((N, M, M), 288, device=d); E2 = E1.clone(); E1[row[i], k[i], k[j]] = e; E2[row[i], k[j], k[i]] = e + 144; no = ~on[:, None, None, :]
        for at, rl, qkv, o, n1, n2, ff in zip(s.at, s.rel, s.qkv, s.o, s.n1, s.n2, s.ff):
            bias = (at(E1) + at(E2) + rl(dist)).permute(0, 3, 1, 2); bias = bias.masked_fill(no, -1e4); q, kk, v = qkv(n1(x)).view(N, M, 3, s.hd, -1).permute(2, 0, 3, 1, 4); x = x + o(F.scaled_dot_product_attention(q, kk, v, attn_mask=bias.to(q.dtype)).transpose(1, 2).reshape(N, M, s.d)); x = x + ff(n2(x))
        w = torch.stack([own, on.float() - own], 1); p = (w @ x.float()) / 8; return s.head(p.view(N, -1))[torch.arange(N, device=d), b.clamp(0, 7)]


def make(kind, seed=1):
    torch.manual_seed(seed); return dict(ctl768=lambda: Wide(768), w1024=lambda: Wide(1024), w1536=lambda: Wide(1536), w2048=lambda: Wide(2048), deep768=lambda: Wide(768, deep=True), atk768=lambda: Wide(768, 768, True), graph=Graph, tform=Tform)[kind]()


def run(net, r):
    with torch.autocast(DEV, torch.bfloat16, enabled=isinstance(net, (Graph, Tform))): y = net(r)
    return y.float()


def valued(f):
    """raw generator files of weak-class games (w), search-tree (t) and decided (d) positions were written before the generator marked unknown results itself"""
    return not any(k in Path(f).stem for k in ('-w-', '-t-', '-d-'))


def score(p, r, res=True):
    """p = expected points of a teacher, r = rows, res = the rows have usable game results"""
    t, w, ok = target(r); ok = ok & res; e = (p - t).cpu().numpy(); q = p.clamp(1e-4, 1 - 1e-4); ll = -(w * q.log() + (1 - w) * (1 - q).log()); ok = ok.cpu().numpy(); ll = ll.cpu().numpy(); rng = np.random.default_rng(5); K = np.array_split(np.arange(len(e)), min(400, len(e)))
    def ci(x, m):
        """mean with a 95 % interval over blocks of neighbouring rows (rows of one game are neighbours); resamples without any valid row are left out, no interval below 10 blocks with valid rows"""
        s = np.array([(x[k] * m[k]).sum() for k in K]); c = np.array([m[k].sum() for k in K]); v = [float(s.sum() / c.sum())]
        if (c > 0).sum() < 10: return [round(v[0], 6), None, None]
        z = rng.integers(0, len(K), (1000, len(K))); n = c[z].sum(1); b = (s[z].sum(1)[n > 0]) / n[n > 0]; return [round(float(q), 6) for q in (*v, *np.quantile(b, [.025, .975]))]
    one = np.ones(len(e)); mixed = r[:, 26].cpu().numpy() <= 2   # rows older than bt_gen12: real and adjudicated results cannot be told apart
    return dict(rows=len(e), mse=ci(e * e, one), tail=ci((abs(e) > .25) * 1., one), results=int(ok.sum()), results_maybe_adjudicated=int((ok & mixed).sum()), logloss_information_only=ci(ll, ok * 1.) if ok.sum() else None)


def rows(f, cap=400_000):
    a = np.fromfile(f, np.uint8); a = a[:len(a) // 32 * 32].reshape(-1, 32); return torch.from_numpy(a[:cap].copy()).to(DEV)


@torch.no_grad()
def predict(net, r, bs=8192): net.eval(); return torch.cat([torch.sigmoid(run(net, r[i:i + bs])) for i in range(0, len(r), bs)])


def waiting():
    """another GPU job that sorts before the teacher chain (G4 and everything else named below 7) is waiting"""
    return any(f.name < '7' for f in (Path(__file__).resolve().parents[1] / 'queue/gpu').glob('*.json'))


def train(o):
    A.R.require(o.lam); out = Path(o.out); out.mkdir(parents=True, exist_ok=True); torch.backends.cuda.matmul.allow_tf32 = True; torch.set_num_threads(1); tr = sorted(Path(o.pack).glob('t*.btd')); assert tr
    data = torch.empty((sum(f.stat().st_size // 32 for f in tr), 32), dtype=torch.uint8, device=DEV); i = 0
    for f in tr: x = rows(f, None); data[i:i + len(x)] = x; i += len(x)
    n = len(data); net = make(o.kind, o.seed).to(DEV); opt = torch.optim.AdamW(net.parameters(), lr=o.lr, weight_decay=0., fused=DEV == 'cuda'); ema = {k: v.detach().clone() for k, v in net.state_dict().items()}; step = 0; ck = out / 'checkpoint.pt'; used = 0.
    if ck.exists(): c = torch.load(ck, map_location=DEV, weights_only=True); net.load_state_dict(c['model']); opt.load_state_dict(c['opt']); ema, step, used = c['ema'], c['step'], c['used']; print('resumed at', step, flush=True)
    print(o.kind, sum(p.numel() for p in net.parameters()), 'weights,', n, 'rows,', vars(o), flush=True); per = n // o.batch; pe = -1; t0 = time.time() - used; tot = torch.zeros((), device=DEV)
    while step < o.steps:
        e, k = divmod(step, per)
        if e != pe: perm = torch.randperm(n, device=DEV, generator=torch.Generator(DEV).manual_seed(o.seed * 1000 + e), dtype=torch.int32); pe = e
        lr = o.lr * min(1, (step + 1) / 1000) * (.005 + .995 * .5 * (1 + math.cos(math.pi * step / o.steps)))
        for g in opt.param_groups: g['lr'] = lr
        r = data[perm[k * o.batch:(k + 1) * o.batch].long()]; opt.zero_grad(set_to_none=True)
        for q in r.split(o.batch // o.micro):
            t, w, ok = target(q); t = torch.where(ok, t * (1 - o.lam) + w * o.lam, t); l = ((torch.sigmoid(run(net, q)) - t) ** 2).sum() / len(r); (l + o.reg * net.act * len(q) / len(r)).backward(); tot += l.detach()
        nn.utils.clip_grad_norm_(net.parameters(), 1.); opt.step(); step += 1
        if step % 10 == 0:
            with torch.no_grad(): torch._foreach_lerp_(list(ema.values()), list(net.state_dict().values()), .01)
        if step % 500 == 0 or step == o.steps: print(f'step {step} loss {tot.item() / (step % 500 or 500):.6f} {step * o.batch / (time.time() - t0) / 1e3:.0f} kpos/s', flush=True); tot.zero_(); assert math.isfinite(l.item())
        if step % 1000 == 0 or step == o.steps: torch.save(dict(model=net.state_dict(), opt=opt.state_dict(), ema=ema, step=step, used=time.time() - t0), str(ck) + '.tmp'); os.replace(str(ck) + '.tmp', ck)
        if step % 1000 == 0 and step < o.steps and waiting(): print('yield to a job with priority at step', step, flush=True); sys.exit(75)
    tm = time.time() - t0; torch.save(dict(kind=o.kind, model=ema, args=vars(o)), out / 'teacher.pt'); net.load_state_dict(ema); R = dict(kind=o.kind, args=vars(o), weights=sum(p.numel() for p in net.parameters()), train_seconds=round(tm), vram_mb=round(torch.cuda.max_memory_allocated() / 2**20) if DEV == 'cuda' else None, exam={})
    for f in o.exam: r = rows(f); R['exam'][Path(f).stem] = score(predict(net, r), r, valued(f))
    x = data[:min(n, 400_000)]; predict(net, x[:8192]); t1 = time.time(); predict(net, x); R['label_kpos_s'] = round(len(x) / (time.time() - t1) / 1e3, 1); (out / 'result.json').write_text(json.dumps(R, indent=1)); print('RESULT', json.dumps(R), flush=True)


def exam(a):
    i = a.index('--'); out, files, cks = a[0], a[1:i], a[i + 1:]; N = []
    for c in cks: d = torch.load(c, map_location=DEV, weights_only=True); m = make(d['kind']).to(DEV); m.load_state_dict(d['model']); N.append((Path(c).parent.name, m))
    R = {}
    for f in files:
        r = rows(f); P = {k: predict(m, r) for k, m in N}; R[Path(f).stem] = {k: score(p, r, valued(f)) for k, p in P.items()}
        if len(P) > 1: R[Path(f).stem]['mean'] = score(sum(P.values()) / len(P), r, valued(f))
        R[Path(f).stem]['search'] = score(target(r)[0], r, valued(f))
    Path(out).write_text(json.dumps(R, indent=1)); print(json.dumps(R))


def selftest(f):
    """every kind: the value must not depend on the other rows of the batch, nor on turning the board together with the colours; a few steps must lower the loss"""
    r = rows(f, None); r = r[torch.randperm(len(r))[:256]]; import chess
    def turned(q):
        o = q.clone()
        for a, b in zip(q, o):
            occ = int.from_bytes(bytes(a[:8].tolist()), 'little'); s = list(chess.scan_forward(occ)); c = [int(a[8 + j // 2]) >> 4 * (j % 2) & 15 for j in range(len(s))]; z = sorted((x ^ 56, (y + 6) % 12) for x, y in zip(s, c)); b[:8] = torch.tensor(list(sum(1 << x for x, _ in z).to_bytes(8, 'little')), dtype=torch.uint8); b[8:24] = 0
            for j, (_, y) in enumerate(z): b[8 + j // 2] |= y << 4 * (j % 2)
            b[27] = 1 - a[27]
        return o
    v = turned(r)
    for k in KINDS:
        m = make(k).to(DEV)
        if hasattr(m, 'thr'): nn.init.normal_(m.thr, std=.01)
        with torch.no_grad(): a = m(r); b = torch.cat([m(r[:100]), m(r[100:])]); c = m(v)
        opt = torch.optim.AdamW(m.parameters(), 1e-3); L = []; t0 = time.time()
        for _ in range(25): l = ((torch.sigmoid(run(m, r)) - target(r)[0]) ** 2).mean(); opt.zero_grad(); l.backward(); opt.step(); L.append(l.item())
        g = [n for n, p in m.named_parameters() if p.grad is None]; print(f'{k:8s} {sum(p.numel() for p in m.parameters()) / 1e6:6.1f} M  batch {(a - b).abs().max():.1e}  turned {(a - c).abs().max():.1e}  loss {L[0]:.4f} -> {L[-1]:.4f}  {(time.time() - t0) / 25:.2f} s/step  no gradient {g}', flush=True); assert (a - b).abs().max() < 1e-3 and (a - c).abs().max() < 1e-3 and L[-1] < L[0] * .8 and not g


if __name__ == '__main__':
    if sys.argv[1] == 'exam': exam(sys.argv[2:])
    elif sys.argv[1] == 'selftest': selftest(sys.argv[2])
    else:
        p = argparse.ArgumentParser(); a = p.add_argument; a('cmd'); a('kind', choices=KINDS); a('out'); a('--pack', required=True); a('--exam', nargs='+', required=True); a('--steps', type=int, default=12000); a('--batch', type=int, default=16384); a('--micro', type=int, default=1); a('--lr', type=float, default=1e-3); a('--reg', type=float, default=0.); a('--lam', type=float, default=0.); a('--seed', type=int, default=1); train(p.parse_args())
