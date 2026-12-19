#!/usr/bin/env python3
"""Analysis of the overnight calibration (gen2-run/calib-night-20261218). Local relative measurements only."""
import json, re, math, sys, collections
from pathlib import Path
D = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work\gen2-run\calib-night-20261218')
OUT = Path(sys.argv[2]) if len(sys.argv) > 2 else D/'REPORT.md'
def elo(s): s = min(max(s, 1e-4), 1 - 1e-4); return -400*math.log10(1/s - 1)
def ci(w, d, l):
    n = w + d + l
    if n == 0: return (0, 0, 0)
    s = (w + .5*d)/n; var = (w*(1-s)**2 + d*(.5-s)**2 + l*s**2)/n; se = math.sqrt(var/n)
    return elo(s), elo(s-1.96*se), elo(s+1.96*se)
def games(tag):
    for line in (D/f'{tag}.state.jsonl').read_text().splitlines():
        r = json.loads(line)
        for g in r['pgn']:
            h = dict(re.findall(r'\[(\w+) "([^"]*)"\]', g)); mv = g.split('\n\n', 1)[-1]
            plies = len(re.findall(r'\d+\.(?:\.\.)?\s*\S+(?:\s+\S+)?', mv)) * 2  # approx
            yield r['idx'], h, plies
def pts(h):
    c_white = h['White'] == 'candidate'; res = h['Result']
    if res == '1/2-1/2': return .5, c_white
    if res == '1-0': return (1. if c_white else 0.), c_white
    if res == '0-1': return (0. if c_white else 1.), c_white
    return None, c_white
tags = sorted(p.name[:-len('.state.jsonl')] for p in D.glob('D-*.state.jsonl'))
L = ['# Overnight external calibration report (auto-generated)', '', 'Local relative measurements, 10+0.1, 1 thread, 64 MB, paired openings (balanced_8ply). Not official Elo.', '']
man = json.loads((D/'MANIFEST.json').read_text()); L += ['## Frozen configuration', '```', json.dumps(man, indent=1)[:1800], '```', '']
L += ['## Per opponent (Blackthink perspective)', '', '| Opponent | Games | W | D | L | Score % | Elo diff [95% CI] | White score | Black score | Crash/forfeit/other term. |', '|---|---|---|---|---|---|---|---|---|---|']
agg = collections.defaultdict(lambda: [0, 0, 0]); phase = collections.defaultdict(lambda: [0, 0, 0]); term = collections.Counter(); opening = collections.defaultdict(lambda: [0, 0, 0])
tot = [0, 0, 0]
for t in tags:
    w = d = l = 0; cw = [0, 0]; cb = [0, 0]; odd = 0
    for idx, h, plies in games(t):
        p, white = pts(h)
        if p is None: odd += 1; continue
        k = 0 if p == 1 else 1 if p == .5 else 2
        w += k == 0; d += k == 1; l += k == 2
        (cw if white else cb)[0] += p; (cw if white else cb)[1] += 1
        term[(t, h.get('Termination', '?'))] += 1
        ph = 'short (<=40 plies)' if plies <= 40 else 'middle (41-100)' if plies <= 100 else 'long (>100)'
        phase[ph][k] += 1; opening[idx][k] += 1
        if re.search(r'illegal|forfeit|crash|time', h.get('Termination', ''), re.I): odd += 1
    e, lo, hi = ci(w, d, l); n = w + d + l
    L.append(f'| {t[2:]} | {n} | {w} | {d} | {l} | {100*(w+.5*d)/max(n,1):.1f} | {e:+.0f} [{lo:+.0f}, {hi:+.0f}] | {cw[0]/max(cw[1],1):.2f} | {cb[0]/max(cb[1],1):.2f} | {odd} |')
    tot[0] += w; tot[1] += d; tot[2] += l
e, lo, hi = ci(*tot); L += ['', f'Total: {sum(tot)} games, W/D/L {tot[0]}/{tot[1]}/{tot[2]}, pooled score Elo diff vs the mix of opponents {e:+.0f} [{lo:+.0f}, {hi:+.0f}] (opponent-mix dependent, not an absolute rating).', '']
L += ['## Result by game length (phase proxy)', '', '| Phase | W | D | L | Score % |', '|---|---|---|---|---|']
for k, (w, d, l) in sorted(phase.items()): L.append(f'| {k} | {w} | {d} | {l} | {100*(w+.5*d)/max(w+d+l,1):.1f} |')
L += ['', '## Terminations', '']
for (t, k), c in sorted(term.items()): L.append(f'- {t[2:]}: {k} x{c}')
L += ['', '## Absolute rating', '', 'No absolute number is given: verified CCRL 40/15 ratings of the exact opponent versions were not available offline (only Stash 23.0 2871 / 21.2 2776 / Koivisto 4.0 3069 found, different versions). With verified anchors R_i the estimate is the joint max-likelihood fit R_bt = argmax sum_i loglik(score_i | R_bt - R_i); systematic uncertainty: TC 10+0.1 vs CCRL 40/15, hardware, 1 thread, opening book, engine versions.', '']
OUT.write_text('\n'.join(L), encoding='utf-8'); print('written', OUT)
