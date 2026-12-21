#!/usr/bin/env python3
"""Read-only audit of the archived Lichess games (gen2-run/lichess/archive + games.jsonl): per-version table, reconciliation, time-management audit. Output: stdout (copied to docs)."""
import re, json, math, statistics as S, collections as C
from pathlib import Path
W = Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work'); A = W / 'gen2-run/lichess/archive'
rows = [json.loads(l) for l in (W / 'gen2-run/lichess/games.jsonl').read_text(encoding='utf-8').splitlines()]
def ver(r):
    if not r['binary_sha']: return None
    return {'30bccc09': '0.2 (30bccc09, no net)', 'b6358abb': 'V11+N3/0.4 (b6358abb+ae2d213b)', '2916de56': '0.4 n4b-v5 (2916de56+0f7ad3ea)', '3140311f': '0.4 n4b-v5a (3140311f+0f7ad3ea)', '197abac0': 'Gen13-c0 0.6.0 (197abac0+134fc41c)'}.get(r['binary_sha'][:8], r['binary_sha'][:8])
print(f"archived {len(rows)}; with result {sum(r['own_score'] is not None for r in rows)}; no result {sum(r['own_score'] is None for r in rows)}; opponent rating missing {sum(1 for r in rows if r['own_score'] is not None and not r['opp_elo'])}")
print('bot-reported total on Lichess profile: 350 (see doc)')
def perf(avg, sc, n):
    if n == 0: return None
    p = min(max(sc / n, 0.5 / n), 1 - 0.5 / n); return avg + 400 * math.log10(p / (1 - p))
g = C.defaultdict(list)
for r in rows: g[ver(r) or 'no header (not assigned)'].append(r)
print('\nversion | games | no result | W/D/L | score | avg opp | performance (opp avg +400log10) | note')
for k, v in g.items():
    d = [r for r in v if r['own_score'] is not None and r['opp_elo']]; n = len(d); w = sum(r['own_score'] == 1 for r in d); dr = sum(r['own_score'] == .5 for r in d); l = n - w - dr; sc = w + dr / 2
    avg = S.mean(int(r['opp_elo']) for r in d) if d else 0; p = perf(avg, sc, n)
    print(f"{k} | {len(v)} | {len(v) - len([r for r in v if r['own_score'] is not None])} | {w}/{dr}/{l} | {100 * sc / max(n, 1):.1f}% | {avg:.0f} | {'' if p is None else f'{p:.0f}'} | {'SMALL SAMPLE (n<30)' if n < 30 else 'n>=30 but opp strength mixed; CI wide (+-' + str(round(400 / math.sqrt(n) * 1.0)) + ' Elo approx)'}")
# 0.6.0 games detail
print('\nGen13-c0 games:'); 
for r in sorted(g['Gen13-c0 0.6.0 (197abac0+134fc41c)'], key=lambda r: r['utc']): print(' ', r['utc'], r['tc'], r['event'].split()[0], r['opponent'], r['opp_elo'], r['colour'], r['result'], r['termination'])
# time audit
def clocks(f):
    t = f.read_text(encoding='utf-8', errors='replace'); return [int(a) * 3600 + int(b) * 60 + float(c) for a, b, c in re.findall(r'\[%clk (\d+):(\d+):([\d.]+)\]', t)]
def pct(x, q): x = sorted(x); return x[min(len(x) - 1, int(q * len(x)))] if x else None
T = []
for r in rows:
    f = next(A.glob(f"* - {r['id']}.pgn"), None)
    if not f or r['own_score'] is None: continue
    c = clocks(f); w = r['colour'] == 'white'; m = c[0::2] if w else c[1::2]
    if len(m) < 4: continue
    base, inc = (r['tc'].split('+') + ['0'])[:2]; base, inc = int(base), int(inc)
    T.append(dict(r=r, m=m, base=base, inc=inc, ply=len(m), final=m[-1], v=ver(r)))
print(f'\ngames with clock data: {len(T)}')
def stats(name, L):
    x = [t['final'] for t in L]
    if len(x) >= 5: print(f"{name}: n={len(x)} mean {S.mean(x):.1f} median {S.median(x):.1f} p10 {pct(x, .1):.0f} p25 {pct(x, .25):.0f} p75 {pct(x, .75):.0f} p90 {pct(x, .9):.0f}")
    else: print(f"{name}: n={len(x)} (too small)")
cat = lambda t: 'bullet' if t['base'] < 180 else 'blitz' if t['base'] < 480 else 'rapid+'
print('\nfinal own clock (s) by category and result')
for c in ('bullet', 'blitz', 'rapid+'):
    for res, nm in ((1, 'won'), (.5, 'drawn'), (0, 'lost')): stats(f'{c} {nm}', [t for t in T if cat(t) == c and t['r']['own_score'] == res])
print('\nfinal own clock by exact TC (all results)')
for tc, L in sorted(C.defaultdict(list, {k: [t for t in T if t['r']['tc'] == k] for k in {t['r']['tc'] for t in T}}).items(), key=lambda x: -len(x[1]))[:10]: stats(tc, L)
print('\nfinal own clock by version (bullet/blitz only)')
for v in sorted({t['v'] or 'none' for t in T}): stats(v, [t for t in T if (t['v'] or 'none') == v and cat(t) != 'rapid+'])
print('\nclock after own move N as fraction of base (median) | bullet / blitz / rapid+')
for n in (10, 20, 30, 40, 60):
    out = []
    for c in ('bullet', 'blitz', 'rapid+'):
        x = [t['m'][n - 1] / t['base'] for t in T if cat(t) == c and t['ply'] >= n]; out.append(f'{S.median(x):.2f} (n={len(x)})' if len(x) >= 5 else 'n<5')
    print(f'  move {n}:', ' | '.join(out))
print('\nlosses with remaining fraction of BASE time (final clock / base) above 20/30/50 %  (result by mate/resign: unused time)')
for c in ('bullet', 'blitz', 'rapid+'):
    L = [t for t in T if cat(t) == c and t['r']['own_score'] == 0]; n = len(L)
    print(f'  {c}: losses {n}; >20%: {sum(t["final"] / t["base"] > .2 for t in L)}; >30%: {sum(t["final"] / t["base"] > .3 for t in L)}; >50%: {sum(t["final"] / t["base"] > .5 for t in L)}')
print('\nfinal fraction vs game length / opponent strength (bullet+blitz, median fraction)')
for lo, hi in ((0, 40), (40, 70), (70, 1000)):
    x = [t['final'] / t['base'] for t in T if cat(t) != 'rapid+' and lo <= t['ply'] < hi]; print(f'  own moves {lo}-{hi}: n={len(x)} median {S.median(x):.2f}' if x else '')
for lo, hi in ((0, 2200), (2200, 2600), (2600, 4000)):
    x = [t['final'] / t['base'] for t in T if cat(t) != 'rapid+' and t['r']['opp_elo'] and lo <= int(t['r']['opp_elo']) < hi]; print(f'  opp {lo}-{hi}: n={len(x)} median {S.median(x):.2f}' if x else '')
print('\nper-move clock use (bullet, first 30 own moves): median clock drop per move incl. increment, in ms, per TC')
for tc in ('60+0', '120+1', '180+0', '180+2'):
    d = [t['m'][i] - t['m'][i + 1] + t['inc'] for t in T if t['r']['tc'] == tc for i in range(1, min(30, t['ply']) - 1)]
    if len(d) > 50: print(f'  {tc}: n={len(d)} moves, median {1000 * S.median(d):.0f} ms, p90 {1000 * pct(d, .9):.0f} ms')
