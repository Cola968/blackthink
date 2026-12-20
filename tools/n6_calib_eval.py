#!/usr/bin/env python3
"""Evaluation of the night calibrations (owner spec 2026-12-20). Pure numpy, deterministic (seed fixed), no engine runs.
usage: n6_calib_eval.py --dirs gen2-run/calib-night500 gen2-run/calib-night-b --out <dir>   (report md + svg + json)
MODEL: per game points p in {0,.5,1}; expected score E(d)=1/(1+10^(-d/400)). Blackthink rating R is estimated by solving sum_i n_i*(s_i - E(R-ref_i))=0 over the VERIFIED references only
(score-equation / quasi-likelihood, exactly the ML estimator of the logistic model when draws count 1/2). Confidence intervals: paired bootstrap over OPENING PAIRS (both games of a pair are resampled together; pairs
share openings), plus Monte-Carlo propagation of the reference uncertainty (CCRL +/- taken as 95 % intervals -> sd = err/1.96; ASSUMPTION, the list page does not say). Hypotheses H: R = 3100..3400 -> z=(R_hat-H)/sd_total, two-sided p, relative likelihood exp(-z^2/2) (normal approximation).
"""
import argparse, json, math, re, statistics as stt
from pathlib import Path
import numpy as np
# ---- references: ONLY CCRL Blitz (list 2026-12-12, read from computerchess.org.uk/ccrl/404/rating_list_all.html, unsuffixed row = 1 CPU assumed). verbatim = row read in page text.
REF = {'stash-33': (3273, 14, 'verbatim'), 'stash-30': (3153, 16, 'verbatim'), 'zangdar-2.30': (3288, 16, 'verbatim'), 'drofa-4.1.0': (3287, 10, 'verbatim'), 'princhess-0.19.0': (3285, 14, 'verbatim'),
       'blackmarlin-5.0': (3283, 14, 'verbatim'), 'cadie-2.1': (3283, 11, 'verbatim')}
UNVERIFIED = {'stash-37': 'verbatim 3419+/-11 but OUTSIDE the 2950-3400 band (sensitivity only)', 'stash-25': 'no value found (not in the part of the list read)', 'koivisto-8.0': 'verbatim 3592+/-10 (1 CPU) but far OUTSIDE the band; score 8 % = saturated (sensitivity only)'}
OUT_OF_BAND = {'stash-37': (3419, 11), 'koivisto-8.0': (3592, 10)}
STASH = {'stash-33', 'stash-37', 'stash-30', 'stash-25'}
E = lambda d: 1 / (1 + 10 ** (-d / 400)); LOGIT = lambda s: 400 * math.log10(s / (1 - s))
def load(dirs):
    G = {}   # engine -> list of pairs: dict(idx, pts[2], cols[2], order)
    order = 0
    for d in dirs:
        for st in sorted(Path(d).glob('*.state.jsonl'), key=lambda p: p.stat().st_mtime):
            k = st.name.split('.state')[0]
            for line in st.read_text().splitlines():
                r = json.loads(line); cols = []
                for g in r['pgn']: cols.append('w' if '[White "candidate"]' in g else 'b')
                G.setdefault(k, []).append({'idx': r['idx'], 'pts': r['game_points'], 'cols': cols, 'forf': r.get('forfeits') or [], 'order': order, 'src': Path(d).name}); order += 1
    return G
def solve(sc, ns, refs):   # sc,ns arrays per engine (score sum, games)
    lo, hi = 2000.0, 4600.0
    f = lambda R: sum(n * (s / n - E(R - r)) for s, n, r in zip(sc, ns, refs))
    for _ in range(80):
        m = (lo + hi) / 2
        if f(m) > 0: lo = m
        else: hi = m
    return (lo + hi) / 2
def est(G, engines):
    sc = [sum(sum(p['pts']) for p in G[e]) for e in engines]; ns = [2 * len(G[e]) for e in engines]; refs = [REF[e][0] for e in engines]
    return solve(sc, ns, refs)
def rel(pairs):   # relative elo vs one opponent from list of pairs
    pts = [sum(p['pts']) for p in pairs]; n = 2 * len(pairs); s = sum(pts) / n; s = min(max(s, 1e-4), 1 - 1e-4); return LOGIT(s), s
