#!/usr/bin/env python3
"""Data-scaling arms from a JSON recipe: build pack -> audit -> train -> export -> matches -> summary. Resumable.
usage: run.py RECIPE.json WORKDIR [--only NAME...] [--no-match]
Recipe: {"engine", "validation" (btd), "holdout" (dir), "defaults": {...}, "arms": {name: {...}}, "matches": [[cand, base, {"nodes"|"tc", "pairs"}]]}
Arm keys: sources [[glob, rows]] ; select "spread" (random over all games) | "dense" (whole games) ; visits (training positions seen, the fixed
budget; epochs = visits/rows) ; hidden, seeds, batch, lr ; init (arm name whose checkpoint starts this arm, same seed)."""
import argparse, glob, hashlib, json, math, os, subprocess, sys
from pathlib import Path
import numpy as np
T = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(T))
import data_audit, holdout_manifest as hm  # noqa: E402,E401

DEFAULTS = dict(hidden=512, seeds=[1, 2], batch=8192, lr=1e-3, select='spread', visits=8_000_000, init=None, seed_data=1)


def load(pattern):
    files = sorted(glob.glob(pattern))
    if not files:
        raise SystemExit(f'no data matches {pattern}')
    return np.concatenate([np.fromfile(f, np.uint8) for f in files]).reshape(-1, 32)


def take(data, rows, select, seed):
    if rows > len(data):
        raise SystemExit(f'need {rows} rows, have {len(data)}')
    rng = np.random.default_rng(seed)
    if select == 'spread':
        return data[np.sort(rng.choice(len(data), rows, replace=False))]
    game = data[:, 28:32].copy().view('<u4').reshape(-1)
    ids = rng.permutation(np.unique(game))
    order = np.empty(int(ids.max()) + 1, np.int64); order[ids] = np.arange(len(ids))
    return data[np.argsort(order[game], kind='stable')[:rows]]


def build_pack(path, arm, val, held):
    if (path / 'manifest.json').exists():
        return
    parts = []
    for pattern, rows in arm['sources']:
        data = load(pattern)
        data = data[~hm.excluded_mask(data, held)]
        parts.append(take(data, rows, arm['select'], arm['seed_data']))
    train = np.concatenate(parts)
    path.mkdir(parents=True, exist_ok=True)
    files = []
    for name, split, a in (('train-000.btd', 'train', train), ('validation-000.btd', 'validation', val)):
        a.tofile(path / name)
        files.append(dict(file=name, split=split, rows=len(a), sha256=hashlib.sha256(a.tobytes()).hexdigest()))
    (path / 'manifest.json').write_text(json.dumps(dict(format='BTDATA1', record_bytes=32, files=files, status='RESEARCH_ONLY', recipe=arm), indent=1))
    report = data_audit.audit(path, limit=200_000)
    (path / 'audit.json').write_text(json.dumps(report, indent=1))
    if report['fail']:
        (path / 'manifest.json').unlink()
        raise SystemExit(f'data audit failed for {path.name}: {report["fail"]}')


def train(work, name, arm, seed, threads):
    net = work / 'nets' / f'{name}-s{seed}.bnn'
    if net.exists():
        return
    run, pack, log = work / 'runs' / f'{name}-s{seed}', work / 'packs' / name, work / 'runs' / f'{name}-s{seed}.log'
    rows = json.loads((pack / 'manifest.json').read_text())['files'][0]['rows']
    epochs = max(1, round(arm['visits'] / rows))
    env = dict(os.environ, OMP_NUM_THREADS=str(threads), MKL_NUM_THREADS=str(threads))
    subprocess.run(['rm', '-rf', str(run)], check=True)
    cmd = [sys.executable, str(T / 'nnue_train.py'), '--pack', str(pack), '--out', str(run), '--hidden', str(arm['hidden']), '--arch', '1', '--qat',
           '--wdl-lambda', '0', '--seed', str(seed), '--epochs', str(epochs), '--batch', str(arm['batch']), '--lr', str(arm['lr']), '--lr-final-ratio', '0.1']
    if arm['init']:
        cmd += ['--init-checkpoint', str(work / 'runs' / f'{arm["init"]}-s{seed}' / 'checkpoint.pt')]
    with log.open('w') as o:
        subprocess.run(cmd, check=True, env=env, stdout=o, stderr=subprocess.STDOUT)
        subprocess.run([sys.executable, str(T / 'nnue_export.py'), '--run', str(run), '--pack', str(pack), '--out', str(net), '--report',
                        str(net.with_suffix('.json')), '--fast-validation'], check=True, env=env, stdout=o, stderr=subprocess.STDOUT)


