#!/usr/bin/env python3
"""SPSA tuner for Blackthink search tunables. Results are CANDIDATES only: confirm with a separate
fixed-sample SPRT before adoption (see docs/V0.5/SPSA-USAGE-2026-12-19.md).
Gains: a_k=a/(A+k+1)^0.602, c_k=c/(k+1)^0.101. Per iteration: delta in {-1,+1}^n, theta+/- = clamp(round(theta +/- c_k*delta)),
paired mini-match theta+ (candidate) vs theta- (baseline) via tools/sprt.py --no-sprt-stop with a fixed pair count;
g=2*(score+ - 0.5); theta += a_k * g * delta / c_k (per parameter, units of the parameter).
Reproducible: iteration k uses random.Random(f"{seed}:{k}"); state JSON is written atomically after every iteration."""
import argparse, json, math, os, random, re, subprocess, sys, time
from pathlib import Path

ALPHA, GAMMA = 0.602, 0.101
# name: (uci, default, min, max, c, a)  a ~ 2*c^2 -> first step about one c at |g|=1
PARAMS = {
    'RFPMargin':   dict(default=80,  min=20,  max=200, c=8,  a=128.0),
    'FutMargin':   dict(default=110, min=30,  max=300, c=10, a=200.0),
    'NMPBase':     dict(default=3,   min=1,   max=6,   c=1,  a=2.0),
    'NMPDiv':      dict(default=6,   min=2,   max=16,  c=1,  a=2.0),
    'LMRBase':     dict(default=75,  min=20,  max=200, c=8,  a=128.0),
    'LMRDiv':      dict(default=225, min=100, max=500, c=20, a=800.0),
    'SEEQ':        dict(default=60,  min=10,  max=200, c=8,  a=128.0),
    'SEEC':        dict(default=100, min=20,  max=300, c=10, a=200.0),
    'RazorMargin': dict(default=250, min=100, max=500, c=20, a=800.0),
    'AspDelta':    dict(default=25,  min=8,   max=80,  c=3,  a=18.0),
}
for n, p in PARAMS.items():
    p['uci'] = n
GROUPS = {'rfp': ['RFPMargin'], 'fut': ['FutMargin'], 'nmp': ['NMPBase', 'NMPDiv'], 'lmr': ['LMRBase', 'LMRDiv'],
          'see': ['SEEQ', 'SEEC'], 'razor': ['RazorMargin'], 'asp': ['AspDelta'],
          'prune': ['RFPMargin', 'FutMargin', 'SEEQ', 'SEEC']}


def clamp_int(p, v):
    return int(min(p['max'], max(p['min'], round(v))))


def gains(names, k, A):
    return ({n: PARAMS[n]['a'] / (A + k + 1) ** ALPHA for n in names},
            {n: max(PARAMS[n]['c'] / (k + 1) ** GAMMA, 0.5) for n in names})


def perturb(seed, k, names):
    rg = random.Random(f"{seed}:{k}")
    return {n: rg.choice((-1, 1)) for n in names}


def run_iteration(st, k, evaluate):
    """Pure given evaluate(plus, minus, k)->score+ (None = failed, iteration is repeated by the caller)."""
    names = st['names']; th = st['theta']
    ak, ck = gains(names, k, st['A']); d = perturb(st['seed'], k, names)
    plus = {n: clamp_int(PARAMS[n], th[n] + ck[n] * d[n]) for n in names}
    minus = {n: clamp_int(PARAMS[n], th[n] - ck[n] * d[n]) for n in names}
    sc = evaluate(plus, minus, k)
    if sc is None:
        return None
    g = 2.0 * (sc - 0.5)
    for n in names:
        p = PARAMS[n]
        th[n] = float(min(p['max'], max(p['min'], th[n] + ak[n] * g * d[n] / ck[n])))
    st['k'] = k + 1
    st['hist'].append(dict(k=k, theta=dict(th), plus=plus, minus=minus, score=sc))
    return st['hist'][-1]


def save(path, st):
    tmp = str(path) + '.tmp'
    Path(tmp).write_text(json.dumps(st, indent=1))
    os.replace(tmp, path)


def new_state(names, seed, A, start=None):
    th = {n: float(PARAMS[n]['default']) for n in names}
    th.update(start or {})
    return dict(names=names, seed=seed, A=A, k=0, theta=th, hist=[])


def result(st):
    h = st['hist']; tail = h[int(len(h) * 0.75):] or h
    if not tail:
        return {n: clamp_int(PARAMS[n], st['theta'][n]) for n in st['names']}
    return {n: clamp_int(PARAMS[n], sum(x['theta'][n] for x in tail) / len(tail)) for n in st['names']}


def synthetic(names, optimum, noise, seed):
    """Dry-run objective: score+ = 0.5 + 0.25*tanh((loss(minus)-loss(plus))/s) + noise; loss = sum of normalised squares."""
    def loss(v):
        return sum(((v[n] - optimum[n]) / (PARAMS[n]['max'] - PARAMS[n]['min'])) ** 2 for n in names)
    def ev(plus, minus, k):
        rg = random.Random(f"obj{seed}:{k}")
        s = 0.5 + 0.25 * math.tanh((loss(minus) - loss(plus)) / 0.02) + rg.gauss(0, noise)
        return min(1.0, max(0.0, s))
    return ev


