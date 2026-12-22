#!/usr/bin/env python3
"""Extra tables for the night calibration Mirror AVG3 (2026-12-21/22). Run AFTER the night games ended.
Main estimate, CIs, per opponent, colours, leave-one-out come from n6_calib_eval.py (same method as A11W); this adds the A11W
comparison (same opponents AND same openings), stability, game length/phase, terminations, notable games. No engine runs."""
import collections, io, subprocess, sys
from pathlib import Path
import numpy as np
import chess, chess.pgn
W = Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work'); R = W / 'gen2-run'; sys.path.insert(0, str(W / 'bt-nr/tools'))
import n6_calib_eval as ce
D = R / 'calib-mirror-20261221'; OUT = D / 'report'; OUT.mkdir(exist_ok=True)
subprocess.run([sys.executable, str(W / 'bt-nr/tools/n6_calib_eval.py'), '--dirs', str(D), '--out', str(OUT)], check=True, stdout=subprocess.DEVNULL)
rng = np.random.default_rng(20261222); md = []
M = ce.load([D]); A = ce.load([R / 'calib-night500', R / 'calib-night-b'])
def games(G):
    """yield (opponent, idx, candidate points, candidate is white, chess.pgn game); reads the PGN text from the state files."""
    for d in G:
        for st in sorted(Path(d).glob('*.state.jsonl')):
            opp = st.name.split('.state')[0]
            for line in st.read_text().splitlines():
                r = ce.json.loads(line)
                for pts, text in zip(r['game_points'], r['pgn']):
                    yield opp, r['idx'], pts, '[White "candidate"]' in text, chess.pgn.read_game(io.StringIO(text))
def head8(d, opp):
    out = {}
    for _, idx, _, white, g in ((x for x in games([d]) if x[0] == opp)):
        out[idx] = ' '.join(m.uci() for m, _ in zip(g.mainline_moves(), range(8)))
    return out
# ---- A11W comparison
common = [e for e in ce.REF if e in M and e in A]
md += ['## A11W comparison (common opponents)', '']
def est(G, es): return ce.solve([sum(sum(p['pts']) for p in G[e]) for e in es], [2 * len(G[e]) for e in es], [ce.REF[e][0] for e in es])
md += [f'Common verified references: {", ".join(common)}. All games of each run: Mirror R = {est(M, common):.1f}, A11W R = {est(A, common):.1f}.', '',
       '| opponent | common openings | openings identical | Mirror score % | A11W score % | diff Elo-equivalent (same openings) |', '|---|---:|---|---:|---:|---:|']
diffs = {}
for e in common:
    hm = head8(D, e); ha = {}
    for d in (R / 'calib-night500', R / 'calib-night-b'): ha.update(head8(d, e))
    pm = {p['idx']: sum(p['pts']) / 2 for p in M[e]}; pa = {p['idx']: sum(p['pts']) / 2 for p in A[e]}; both = sorted(set(pm) & set(pa))
    if not both: continue
    same = sum(hm.get(i) == ha.get(i) for i in both); both = [i for i in both if hm.get(i) == ha.get(i)]
    if not both: md.append(f'| {e} | 0 | none | - | - | - |'); continue
    a = np.array([pm[i] for i in both]); b = np.array([pa[i] for i in both]); diffs[e] = (a, b)
    md.append(f'| {e} | {len(both)} | {same} of {len(set(pm) & set(pa))} | {100*a.mean():.1f} | {100*b.mean():.1f} | {ce.LOGIT(min(max(a.mean(),1e-4),1-1e-4)) - ce.LOGIT(min(max(b.mean(),1e-4),1-1e-4)):+.1f} |')
if diffs:
    es = list(diffs); refs = [ce.REF[e][0] for e in es]; ns = [2 * len(diffs[e][0]) for e in es]
    d0 = ce.solve([diffs[e][0].sum() * 2 for e in es], ns, refs) - ce.solve([diffs[e][1].sum() * 2 for e in es], ns, refs); bs = []
    for _ in range(5000):
        ix = {e: rng.integers(0, len(diffs[e][0]), len(diffs[e][0])) for e in es}
        bs.append(ce.solve([diffs[e][0][ix[e]].sum() * 2 for e in es], ns, refs) - ce.solve([diffs[e][1][ix[e]].sum() * 2 for e in es], ns, refs))
    md += ['', f'**Paired difference Mirror - A11W on {sum(ns)//2} identical opponent/opening pairs: {d0:+.1f} Elo, 95 % CI [{np.percentile(bs,2.5):+.1f}, {np.percentile(bs,97.5):+.1f}]** (different night, same binaries of the references; no shared randomness beyond the opening).', '']