def boot_rel(pairs, B, rng, levels=(90, 95, 99)):
    a = np.array([sum(p['pts']) for p in pairs]) / 2.0; n = len(a); idx = rng.integers(0, n, (B, n)); s = np.clip(a[idx].mean(1), 1e-4, 1 - 1e-4); el = 400 * np.log10(s / (1 - s))
    return {l: (float(np.percentile(el, (100 - l) / 2)), float(np.percentile(el, 100 - (100 - l) / 2))) for l in levels}, float(el.std())
def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--dirs', nargs='+', required=True); ap.add_argument('--out', required=True); ap.add_argument('--boot', type=int, default=20000); a = ap.parse_args()
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True); rng = np.random.default_rng(20261220); G = load(a.dirs); R = {}; md = []
    ver = [e for e in REF if e in G and len(G[e]) > 0]; B = a.boot
    allp = lambda e: G[e]
    # ---- per engine
    md += ['## 1. Results per opponent (Blackthink A11W perspective)', '', '| opponent | CCRL blitz ref (status) | games | W | D | L | score % | rel. Elo | 90 % CI | 95 % CI | 99 % CI | bootstrap sd | white % | black % |', '|---|---|---|---|---|---|---|---|---|---|---|---|---|---|']
    per = {}
    for e in sorted(G, key=lambda x: min(p['order'] for p in G[x])):
        ps = allp(e); g = [x for p in ps for x in p['pts']]; W_, D_, L_ = g.count(1), g.count(0.5), g.count(0); e_rel, s = rel(ps); ci, sd = boot_rel(ps, B, rng)
        wh = [x for p in ps for x, c in zip(p['pts'], p['cols']) if c == 'w']; bl = [x for p in ps for x, c in zip(p['pts'], p['cols']) if c == 'b']
        ref = REF.get(e); rs = f"{ref[0]}+/-{ref[1]} ({ref[2]})" if ref else 'not used: ' + UNVERIFIED.get(e, 'no verified value')
        per[e] = {'games': len(g), 'W': W_, 'D': D_, 'L': L_, 'score': s, 'rel_elo': e_rel, 'ci': ci, 'sd': sd, 'white': float(np.mean(wh)) if wh else None, 'black': float(np.mean(bl)) if bl else None}
        f = lambda t: f"{t[0]:+.2f} .. {t[1]:+.2f}"
        md.append(f"| {e} | {rs} | {len(g)} | {W_} | {D_} | {L_} | {100*s:.2f} | {e_rel:+.2f} | {f(ci[90])} | {f(ci[95])} | {f(ci[99])} | {sd:.2f} | {100*np.mean(wh):.2f} | {100*np.mean(bl):.2f} |")
        if ref: per[e]['abs'] = ref[0] + e_rel
    md += ['', 'Rel. Elo = logistic Elo of the score against this opponent (no reference value needed). Decimal places are for reproducibility only; they are NOT measurement accuracy.', '']
    # ---- absolute
    if ver:
        sc = [sum(sum(p['pts']) for p in G[e]) for e in ver]; ns = [2 * len(G[e]) for e in ver]; refs = [REF[e][0] for e in ver]; Rh = solve(sc, ns, refs)
        pa = {e: np.array([sum(p['pts']) for p in G[e]]) / 2.0 for e in ver}; Rb = np.empty(B)
        # reference uncertainty: ref sd = err/1.96 (assumed 95 % intervals); fresh draw per bootstrap replicate
        for b in range(B):
            s_ = []; 
            for e in ver: x = pa[e]; s_.append(x[rng.integers(0, len(x), len(x))].sum() * 2)
            rr = [REF[e][0] + rng.normal(0, REF[e][1] / 1.96) for e in ver]; Rb[b] = solve(s_, ns, rr)
        Rb_noref = np.empty(min(B, 4000))
        for b in range(len(Rb_noref)):
            Rb_noref[b] = solve([pa[e][rng.integers(0, len(pa[e]), len(pa[e]))].sum() * 2 for e in ver], ns, refs)
        sdt = float(Rb.std()); sdg = float(Rb_noref.std()); R['abs'] = Rh
        md += ['## 2. Joint estimate (verified CCRL-Blitz references only)', '', f"Opponents used: {', '.join(ver)}  (games {sum(ns)})", '', f"**Joint ML estimate: R = {Rh:.2f}** (quick-test performance on CCRL-Blitz-scale references at 10+0.1; NOT a CCRL rating).", '',
               f"- sd from games only (pair bootstrap): {sdg:.2f}; sd incl. reference uncertainty: {sdt:.2f}", f"- 90 % CI: {np.percentile(Rb,5):.2f} .. {np.percentile(Rb,95):.2f}", f"- 95 % CI: {np.percentile(Rb,2.5):.2f} .. {np.percentile(Rb,97.5):.2f}", f"- 99 % CI: {np.percentile(Rb,0.5):.2f} .. {np.percentile(Rb,99.5):.2f}", '']
        # hypotheses
        md += ['### Hypotheses (normal approximation with sd incl. reference uncertainty)', '', '| H (Elo) | z | two-sided p | rel. likelihood exp(-z^2/2) |', '|---|---|---|---|']
        for H in (3100, 3150, 3200, 3250, 3300, 3350, 3400):
            z = (Rh - H) / sdt; p = math.erfc(abs(z) / math.sqrt(2)); md.append(f"| {H} | {z:+.2f} | {p:.4f} | {math.exp(-z*z/2):.4f} |")
        md += ['']
        if 'stash-37' in G:
            v3 = ver + ['stash-37']; R3 = solve([sum(sum(p['pts']) for p in G[x]) for x in v3], [2 * len(G[x]) for x in v3], [REF[x][0] if x in REF else OUT_OF_BAND[x][0] for x in v3]); md += ['### Sensitivity: adding Stash 37.0 (verbatim 3419, outside the requested band)', '', f'- R with Stash 37 included: {R3:.2f} ({R3-Rh:+.2f} vs main)', '']
        # leave-one-out
        md += ['### Sensitivity: leave one reference out', '', '| removed | R | change |', '|---|---|---|']
        for e in ver:
            v2 = [x for x in ver if x != e]
            if v2: r2 = solve([sum(sum(p['pts']) for p in G[x]) for x in v2], [2 * len(G[x]) for x in v2], [REF[x][0] for x in v2]); md.append(f"| {e} | {r2:.2f} | {r2-Rh:+.2f} |")
        # families
        md += ['', '### Stash family vs independent engines', '']
        for name, sel in (('Stash family (verified: Stash 33)', [e for e in ver if e in STASH]), ('independent engines', [e for e in ver if e not in STASH])):
            if sel:
                r2 = solve([sum(sum(p['pts']) for p in G[x]) for x in sel], [2 * len(G[x]) for x in sel], [REF[x][0] for x in sel]); md.append(f"- {name}: R = {r2:.2f} (games {sum(2*len(G[x]) for x in sel)}; engines {', '.join(sel)})")
        # running estimate per 100 games (chronological pair order over verified engines)
        seq = sorted([(p['order'], e, p) for e in ver for p in G[e]], key=lambda t: t[0]); run = []; acc = {e: [0.0, 0] for e in ver}; cnt = 0
        for o, e, p in seq:
            acc[e][0] += sum(p['pts']); acc[e][1] += 2; cnt += 2
            if cnt % 100 == 0:
                ee = [x for x in ver if acc[x][1] > 0]; run.append((cnt, solve([acc[x][0] for x in ee], [acc[x][1] for x in ee], [REF[x][0] for x in ee])))
        md += ['', '### Running estimate (verified-reference games only, chronological, every 100 games)', '', '| games | R |', '|---|---|'] + [f"| {c} | {r:.2f} |" for c, r in run] + ['']
        R['run'] = run; R['sd_total'] = sdt
        # methods comparison: simple mean of per-engine absolute estimates
        sm = [per[e]['abs'] for e in ver]; md += ['### Method comparison', '', f"- joint score-equation ML: {Rh:.2f}", f"- unweighted mean of per-engine absolute estimates: {np.mean(sm):.2f}", f"- game-weighted mean: {sum(per[e]['abs']*per[e]['games'] for e in ver)/sum(per[e]['games'] for e in ver):.2f}", '']
        # per-engine consistency
        md += ['### Consistency between references (systematic bias check)', '', '| engine | per-engine abs. estimate | deviation from joint |', '|---|---|---|'] + [f"| {e} | {per[e]['abs']:.2f} | {per[e]['abs']-Rh:+.2f} |" for e in ver]
        sp = np.std([per[e]['abs'] for e in ver]); exp_sp = np.mean([per[e]['sd'] for e in ver]); md += ['', f"Spread between per-engine estimates: sd {sp:.2f} vs mean per-engine sampling sd {exp_sp:.2f} (spread >> sampling sd => opponent-specific effects / style bias).", '']
    # ---- colours, openings, forfeits
    ws = [x for e in G for p in G[e] for x, c in zip(p['pts'], p['cols']) if c == 'w']; bs = [x for e in G for p in G[e] for x, c in zip(p['pts'], p['cols']) if c == 'b']
    md += ['## 3. Colours and openings (all opponents)', '', f"- Blackthink as White: {100*np.mean(ws):.2f} % ({len(ws)} games); as Black: {100*np.mean(bs):.2f} % ({len(bs)} games)"]
    op = {}
    for e in G:
        for p in G[e]: op.setdefault(p['idx'], []).append(sum(p['pts']) / 2)
    ol = sorted(((np.mean(v), k, len(v)) for k, v in op.items() if len(v) >= 3)); md += [f"- openings with >=3 pairs: weakest 5 (pair idx, mean pair score, n): " + ', '.join(f"{k}:{m:.2f}({n})" for m, k, n in ol[:5]), f"- strongest 5: " + ', '.join(f"{k}:{m:.2f}({n})" for m, k, n in ol[-5:]), '']
    nf = sum(1 for e in G for p in G[e] if p['forf']); md += [f"- pairs with a recorded forfeit/time loss/illegal move: {nf}", f"- valid games total: {sum(2*len(G[e]) for e in G)}", '']
    # per-engine pentanomial
    md += ['## 4. Pentanomial per opponent (0, 0.5, 1, 1.5, 2 pair points)', '']
    for e in G:
        pc = [0] * 5
        for p in G[e]: pc[int(round(sum(p['pts']) * 2))] += 1
        md.append(f"- {e}: {pc}")
    # ---- svg charts
    def svg_bar(path, title, items, w=760):
        h = 40 + 34 * len(items); s = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" font-family="sans-serif" font-size="12"><text x="10" y="20" font-size="14">{title}</text>']
        lo = min(v - e for _, v, e in items) - 20; hi = max(v + e for _, v, e in items) + 20; X = lambda v: 200 + (v - lo) / (hi - lo) * (w - 230)
        for i, (n, v, e) in enumerate(items): y = 50 + 34 * i; s.append(f'<text x="10" y="{y+4}">{n}</text><line x1="{X(v-e)}" x2="{X(v+e)}" y1="{y}" y2="{y}" stroke="#444"/><circle cx="{X(v)}" cy="{y}" r="4" fill="#1b6"/><text x="{X(hi)-60}" y="{y+4}">{v:+.1f}</text>')
        (out / path).write_text('\n'.join(s) + '</svg>'); 
    svg_bar('rel-elo-per-opponent.svg', 'Relative Elo per opponent (95 % pair-bootstrap CI)', [(e, per[e]['rel_elo'], (per[e]['ci'][95][1] - per[e]['ci'][95][0]) / 2) for e in per])
    if R.get('run'):
        r = R['run']; w, h = 760, 300; lo = min(v for _, v in r) - 20; hi = max(v for _, v in r) + 20; X = lambda c: 50 + c / r[-1][0] * (w - 80); Y = lambda v: h - 40 - (v - lo) / (hi - lo) * (h - 80)
        pts = ' '.join(f"{X(c):.1f},{Y(v):.1f}" for c, v in r); (out / 'running-estimate.svg').write_text(f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" font-family="sans-serif" font-size="12"><text x="10" y="20" font-size="14">Running joint estimate R (every 100 games, verified references)</text><polyline fill="none" stroke="#16b" points="{pts}"/><text x="10" y="{Y(lo+20)}">{lo+20:.0f}</text><text x="10" y="{Y(hi-20)}">{hi-20:.0f}</text></svg>')
    (out / 'eval.json').write_text(json.dumps({'per': per, 'joint': R, 'refs': REF}, indent=1, default=float)); (out / 'eval-tables.md').write_text('\n'.join(md)); print('\n'.join(md)[:3000])
if __name__ == '__main__': main()
