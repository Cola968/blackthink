#!/usr/bin/env python3
"""Separate economic evaluation of an interference.json (does NOT change any policy; policy.json is written only by the benchmark's own pre-registered rule).
For thresholds 5 / 10 / 15 % on the fixed-node (selfplay/SPRT) throughput loss e and the training loss t:
  verdict per threshold (median and CI upper bound below the threshold), and the economic gain of overlapping vs serial execution when both jobs always have work:
  serial: each job gets half of the time -> work units/time = 0.5*1 + 0.5*1 = 1.0 ;  overlapped: (1-e) + (1-t)  -> gain = (1-e) + (1-t) - 1 = 1 - e - t   (e, t as fractions)
Usage: python n6_interference_thresholds.py <interference.json> [--out file.md]"""
import argparse, json, sys
from pathlib import Path


def evaluate(res):
    an = res['analysis']; L = an['loss']; tr = an.get('train', {}); t = (tr.get('loss_pct') or 0.0) / 100.0
    rows = []
    for name, key in (('fixed-node nodes/s (selfplay, fixed-node SPRT)', 'fixed_median'), ('TC NPS (informational: TC tests stay exclusive)', 'tc_median')):
        d = L[key]
        if d.get('loss_pct') is None: continue
        e, hi = d['loss_pct'] / 100.0, d['hi_pct'] / 100.0
        rows.append({'metric': name, 'loss_pct': d['loss_pct'], 'ci': (d['lo_pct'], d['hi_pct']), 'train_loss_pct': t * 100, 'combined_gain_pct': 100.0 * (1 - e - t), 'combined_gain_worst_ci_pct': 100.0 * (1 - hi - t),
                     'verdict': {th: ('below' if d['loss_pct'] < th and d['hi_pct'] < th else 'median below, CI not' if d['loss_pct'] < th else 'above') for th in (5, 10, 15)}})
    return rows, an.get('invalid_blocks')


def render(res, rows, inval):
    A = res['args']; t = [f'# Threshold study (separate evaluation, no policy change): {A.get("parallel", 4)} engines + GPU training', '',
         f'invalid blocks: {inval}. Combined gain = 1 - e - t (fractions) = extra work per unit time of overlapping vs serial execution when both jobs always have work.', '',
         '| metric | loss % (95 % CI) | train loss % | combined gain % (worst CI) | <5 % | <10 % | <15 % |', '|---|---|---|---|---|---|---|']
    for r in rows: t.append(f"| {r['metric']} | {r['loss_pct']:.1f} [{r['ci'][0]:.1f}, {r['ci'][1]:.1f}] | {r['train_loss_pct']:.1f} | {r['combined_gain_pct']:+.1f} ({r['combined_gain_worst_ci_pct']:+.1f}) | " + ' | '.join(r['verdict'][th] for th in (5, 10, 15)) + ' |')
    return '\n'.join(t) + '\n'


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument('json'); ap.add_argument('--out'); a = ap.parse_args(argv)
    res = json.loads(Path(a.json).read_text()); rows, inval = evaluate(res); md = render(res, rows, inval); print(md)
    if a.out: Path(a.out).write_text(md, encoding='utf-8')


if __name__ == '__main__': main()
