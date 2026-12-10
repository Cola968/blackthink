#!/usr/bin/env python3
"""Read-only validation and fixed-sample diagnostics for paired SPRT journals."""
import argparse
import hashlib
import json
import math
from pathlib import Path
from statistics import NormalDist


def score_to_elo(score):
    if score <= 0:
        return -math.inf
    if score >= 1:
        return math.inf
    return -400 * math.log10(1 / score - 1)


def fixed_interval(n, mean):
    """Fixed-horizon bound for independent pair scores in [0,1].

    Hoeffding is deliberately conservative; not a sequential confidence sequence.
    """
    if not n:
        return None, None
    radius = math.sqrt(math.log(40) / (2 * n))
    return score_to_elo(mean - radius), score_to_elo(mean + radius)


def validate_record(r):
    if type(r.get('idx')) is not int or r['idx'] < 0:
        raise ValueError('invalid pair index')
    p = r.get('penta')
    if type(p) is not int or not 0 <= p <= 4:
        raise ValueError('invalid pentanomial bin')
    g = r.get('game_points')
    if not isinstance(g, list) or len(g) != 2 or any(type(x) not in (int, float) or x not in (0, .5, 1) for x in g):
        raise ValueError('invalid game points')
    if p != 2 * sum(g):
        raise ValueError('pair score inconsistent with game points')
    f = r.get('forfeits')
    if not isinstance(f, list) or len(f) > 2 or any(x not in ('candidate', 'baseline') for x in f):
        raise ValueError('invalid forfeits metadata')
    if f.count('candidate') > g.count(0) or f.count('baseline') > g.count(1):
        raise ValueError('forfeit inconsistent with game result')


def inspect(raw, expected_pairs=None):
    records, errors, warnings = {}, [], []
    for line_no, line in enumerate(raw.splitlines(), 1):
        if not line.strip():
            continue
        try:
            r = json.loads(line)
            if not isinstance(r, dict):
                raise ValueError('expected object')
            validate_record(r)
            idx = r['idx']
            if idx in records:
                raise ValueError('duplicate pair index')
            if expected_pairs is not None and idx >= expected_pairs:
                raise ValueError('pair index outside planned range')
            records[idx] = r
        except (ValueError, TypeError) as exc:
            errors.append(f'line {line_no}: {exc}')
    n = len(records)
    prefix = 0
    while prefix in records:
        prefix += 1
    if prefix != n:
        warnings.append('noncontiguous pair indices; no sequential decision reconstructed')
    if expected_pairs is not None and n != expected_pairs:
        warnings.append('planned pair count not reached')
    keys = ('adjudication', 'nodes')
    for key in keys:
        vals = {json.dumps(r[key], sort_keys=True) for r in records.values() if key in r}
        if len(vals) > 1:
            errors.append(f'mixed {key} settings')
        if any(key not in r for r in records.values()):
            warnings.append(f'missing {key} metadata')
    penta = [sum(r['penta'] == i for r in records.values()) for i in range(5)]
    points = [g for r in records.values() for g in r['game_points']]
    wdl = [points.count(k) for k in (1, .5, 0)]
    forfeits = sum(len(r['forfeits']) for r in records.values())
    if forfeits:
        warnings.append('technical forfeits present; do not treat as clean playing-strength evidence')
    mean = sum(points) / (2 * n) if n else None
    var = sum(c * (i / 4 - mean)**2 for i, c in enumerate(penta)) / (n - 1) if n > 1 else None
    if var == 0:
        warnings.append('zero observed pair variance is not proof of equal playing strength')
    if mean in (0, 1):
        warnings.append('saturated result; no finite maximum-likelihood Elo estimate')
    def finite(x):
        return x if x is None or math.isfinite(x) else ('+inf' if x > 0 else '-inf')
    bounds = fixed_interval(n, mean) if n else (None, None)
    # Planning approximation for independent pairs near 50% score, not a stopping rule.
    power = {}
    if var and not errors and not warnings and n >= 40 and prefix == n:
        z = NormalDist().inv_cdf(.975) + NormalDist().inv_cdf(.8)
        for elo in (5, 10, 20):
            delta = 1 / (1 + 10 ** (-elo / 400)) - .5
            power[str(elo)] = math.ceil(var * (z / delta)**2)
    return {'sha256': hashlib.sha256(raw).hexdigest(), 'pairs': n, 'contiguous_pairs': prefix,
            'penta': penta, 'wdl': wdl, 'forfeits': forfeits, 'score': mean,
            'elo': finite(score_to_elo(mean)) if n else None,
            'fixed_horizon_95pct_hoeffding_elo': [finite(x) for x in bounds],
            'sample_pair_variance': var, 'approx_pairs_for_80pct_power_two_sided_5pct': power,
            'assumptions': 'Independent paired observations, fixed sample size; not a post-SPRT confidence interval. Power assumes near-even match and stable variance.',
            'errors': errors, 'warnings': warnings}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('journal', type=Path)
    p.add_argument('--expected-pairs', type=int)
    a = p.parse_args()
    if a.expected_pairs is not None and a.expected_pairs <= 0:
        p.error('--expected-pairs must be positive')
    report = inspect(a.journal.read_bytes(), a.expected_pairs)
    print(json.dumps(report, indent=2, allow_nan=False))
    return 2 if report['errors'] else 0


if __name__ == '__main__':
    raise SystemExit(main())