# ---- stability over time (round = idx // 5 for calibration opponents)
md += ['## Stability over time (pairs ordered by rotation round)', '', '| rounds | games | R |', '|---|---:|---:|']
refs_m = [e for e in ce.REF if e in M]; top = max(p['idx'] // 5 for e in refs_m for p in M[e]) + 1
for q in range(4):
    lo, hi = q * top // 4, (q + 1) * top // 4; sub = {e: [p for p in M[e] if lo <= p['idx'] // 5 < hi] for e in refs_m}; es = [e for e in refs_m if sub[e]]
    if es: md.append(f'| {lo+1}-{hi} | {sum(2*len(sub[e]) for e in es)} | {est(sub, es):.1f} |')
# ---- length, phase, terminations, notable games
VAL = {chess.KNIGHT: 3, chess.BISHOP: 3, chess.ROOK: 5, chess.QUEEN: 9}
def npm(b): return sum(v * len(b.pieces(t, c)) for t, v in VAL.items() for c in (True, False))
rows = []
for opp, idx, pts, white, g in games([D]):
    b = g.board(); ply = 0; eg = None
    for mv in g.mainline_moves():
        b.push(mv); ply += 1
        if eg is None and npm(b) <= 13: eg = ply
    kind = 'no endgame' if eg is None else ('queen' if b.queens else 'rook' if b.rooks else 'minor' if (b.knights or b.bishops) else 'pawn')
    rows.append(dict(opp=opp, idx=idx, pts=pts, white=white, ply=ply, eg=eg, kind=kind, term=g.headers.get('Termination', '?'), round=g.headers.get('Round', '?')))
def line(label, rs):
    if not rs: return f'| {label} | 0 | - | - |'
    c = collections.Counter(r['pts'] for r in rs); return f'| {label} | {len(rs)} | {c[1.0]}/{c[0.5]}/{c[0.0]} | {100*sum(r["pts"] for r in rs)/len(rs):.1f} |'
cal = [r for r in rows if r['opp'] != 'gen16-c0']
def table(title, groups): md.extend(['', f'## {title} (calibration games)', '', '| group | games | W/D/L | score % |', '|---|---:|---|---:|'] + [line(k, v) for k, v in groups])
table('Game length (plies)', [(f'{a}-{b}', [r for r in cal if a <= r['ply'] < b]) for a, b in ((0, 60), (60, 100), (100, 140), (140, 200), (200, 2000))])
table('Reached endgame (non-pawn material <= 13 points)', [('no', [r for r in cal if r['eg'] is None]), ('yes', [r for r in cal if r['eg'] is not None])])
table('Endgame type at game end', [(k, [r for r in cal if r['kind'] == k]) for k in ('queen', 'rook', 'minor', 'pawn', 'no endgame')])
md += ['', 'Note: grouping by length/phase is descriptive (selection effects: decisive games end earlier); it is not a causal weakness measurement.', '', '## Terminations per opponent', '', '| opponent | ' + ' | '.join(sorted({r['term'] for r in rows})) + ' |', '|---|' + '---:|' * len({r['term'] for r in rows})]
for o in dict.fromkeys(r['opp'] for r in rows):
    c = collections.Counter(r['term'] for r in rows if r['opp'] == o); md.append(f'| {o} | ' + ' | '.join(str(c[t]) for t in sorted({r['term'] for r in rows})) + ' |')
md += ['', '## Notable games (by opponent rating, then shortness; no engine analysis)', '']
rat = lambda r: ce.REF.get(r['opp'], ce.OUT_OF_BAND.get(r['opp'], (0, 0)))[0]
for title, pt in (('Strongest wins', 1.0), ('Fastest losses', 0.0)):
    sel = [r for r in cal if r['pts'] == pt]; sel.sort(key=(lambda r: (-rat(r), r['ply'])) if pt == 1.0 else (lambda r: (r['ply'], rat(r))))
    md += [f'- {title}: ' + '; '.join(f"{r['opp']} pair {r['idx']} ({'W' if r['white'] else 'B'}, {r['ply']} plies, {r['term']})" for r in sel[:6])]
md += ['', '## Time forfeits', '']
md += [f"- {r['opp']} pair {r['idx']}: candidate {'White' if r['white'] else 'Black'}, candidate points {r['pts']}" for r in rows if r['term'] == 'time_forfeit'] or ['- none']
(OUT / 'extra-tables.md').write_text('\n'.join(md), encoding='utf-8'); print('\n'.join(md))