def match(work, engine, cand, base, seed, opt):
    tag = f'{cand}-vs-{base}-{opt.get("tc") or opt.get("nodes")}-s{seed}'.replace('/', '_')
    log = work / 'match' / f'{tag}.log'
    if log.exists() and '\nfinal:' in '\n' + log.read_text():
        return
    budget = ['--tc', opt['tc']] if opt.get('tc') else ['--nodes', str(opt.get('nodes', 5000))]
    seeds = len(opt['seeds'])
    with log.open('w') as o:
        subprocess.run([sys.executable, str(T / 'sprt.py'), '--candidate', engine, '--baseline', engine, '--cand-opt', f'EvalFile={work}/nets/{cand}-s{seed}.bnn',
                        '--base-opt', f'EvalFile={work}/nets/{base}-s{seed}.bnn', '--openings', str(T / 'openings/balanced_8ply.txt'), *budget,
                        '--concurrency', str(2 if opt.get('tc') else 4), '--max-pairs', str(opt.get('pairs', 500) // seeds), '--no-sprt-stop',
                        '--state', str(work / 'match' / f'{tag}.jsonl')], check=True, stdout=o, stderr=subprocess.STDOUT)


def elo(score):
    score = min(max(score, 1e-6), 1 - 1e-6)
    return -400 * math.log10(1 / score - 1)


def pooled(states):
    penta = [0] * 5
    per = []
    for s in states:
        one = [0] * 5
        for line in s.open():
            one[json.loads(line)['penta']] += 1
        per.append(round(elo(sum(i * c for i, c in enumerate(one)) / (4 * sum(one))), 1))
        penta = [a + b for a, b in zip(penta, one)]
    n = sum(penta)
    mean = sum(i / 4 * c for i, c in enumerate(penta)) / n
    se = math.sqrt(sum(c * (i / 4 - mean) ** 2 for i, c in enumerate(penta)) / n / n)
    return dict(pairs=n, elo=round(elo(mean), 1), ci=[round(elo(mean - 1.96 * se), 1), round(elo(mean + 1.96 * se), 1)], per_seed=per)


def summary(work, recipe):
    out = dict(arms={}, matches=[])
    for name in recipe['arms']:
        for net in sorted((work / 'nets').glob(f'{name}-s*.json')):
            run = work / 'runs' / net.stem
            losses = [line for line in (work / 'runs' / f'{net.stem}.log').read_text().splitlines() if 'val_loss' in line]
            out['arms'][net.stem] = dict(last=losses[-1] if losses else None, run=run.name)
    for cand, base, opt in recipe['matches']:
        key = str(opt.get('tc') or opt.get('nodes', 5000))
        states = sorted((work / 'match').glob(f'{cand}-vs-{base}-{key}-s*.jsonl'.replace('/', '_')))
        if states:
            out['matches'].append(dict(cand=cand, base=base, budget=key, **pooled(states)))
    (work / 'summary.json').write_text(json.dumps(out, indent=1))
    for m in out['matches']:
        print(f"{m['cand']:>14} vs {m['base']:<14} [{m['budget']}] {m['elo']:+.1f} {m['ci']} pairs {m['pairs']} per seed {m['per_seed']}")


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('recipe', type=Path); p.add_argument('work', type=Path)
    p.add_argument('--only', nargs='*'); p.add_argument('--no-match', action='store_true'); p.add_argument('--threads', type=int, default=4)
    a = p.parse_args(argv)
    recipe = json.loads(os.path.expandvars(a.recipe.read_text()))   # $VARS in the recipe: data locations
    work = a.work
    for d in ('packs', 'runs', 'nets', 'match'):
        (work / d).mkdir(parents=True, exist_ok=True)
    val = load(recipe['validation'])
    held = hm.load(recipe['holdout'], 'AB') if recipe.get('holdout') else np.empty(0, np.uint64)
    val = val[~hm.excluded_mask(val, held)]
    held = np.union1d(held, data_audit.canon(val))
    arms = {n: {**DEFAULTS, **recipe.get('defaults', {}), **v} for n, v in recipe['arms'].items() if not a.only or n in a.only}
    for name, arm in arms.items():
        build_pack(work / 'packs' / name, arm, val, held)
        for seed in arm['seeds']:
            print(f'train {name} s{seed}', flush=True)
            train(work, name, arm, seed, a.threads)
    for cand, base, opt in recipe['matches']:
        if a.no_match or (a.only and not (cand in a.only and base in a.only)):
            continue
        opt = dict(opt, seeds=[s for s in arms.get(cand, DEFAULTS)['seeds'] if (work / 'nets' / f'{base}-s{s}.bnn').exists()])
        for seed in opt['seeds']:
            print(f'match {cand} vs {base} s{seed}', flush=True)
            match(work, recipe['engine'], cand, base, seed, opt)
    summary(work, recipe)


if __name__ == '__main__':
    main()
