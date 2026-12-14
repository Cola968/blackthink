#!/usr/bin/env python3
"""N6 evaluation-calibration study: H512-25M vs N5.1 (C_R2) on training-independent development positions.

Positions: rows from campaign chunks that are NOT part of the 25M pack (never trained/validated on), additionally
filtered against every pack train/validation identity key and the frozen holdout exclusion keys, uniformly sampled
(seeded). Each row carries the teacher label (score_cp, stm POV) and the game result (stm POV), so both nets can be
compared with each other, with the teacher search label and with real outcomes. Both nets are run through the SAME
production engine binary via UCI (`eval` = static eval; `go nodes N` on a subset = search score).
Castling/ep/halfmove are not stored in BTDATA1; FENs use '-' for both nets alike (the comparison stays paired).
Read-only analysis. Nothing is trained, rescaled or deployed. Output: JSON + Markdown report.
"""
import argparse, json, math, re, subprocess, sys, time, hashlib
from pathlib import Path
import numpy as np

SYM = 'PNBRQKpnbrqk'
M = np.uint64

def h64(a):
    a = np.ascontiguousarray(a); w = a[:, :24].copy().view('<u8').reshape(-1, 3)
    with np.errstate(over='ignore'):
        x = w[:, 0] * M(0x9E3779B97F4A7C15) ^ (w[:, 1] * M(0xC2B2AE3D27D4EB4F)) ^ (w[:, 2] * M(0x165667B19E3779F9)) ^ (a[:, 27].astype(np.uint64) * M(0xFF51AFD7ED558CCD))
        x ^= x >> M(29); x *= M(0xBF58476D1CE4E5B9); x ^= x >> M(32)
    return x

