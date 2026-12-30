#!/usr/bin/env python3
"""BT-A5 experiment: BT-A4 plus attack inputs. Own compact scheme: every attack on an occupied square (enemy = threat, own = protection) is one input
  kind 0: attacker piece x attacked piece x square of the ATTACKED piece   (12*12*64 = 9216)
  kind 1: attacker piece x attacked piece x square of the ATTACKER         (another 9216, with THR=2)
colours relative to the side, board turned and mirrored like the piece inputs; rows are added to the same accumulator. Same arguments as train_a4.py; env THR=1|2."""
import os, struct, hashlib, sys
from pathlib import Path
import numpy as np, torch, torch.nn.functional as F
import train_a4 as A
THR = int(os.environ.get('THR', '1')); TW = int(os.environ.get('THRW', '0')); NT = 9216; TS = int(os.environ.get('THRS', '1')); assert TS in (1, 4); WMAX = (127 if TS == 1 else 60) / 255; TQ = 255 / TS   # THRS=4: steps of 4/255 and |step count| <= 15, eight rows fit an int8 sum
DIR = [(0, 1), (0, -1), (1, 0), (-1, 0), (1, 1), (1, -1), (-1, 1), (-1, -1)]   # four rook directions, four bishop directions


def tables():
    on = lambda f, r: r * 8 + f if 0 <= f < 8 and 0 <= r < 8 else 64
    nxt = torch.tensor([[on(s % 8 + d[0], s // 8 + d[1]) for s in range(64)] for d in DIR]); tab = torch.full((12, 64, 8), 64); ok = torch.zeros(12, 8, dtype=torch.bool)
    KN = [(1, 2), (2, 1), (2, -1), (1, -2), (-1, -2), (-2, -1), (-2, 1), (-1, 2)]
    for c in (0, 1):
        for s in range(64):
            f, r = s % 8, s // 8
            tab[c * 6, s, :2] = torch.tensor([on(f + d, r + (1 if c == 0 else -1)) for d in (-1, 1)]); tab[c * 6 + 1, s] = torch.tensor([on(f + a, r + b) for a, b in KN]); tab[c * 6 + 5, s] = torch.tensor([on(f + a, r + b) for a, b in DIR])
        ok[c * 6 + 2, 4:] = True; ok[c * 6 + 3, :4] = True; ok[c * 6 + 4] = True
    return nxt, tab, ok


TB = None; KIND = os.environ.get('THRM', 'all')   # which attacks are inputs: all | enemy (threats only) | piece (threats, and own knight, bishop, rook, queen protected by anything but the king)


def attacks(row, sq, code, N):
    """all attacks on occupied squares: (position, attacker code, from, victim code, to), ordered by position"""
    global TB; d = row.device
    if TB is None: TB = [x.to(d) for x in tables()]
    nxt, tab, ok = TB; bd = torch.full((N, 65), 12, dtype=torch.long, device=d); bd[row, sq] = code; occ = bd != 12; near = []
    for k in range(8):
        n = nxt[k]; on = occ[:, n]; x = torch.full((N, 65), 64, dtype=torch.long, device=d)
        for _ in range(7): x[:, :64] = torch.where(on, n, x[:, n])
        near.append(x[row, sq])
    slide = ok[code].any(1, keepdim=True); t = torch.where(slide, torch.where(ok[code], torch.stack(near, 1), 64), tab[code, sq]); v = bd[row.unsqueeze(1).expand(-1, 8), t]; i, j = (v != 12).nonzero(as_tuple=True)
    return row[i], code[i], sq[i], v[i, j], t[i, j]


class Net(A.Net):
    def __init__(s, H, seed=1): super().__init__(H, seed); s.thr = torch.nn.Parameter(torch.zeros(NT * THR, TW or H))
    def forward(s, fs, fn, off, bucket, ts, tn, toff):
        w, b0, w1 = s.weights(); h = s.H // 2; tw = s.thr.clamp(-WMAX, WMAX); tw = tw + ((tw.detach() * TQ).round() / TQ - tw.detach())
        def side(f, t):
            a = F.embedding_bag(f, w, off, mode='sum') + b0
            for x in t: a = a + F.pad(F.embedding_bag(x, tw, toff, mode='sum'), (0, s.H - tw.shape[1]))   # THRW: only the first units see attacks
            a = a.clamp(0, 1); return a[:, :h] * a[:, h:] * (255 * 255 / 512 / 127)
        x = torch.cat([side(fs, ts), side(fn, tn)], 1); s.act = x.mean(); x = x + ((x.detach() * 127 + 1e-4).floor() / 127 - x.detach()); n = torch.arange(len(bucket), device=x.device)
        y = F.linear(x, w1.reshape(A.B * A.L1, s.H), s.b1.reshape(-1)).view(-1, A.B, A.L1)[n, bucket]; a = torch.cat([y.clamp(0, 1), (y * y).clamp(max=1)], 1)
        z = (torch.einsum('ni,nij->nj', a, s.w2[bucket]) + s.b2[bucket]).clamp(0, 1) ** 2
        return (z * s.w3[bucket]).sum(1) + s.b3[bucket]


def decode(r):
    d = r.device; N = len(r); fs, fn, off, b, sc, wdl = A.decode(r); bits = ((r[:, :8].unsqueeze(-1) >> A.SH.to(d)) & 1).reshape(N, 64).bool(); row, sq = bits.nonzero(as_tuple=True)
    k = torch.arange(len(row), device=d) - off[row]; nib = r[:, 8:24][row, k >> 1].long(); code = torch.where((k & 1) == 1, nib >> 4, nib & 15); stm = r[:, 27].long()
    kings = torch.zeros(N, 2, dtype=torch.long, device=d); ki = code % 6 == 5; kings[row[ki], code[ki] // 6] = sq[ki]; g, a, s, v, t = attacks(row, sq, code, N)
    if KIND != 'all':
        keep = (a // 6) != (v // 6)
        if KIND == 'piece': keep = keep | ((a % 6 != 5) & (v % 6 != 0) & (v % 6 != 5))
        g, a, s, v, t = [x[keep] for x in (g, a, s, v, t)]
    cnt = torch.bincount(g, minlength=N); toff = torch.cumsum(cnt, 0) - cnt
    def feats(p):
        m = 56 * p ^ (7 * ((kings[torch.arange(N, device=d), p] & 7) >= 4).long()); q = p[g]; rel = lambda c: ((c // 6) != q).long() * 6 + c % 6; base = (rel(a) * 12 + rel(v)) * 64
        return [base + (t ^ m[g])] + ([NT + base + (s ^ m[g])] if THR == 2 else [])
    return fs, fn, off, b, feats(stm), feats(1 - stm), toff, sc, wdl


def loss_of(net, r, lam, pw=2.0):
    *x, sc, wdl = decode(r); t = torch.sigmoid(sc / A.SCALE) * (1 - lam) + wdl * lam; return (torch.sigmoid(net(*x)) - t).abs().pow(pw).mean()


def export(net, path):
    """"BTN5": as BTN4, plus the number of attack inputs; int8 attack rows directly after the accumulator bias"""
    with torch.no_grad(): w, b0, w1 = [x.double().cpu() for x in net.weights()]; tw = (F.pad(net.thr.detach(), (0, net.H - net.thr.shape[1])).double().cpu().clamp(-WMAX, WMAX) * TQ).round().numpy().astype(np.int8)
    H = net.H; w1i = (w1 * 64).round().numpy().astype(np.int8); f = lambda x: x.detach().float().cpu().numpy().astype('<f4').tobytes()
    pay = (w * 255).round().numpy().astype('<i2').tobytes() + (b0 * 255).round().numpy().astype('<i2').tobytes() + tw.tobytes() + w1i.reshape(A.B, A.L1, H // 4, 4).transpose(0, 2, 1, 3).tobytes() + f(net.b1) + f(net.w2) + f(net.b2) + f(net.w3) + f(net.b3)
    Path(path).write_bytes(b'BTN5' + struct.pack('<IIII', H, A.L1, A.L2, len(tw) | (2 << 28 if TS == 4 else 0)) + hashlib.sha256(pay).digest() + pay)


def selftest(pack):
    """attack lists of 400 real records against python-chess"""
    import chess; r = np.fromfile(pack, np.uint8).reshape(-1, 32); r = r[np.random.default_rng(2).choice(len(r), 400, replace=False)]; x = torch.from_numpy(r.copy()); N = len(x)
    bits = ((x[:, :8].unsqueeze(-1) >> A.SH) & 1).reshape(N, 64).bool(); row, sq = bits.nonzero(as_tuple=True); cnt = bits.sum(1); off = torch.cumsum(cnt, 0) - cnt; k = torch.arange(len(row)) - off[row]; nib = x[:, 8:24][row, k >> 1].long(); code = torch.where((k & 1) == 1, nib >> 4, nib & 15)
    got = [set() for _ in range(N)]; tot = 0
    for g, a, s, v, t in zip(*[z.tolist() for z in attacks(row, sq, code, N)]): got[g].add((a, s, v, t)); tot += 1
    for i in range(N):
        b = chess.Board(None); [b.set_piece_at(int(q), chess.Piece(int(c) % 6 + 1, int(c) < 6)) for q, c in zip(sq[row == i], code[row == i])]; pc = lambda q: (0 if b.color_at(q) else 6) + b.piece_type_at(q) - 1
        assert got[i] == {(pc(q), q, pc(z), z) for q in b.piece_map() for z in b.attacks(q) if b.piece_at(z)}, b.fen()
    assert tot == sum(map(len, got)); print('attack lists equal for 400 positions, mean', tot / N)


if __name__ == '__main__':
    if sys.argv[1] == '--selftest': selftest(sys.argv[2]); sys.exit()
    A.Net, A.loss_of, A.export = Net, loss_of, export; A.main()
