#!/usr/bin/env python3
"""Deterministic evaluation of the release matches R0/R3 against the criteria registered BEFORE the first match
(docs/V0.5/RELEASE-CRITERIA-PROPOSAL-2026-12-19.md). Reads the 'final:' line of sprt.py (paired openings, pentanomial, 95 % CI) from gen2-run/queue7/<tag>.done.
Criteria are constants below and are not editable by results. Usage: n6_release_eval.py --q gen2-run/queue7"""
import argparse, json, re, sys
from pathlib import Path
CRIT = {'r0-release-vs-a8f': {'pairs': 200, 'lower_ci_gt': 0.0, 'max_cand_forfeits': 0},
        'r3-release-vs-n51': {'pairs': 100, 'point_ge': 0.0, 'lower_ci_gt': -30.0, 'max_cand_forfeits': 0}}
def parse(line):
    m = re.search(r'pairs\s+(\d+).*W/D/L (\d+)/(\d+)/(\d+).*Elo ([+-]?[\d.]+) \[([+-]?[\d.]+), ([+-]?[\d.]+)\].*forfeits c/b (\d+)/(\d+)', line)
    if not m: return None
    p, w, d, l, e, lo, hi, fc, fb = m.groups(); return dict(pairs=int(p), w=int(w), d=int(d), l=int(l), elo=float(e), lo=float(lo), hi=float(hi), forfeits_cand=int(fc), forfeits_base=int(fb))
def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--q', required=True); a = ap.parse_args(); out = {}
    for tag, c in CRIT.items():
        f = Path(a.q) / f'{tag}.done'
        if not f.exists(): out[tag] = {'status': 'NOT RUN'}; continue
        r = parse(f.read_text())
        if not r: out[tag] = {'status': 'UNPARSEABLE', 'raw': f.read_text()[:200]}; continue
        checks = {'pairs_complete': r['pairs'] >= c['pairs'], 'forfeits_cand': r['forfeits_cand'] <= c['max_cand_forfeits'], 'lower_ci': r['lo'] > c['lower_ci_gt']}
        if 'point_ge' in c: checks['point_estimate'] = r['elo'] >= c['point_ge']
        out[tag] = dict(result=r, checks=checks, status='PASS' if all(checks.values()) else 'NOT PASSED')
    print(json.dumps(out, indent=1)); (Path(a.q) / 'release-eval.json').write_text(json.dumps(out, indent=1))
if __name__ == '__main__': main()