def fen(r):
    occ = int.from_bytes(bytes(r[:8]), 'little'); nib = bytes(r[8:24]); sq = [i for i in range(64) if occ >> i & 1]
    board = {}
    for q, s in enumerate(sq):
        code = (nib[q // 2] >> (4 * (q % 2))) & 15; board[s] = SYM[code % 6 + (6 if code >= 6 else 0)]
    rows = []
    for rk in range(7, -1, -1):
        e = 0; s = ''
        for f in range(8):
            p = board.get(rk * 8 + f)
            if p is None: e += 1
            else: s += (str(e) if e else '') + p; e = 0
        rows.append(s + (str(e) if e else ''))
    return '/'.join(rows) + (' w' if r[27] == 0 else ' b') + ' - - 0 1'

class Eng:
    def __init__(self, exe, net, hash_mb=64):
        self.p = subprocess.Popen([exe], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1, creationflags=0x4000)
        self.send('uci'); self.wait('uciok'); self.send(f'setoption name EvalFile value {net}'); self.send(f'setoption name Hash value {hash_mb}')
        self.send('setoption name Threads value 1'); self.send('isready'); self.wait('readyok')
    def send(self, s): self.p.stdin.write(s + '\n'); self.p.stdin.flush()
    def wait(self, tok):
        out = []
        for l in self.p.stdout:
            out.append(l.rstrip())
            if l.startswith(tok) or (tok == 'bestmove' and l.startswith('bestmove')): return out
    def static(self, f):
        self.send('position fen ' + f); self.send('eval'); self.send('isready'); o = self.wait('readyok'); mode = ''
        for l in o:
            m = re.search(r'info string eval (-?\d+) \(side to move, ([^)]*)\)', l)
            if m: return int(m.group(1)), m.group(2)
        return None, ''
    def search(self, f, nodes):
        self.send('ucinewgame'); self.send('position fen ' + f); self.send(f'go nodes {nodes}'); o = self.wait('bestmove'); sc = None
        for l in o:
            m = re.search(r' score (cp|mate) (-?\d+)', l)
            if m: sc = (int(m.group(2)) if m.group(1) == 'cp' else (30000 if int(m.group(2)) > 0 else -30000))
        return sc
    def close(self): self.send('quit'); self.p.wait(timeout=10)

def q(a): return {k: float(np.percentile(a, p)) for k, p in (('p1', 1), ('p5', 5), ('p25', 25), ('p50', 50), ('p75', 75), ('p95', 95), ('p99', 99))}
def sig(x, k): return 1 / (1 + np.exp(-np.asarray(x, float) / k))
def fitk(e, res):
    ks = np.arange(100, 901, 10); b = [float(np.mean((sig(e, k) - res) ** 2)) for k in ks]; i = int(np.argmin(b)); return int(ks[i]), b[i]
def slope(x, y):
    x = np.asarray(x, float); y = np.asarray(y, float); return float((x * y).sum() / (x * x).sum()), float(np.corrcoef(x, y)[0, 1])
def phase(n): return 'opening(>=26)' if n >= 26 else 'middlegame(17-25)' if n >= 17 else 'late-mg(9-16)' if n >= 9 else 'endgame(<=8)'
def abins(a): return np.digitize(np.abs(a), [50, 150, 300, 600])
ABN = ['<50', '50-150', '150-300', '300-600', '>=600']

def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for k in ('root', 'pack', 'excl', 'exe', 'net-a', 'net-b', 'out', 'suite-report'): p.add_argument('--' + k, type=Path, required=(k != 'suite-report'))
    p.add_argument('--n', type=int, default=12000); p.add_argument('--search-n', type=int, default=2000); p.add_argument('--nodes', type=int, default=5000); p.add_argument('--seed', type=int, default=20261214)
    a = p.parse_args()
    t0 = time.time(); man = json.loads((a.pack / 'manifest.json').read_text()); used = {s['index'] for s in man['sources']}
    pk = np.concatenate([h64(np.fromfile(f, dtype='u1').reshape(-1, 32)) for f in sorted(a.pack.glob('*.btd'))]); pk.sort()
    ex = np.frombuffer(bytes.fromhex(re.sub(r'\s+', '', a.excl.read_text())), dtype='u1').reshape(-1, 25)
    exr = np.zeros((len(ex), 32), 'u1'); exr[:, :24] = ex[:, :24]; exr[:, 27] = ex[:, 24]; exk = np.sort(h64(exr))
    free = [d for d in sorted(a.root.glob('chunk-*')) if int(d.name.split('-')[1]) not in used and (d / 'block-0' / 'train.btd').is_file()]
    rng = np.random.default_rng(a.seed); rows = []
    for d in free: rows.append(np.fromfile(d / 'block-0' / 'train.btd', dtype='u1').reshape(-1, 32))
    R = np.concatenate(rows); n_pool = len(R); k = h64(R)
    def has(sorted_k, x): i = np.searchsorted(sorted_k, x); return (i < len(sorted_k)) & (sorted_k[np.minimum(i, len(sorted_k) - 1)] == x)
    keep = ~has(pk, k) & ~has(exk, k); R = R[keep]; k = k[keep]
    _, first = np.unique(k, return_index=True); R = R[np.sort(first)]
    R = R[rng.permutation(len(R))[:a.n]]
    score = R[:, 24:26].copy().view('<i2').ravel().astype(int); wdl = R[:, 26].astype(float) / 2
    pcs = np.array([bin(int.from_bytes(bytes(r[:8]), 'little')).count('1') for r in R]); fens = [fen(r) for r in R]
    ea, eb = Eng(str(a.exe), str(a.net_a)), Eng(str(a.exe), str(a.net_b))   # a = N5.1 baseline, b = H512-25M
    A = np.zeros(len(R), int); B = np.zeros(len(R), int); modes = set()
    for i, f in enumerate(fens):
        A[i], m1 = ea.static(f); B[i], m2 = eb.static(f); modes |= {m1, m2}
    sub = rng.permutation(len(R))[:a.search_n]; SA = np.array([ea.search(fens[i], a.nodes) for i in sub], float); SB = np.array([eb.search(fens[i], a.nodes) for i in sub], float)
    ok = (np.abs(SA) < 20000) & (np.abs(SB) < 20000); ea.close(); eb.close()
    rep = dict(positions=len(R), pool_rows=n_pool, pool_chunks=len(free), pack_sha=hashlib.sha256((a.pack / 'manifest.json').read_bytes()).hexdigest(), eval_modes=sorted(modes), seed=a.seed)
    rep['static'] = {n: dict(mean=float(x.mean()), std=float(x.std()), mean_abs=float(np.abs(x).mean()), **q(x)) for n, x in (('N5.1', A), ('H512-25M', B), ('teacher_label', score))}
    d = B - A; rep['diff_H512_minus_N51'] = dict(mean=float(d.mean()), std=float(d.std()), mean_abs=float(np.abs(d).mean()), **q(d))
    rep['slope_corr'] = {'H512_vs_N51': slope(A, B), 'H512_vs_label': slope(score, B), 'N51_vs_label': slope(score, A)}
    rep['fit_scale_vs_outcome'] = {n: dict(zip(('k_cp', 'brier'), fitk(x, wdl))) for n, x in (('N5.1', A), ('H512-25M', B), ('teacher_label', score))}
    rep['brier_at_k400'] = {n: float(np.mean((sig(x, 400) - wdl) ** 2)) for n, x in (('N5.1', A), ('H512-25M', B), ('teacher_label', score))}
    ph = np.array([phase(x) for x in pcs]); rep['by_phase'] = {}
    for g in sorted(set(ph)):
        m = ph == g; rep['by_phase'][g] = dict(n=int(m.sum()), mean_abs_N51=float(np.abs(A[m]).mean()), mean_abs_H512=float(np.abs(B[m]).mean()), diff_mean=float(d[m].mean()), diff_mean_abs=float(np.abs(d[m]).mean()),
            slope_H512_vs_N51=slope(A[m], B[m])[0], k_N51=fitk(A[m], wdl[m])[0], k_H512=fitk(B[m], wdl[m])[0], k_label=fitk(score[m], wdl[m])[0])
    ab = abins(score); rep['by_abs_label'] = {}
    for i, nme in enumerate(ABN):
        m = ab == i
        if m.sum() > 30: rep['by_abs_label'][nme] = dict(n=int(m.sum()), mean_abs_N51=float(np.abs(A[m]).mean()), mean_abs_H512=float(np.abs(B[m]).mean()), mean_abs_label=float(np.abs(score[m]).mean()), diff_mean_abs=float(np.abs(d[m]).mean()), slope_H512_vs_N51=slope(A[m], B[m])[0])
    rep['sign_disagreement_beyond_100cp'] = float(np.mean((np.sign(A) != np.sign(B)) & (np.abs(A) > 100) & (np.abs(B) > 100)))
    rep['margin_exceed_share'] = {str(mg): dict(N51=float(np.mean(np.abs(A) > mg)), H512=float(np.mean(np.abs(B) > mg))) for mg in (80, 160, 240, 400, 800)}
    rep['search_%dnodes' % a.nodes] = dict(n=int(ok.sum()), N51_mean_abs=float(np.abs(SA[ok]).mean()), H512_mean_abs=float(np.abs(SB[ok]).mean()), diff_mean=float((SB - SA)[ok].mean()), diff_std=float((SB - SA)[ok].std()), diff_mean_abs=float(np.abs(SB - SA)[ok].mean()), slope_H512_vs_N51=slope(SA[ok], SB[ok]),
        static_vs_search_gap_mean_abs=dict(N51=float(np.abs(A[sub][ok] - SA[ok]).mean()), H512=float(np.abs(B[sub][ok] - SB[ok]).mean())))
    if a.suite_report and a.suite_report.is_file():          # DIAGNOSTIC ONLY: where the new gross misses are, never used for fitting
        sr = json.loads(a.suite_report.read_text()); out = {}
        for bud, blk in sr['results'].items():
            rws = blk['rows']; cats = {}
            for r in rws:
                c = cats.setdefault(r['category'], dict(n=0, base_gross=0, cand_gross=0)); c['n'] += 1; c['base_gross'] += bool(r['A']['gross']); c['cand_gross'] += bool(r['A0']['gross'])
            ea2, eb2 = Eng(str(a.exe), str(a.net_a)), Eng(str(a.exe), str(a.net_b)); st = []
            for r in rws: st.append((ea2.static(r['fen'])[0], eb2.static(r['fen'])[0], r['judge_best_cp'], bool(r['A0']['gross']), bool(r['A']['gross'])))
            ea2.close(); eb2.close(); s = np.array(st, float)
            g = s[:, 3] == 1; out[bud] = dict(by_category=cats, rows=len(rws), static_minus_judge_mean=dict(N51_all=float((s[:, 0] - s[:, 2]).mean()), H512_all=float((s[:, 1] - s[:, 2]).mean()), H512_on_cand_gross=float((s[g, 1] - s[g, 2]).mean()) if g.any() else None, N51_on_cand_gross=float((s[g, 0] - s[g, 2]).mean()) if g.any() else None),
                static_diff_H512_minus_N51_on_cand_gross_mean=float((s[g, 1] - s[g, 0]).mean()) if g.any() else None, static_diff_all_mean_abs=float(np.abs(s[:, 1] - s[:, 0]).mean()), n_cand_gross=int(g.sum()))
            break
        rep['suite_diagnostic_dev504_first_budget'] = out
    rep['seconds'] = time.time() - t0
    a.out.parent.mkdir(parents=True, exist_ok=True); a.out.write_text(json.dumps(rep, indent=1)); print(json.dumps({k: rep[k] for k in ('positions', 'pool_rows', 'eval_modes', 'slope_corr', 'fit_scale_vs_outcome', 'brier_at_k400')}, indent=1))

if __name__ == '__main__': main()