def match_evaluator(a, outdir):
    exe = a.engine; opt0 = list(a.opt or [])
    sprt = str(Path(__file__).resolve().parent / 'sprt.py')
    def ev(plus, minus, k):
        stf = outdir / f'it{k}.jsonl'
        for f in (stf, outdir / f'it{k}.pgn'):
            if f.exists():
                f.unlink()  # a partially played iteration is repeated from scratch
        cmd = [sys.executable, '-u', sprt, '--candidate', exe, '--baseline', a.baseline or exe, '--concurrency', str(a.concurrency),
               '--max-pairs', str(a.pairs), '--min-pairs', str(a.pairs), '--no-sprt-stop', '--state', str(stf), '--pgn', str(stf.with_suffix('.pgn'))]
        cmd += ['--nodes', str(a.nodes)] if not a.tc else ['--tc', a.tc]
        for o in opt0:
            cmd += ['--cand-opt', o, '--base-opt', o]
        for n, v in plus.items(): cmd += ['--cand-opt', f'{n}={v}']
        for n, v in minus.items(): cmd += ['--base-opt', f'{n}={v}']
        with open(outdir / f'it{k}.log', 'w') as f:
            subprocess.call(cmd, stdout=f, stderr=subprocess.STDOUT)
        m = re.findall(r'W/D/L (\d+)/(\d+)/(\d+)', (outdir / f'it{k}.log').read_text())
        if not m:
            return None
        w, d, l = map(int, m[-1])
        return (w + d / 2) / max(1, w + d + l)
    return ev


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('group', help='|'.join(GROUPS) + ' or comma list of parameter names')
    ap.add_argument('--out', required=True, help='output dir (spsa_state.json, spsa_log.csv, per-iteration match files)')
    ap.add_argument('--iters', type=int, default=300)
    ap.add_argument('--seed', type=int, default=1)
    ap.add_argument('--A', type=float, help='stability constant (default 10%% of iters)')
    ap.add_argument('--pairs', type=int, default=16)
    ap.add_argument('--concurrency', type=int, default=1)
    ap.add_argument('--engine'); ap.add_argument('--baseline'); ap.add_argument('--opt', action='append', help='extra UCI option NAME=VAL for both sides')
    ap.add_argument('--nodes', type=int, default=25000); ap.add_argument('--tc')
    ap.add_argument('--time-budget', type=float, help='stop after this many seconds')
    ap.add_argument('--stop-file', help='stop cleanly when this file exists (default <out>/STOP)')
    ap.add_argument('--dry-run', action='store_true', help='synthetic noisy quadratic objective, no games')
    ap.add_argument('--noise', type=float, default=0.05)
    a = ap.parse_args(argv)
    names = GROUPS.get(a.group) or a.group.split(',')
    for n in names:
        if n not in PARAMS: ap.error(f'unknown parameter {n}')
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    sp = out / 'spsa_state.json'
    if sp.exists():
        st = json.loads(sp.read_text())
        if st['names'] != names: ap.error('state parameters differ from request')
    else:
        st = new_state(names, a.seed, a.A if a.A is not None else 0.1 * a.iters)
    if a.dry_run:
        opt = {n: PARAMS[n]['default'] + 0.15 * (PARAMS[n]['max'] - PARAMS[n]['min']) for n in names}
        ev = synthetic(names, opt, a.noise, st['seed'])
    else:
        if not a.engine: ap.error('--engine required unless --dry-run')
        ev = match_evaluator(a, out)
    stopf = Path(a.stop_file) if a.stop_file else out / 'STOP'
    csvp = out / 'spsa_log.csv'
    if not csvp.exists():
        csvp.write_text('k,score,' + ','.join(f'{n}_theta,{n}_plus,{n}_minus' for n in names) + '\n')
    t0 = time.time()
    while st['k'] < a.iters:
        if stopf.exists() or (a.time_budget and time.time() - t0 > a.time_budget):
            print('stopping (STOP file or time budget)'); break
        rec = run_iteration(st, st['k'], ev)
        if rec is None:
            print(f"iteration {st['k']} produced no result; stopping (rerun to repeat it)"); break
        save(sp, st)
        with open(csvp, 'a') as f:
            f.write(f"{rec['k']},{rec['score']:.4f}," + ','.join(f"{rec['theta'][n]:.2f},{rec['plus'][n]},{rec['minus'][n]}" for n in names) + '\n')
    res = result(st)
    (out / 'result.json').write_text(json.dumps(dict(candidate=res, iterations=st['k'], note='CANDIDATE only; confirm via fixed-sample SPRT')))
    print('iterations', st['k'], 'candidate', res)
    return st


if __name__ == '__main__':
    main()
