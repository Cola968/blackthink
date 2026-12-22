#!/usr/bin/env python3
"""CI robustness for the Mirror AVG3 calibration: (a) bootstrap of opening pairs per opponent (as reported), (b) cluster bootstrap over the
OPENING itself (first 8 plies; one opening is shared by several opponents), each without and with reference uncertainty, and (c) with a common
(fully correlated) reference error. No engine runs."""
import io, sys
from pathlib import Path
import numpy as np, chess.pgn
W = Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work'); R = W / 'gen2-run'; sys.path.insert(0, str(W / 'bt-nr/tools'))
import n6_calib_eval as ce
D = R / 'calib-mirror-20261221'; G = ce.load([D]); es = [e for e in ce.REF if e in G]; rng = np.random.default_rng(1); B = 4000
def key(e):
    out = {}
    for line in (D / f'{e}.state.jsonl').read_text().splitlines():
        r = ce.json.loads(line); g = chess.pgn.read_game(io.StringIO(r['pgn'][0]))
        out[r['idx']] = ' '.join(m.uci() for m, _ in zip(g.mainline_moves(), range(8)))
    return out
K = {e: key(e) for e in es}; ops = sorted({v for k in K.values() for v in k.values()}); oi = {o: i for i, o in enumerate(ops)}
S = np.zeros((len(es), len(ops))); N = np.zeros_like(S)
for j, e in enumerate(es):
    for p in G[e]: i = oi[K[e][p['idx']]]; S[j, i] += sum(p['pts']); N[j, i] += 2
refs = np.array([ce.REF[e][0] for e in es], float); sd = np.array([ce.REF[e][1] / 1.96 for e in es])
pa = [np.array([sum(p['pts']) for p in G[e]]) for e in es]; ns = [2 * len(x) for x in pa]
def ci(x): return f'{np.percentile(x, 2.5):.1f} .. {np.percentile(x, 97.5):.1f} (sd {np.std(x):.2f})'
res = {k: [] for k in ('pair', 'pair+ref', 'opening', 'opening+ref', 'opening+common-ref')}
for _ in range(B):
    s1 = [x[rng.integers(0, len(x), len(x))].sum() for x in pa]
    w = np.bincount(rng.integers(0, len(ops), len(ops)), minlength=len(ops)); s2 = S @ w; n2 = N @ w
    rr = refs + rng.normal(0, sd); rc = refs + rng.normal(0, 1) * sd
    res['pair'].append(ce.solve(s1, ns, refs)); res['pair+ref'].append(ce.solve(s1, ns, rr))
    res['opening'].append(ce.solve(s2, n2, refs)); res['opening+ref'].append(ce.solve(s2, n2, rr)); res['opening+common-ref'].append(ce.solve(s2, n2, rc))
print('openings', len(ops), 'opponents', len(es), 'point', f'{ce.solve([x.sum() for x in pa], ns, refs):.1f}')
for k, v in res.items(): print(f'{k:20s} {ci(v)}')
