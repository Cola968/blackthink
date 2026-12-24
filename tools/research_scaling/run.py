#!/usr/bin/env python3
"""Data-scaling arms from a JSON recipe: build pack -> audit -> train -> export -> matches -> summary. Resumable.
usage: run.py RECIPE.json WORKDIR [--only NAME...] [--no-match]
Recipe: {"engine", "validation" (btd), "holdout" (dir), "defaults": {...}, "arms": {name: {...}}, "matches": [[cand, base, {"nodes"|"tc", "pairs"}]]}
Arm keys: sources [[glob, rows]] ; select "spread" (random over all games) | "dense" (whole games) ; visits (training positions seen, the fixed
budget; epochs = visits/rows) ; hidden, seeds, batch, lr ; init (arm name whose checkpoint starts this arm, same seed)."""
import argparse, glob, hashlib, json, math, os, subprocess, sys, time
from pathlib import Path
import numpy as np
from concurrent.futures import ThreadPoolExecutor
T = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(T))
import data_audit, holdout_manifest as hm  # noqa: E402,E401

DEFAULTS = dict(hidden=512, seeds=[1, 2], batch=8192, lr=1e-3, select='spread', visits=8_000_000, init=None, seed_data=1,
                arch=3, bucket_scheme=1, widen_from=None, exclude=None,
                extra=[], reuse=None, checkpoint='checkpoint.pt', average=None, extend=None, waive=[])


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
    if select.startswith('cap:'):   # at most K positions per game, games and positions at random
        k = int(select[4:])
        order = np.lexsort((rng.random(len(data)), game))
        g = game[order]
        start = np.flatnonzero(np.r_[True, g[1:] != g[:-1]])
        rank = np.arange(len(g)) - np.repeat(start, np.diff(np.r_[start, len(g)]))
        keep = order[rank < k]
        if rows > len(keep):
            raise SystemExit(f'need {rows} rows, only {len(keep)} with at most {k} per game')
        return data[np.sort(rng.choice(keep, rows, replace=False))]
    ids = rng.permutation(np.unique(game))
    order = np.empty(int(ids.max()) + 1, np.int64); order[ids] = np.arange(len(ids))
    return data[np.argsort(order[game], kind='stable')[:rows]]


def build_pack(path, arm, val, held):
    if (path / 'manifest.json').exists():
        return
    if arm['exclude']:   # rows disjoint (bt-canon-1) from another arm's training rows
        other = np.fromfile(path.parent / arm['exclude'] / 'train-000.btd', np.uint8).reshape(-1, 32)
        held = np.union1d(held, data_audit.canon(other))
    parts = []
    for pattern, rows in arm['sources']:
        data = load(pattern)
        data = data[~hm.excluded_mask(data, held)]
        parts.append(take(data, rows, arm['select'], arm['seed_data']))
    train = np.concatenate(parts)
    if arm['extend']:   # nested data: all rows of the parent pack plus further rows not in it
        parent = np.fromfile(path.parent / arm['extend'] / 'train-000.btd', np.uint8).reshape(-1, 32)
        rest = np.concatenate([load(pattern) for pattern, _ in arm['sources']])
        rest = rest[~hm.excluded_mask(rest, np.union1d(held, data_audit.canon(parent)))]
        total = sum(rows for _, rows in arm['sources'])
        train = np.concatenate([parent, take(rest, total - len(parent), arm['select'], arm['seed_data'])])
    path.mkdir(parents=True, exist_ok=True)
    files = []
    for name, split, a in (('train-000.btd', 'train', train), ('validation-000.btd', 'validation', val)):
        a.tofile(path / name)
        files.append(dict(file=name, split=split, rows=len(a), sha256=hashlib.sha256(a.tobytes()).hexdigest()))
    (path / 'manifest.json').write_text(json.dumps(dict(format='BTDATA1', record_bytes=32, files=files, status='RESEARCH_ONLY', recipe=arm), indent=1))
    report = data_audit.audit(path, limit=200_000, waive=arm['waive'])   # waived criteria stay recorded in audit.json
    (path / 'audit.json').write_text(json.dumps(report, indent=1))
    if report['fail']:
        (path / 'manifest.json').unlink()
        raise SystemExit(f'data audit failed for {path.name}: {report["fail"]}')


def train(work, name, arm, seed, threads):
    net = work / 'nets' / f'{name}-s{seed}.bnn'
    if net.exists():
        return
    started = time.time()
    if arm['reuse']:   # another net from a finished run: a different checkpoint (EMA, earlier epoch) or an average of epochs
        src, pack = work / 'runs' / f'{arm["reuse"]}-s{seed}', work / 'packs' / arm['reuse']
        ck = arm['checkpoint']
        if arm['average']:
            import torch
            states = [torch.load(src / f'epoch-{e:02d}.pt', map_location='cpu', weights_only=True) for e in arm['average']]
            mean = {k: sum(x['model'][k] for x in states) / len(states) if states[0]['model'][k].is_floating_point() else states[-1]['model'][k] for k in states[0]['model']}
            ck = f'avg-{name}.pt'
            torch.save(dict(states[-1], model=mean), src / ck)
        (work / 'runs' / f'{name}-s{seed}').mkdir(exist_ok=True)
        with (work / 'runs' / f'{name}-s{seed}.log').open('w') as o:
            subprocess.run([sys.executable, str(T / 'nnue_export.py'), '--run', str(src), '--pack', str(pack), '--out', str(net), '--report', str(net.with_suffix('.json')),
                            '--checkpoint', ck, '--fast-validation'], check=True, stdout=o, stderr=subprocess.STDOUT)
        return
    run, pack, log = work / 'runs' / f'{name}-s{seed}', work / 'packs' / name, work / 'runs' / f'{name}-s{seed}.log'
    rows = json.loads((pack / 'manifest.json').read_text())['files'][0]['rows']
    epochs = max(1, round(arm['visits'] / rows))
    env = dict(os.environ, OMP_NUM_THREADS=str(threads), MKL_NUM_THREADS=str(threads))
    subprocess.run(['rm', '-rf', str(run)], check=True)
    cmd = [sys.executable, str(T / 'nnue_train.py'), '--pack', str(pack), '--out', str(run), '--hidden', str(arm['hidden']), '--arch', str(arm['arch']), '--bucket-scheme', str(arm['bucket_scheme']), '--qat',
           '--wdl-lambda', '0', '--seed', str(seed), '--epochs', str(epochs), '--batch', str(arm['batch']), '--lr', str(arm['lr']), '--lr-final-ratio', '0.1', *arm['extra']]
    if arm['init']:
        cmd += ['--init-checkpoint', str(work / 'runs' / f'{arm["init"]}-s{seed}' / 'checkpoint.pt')]
    if arm['widen_from']:   # H768 v4: function-preserving widening of the narrower parent of the same seed
        init = work / 'init' / f'{name}-s{seed}.pt'
        subprocess.run([sys.executable, str(T / 'n7_h768v4_init.py'), '--parent', str(work / 'runs' / f'{arm["widen_from"]}-s{seed}' / 'checkpoint.pt'),
                        '--out', str(init), '--hidden', str(arm['hidden']), '--seed', str(seed)], check=True, env=env)
        cmd += ['--init-checkpoint', str(init)]
    with log.open('w') as o:
        subprocess.run(cmd, check=True, env=env, stdout=o, stderr=subprocess.STDOUT)
        subprocess.run([sys.executable, str(T / 'nnue_export.py'), '--run', str(run), '--pack', str(pack), '--out', str(net), '--report',
                        str(net.with_suffix('.json')), '--fast-validation'], check=True, env=env, stdout=o, stderr=subprocess.STDOUT)
    timing(work, 'train', f'{name}-s{seed}', started, rows=rows, epochs=epochs, visits=rows * epochs, hidden=arm['hidden'])


def timing(work, kind, name, started, **info):
    with (work / 'timing.jsonl').open('a') as o:
        o.write(json.dumps(dict(kind=kind, name=name, seconds=round(time.time() - started, 1), **info)) + '\n')


def panel(work, seed):
    """Opening panel of one seed. Seeds get disjoint start positions, so that pooled pairs never share an opening."""
    if seed not in (1, 2):
        raise SystemExit('opening panels exist for seeds 1 and 2 only')
    path = work / 'openings' / f's{seed}.txt'
    if not path.exists():
        import chess
        seen, books = set(), []
        for name in ('balanced_8ply.txt', 'balanced_8ply_confirm.txt'):
            lines = []
            for line in (T / 'openings' / name).read_text().splitlines():
                if not line.strip() or line.startswith('#'):
                    continue
                board = chess.Board()
                for move in line.split():
                    board.push_uci(move)
                if board.epd() not in seen:
                    seen.add(board.epd()); lines.append(line.strip())
            books.append(lines)
        path.parent.mkdir(exist_ok=True)
        for i, lines in enumerate(books, 1):
            (path.parent / f's{i}.txt').write_text('\n'.join(lines) + '\n')
    return path, len(path.read_text().splitlines())


def match(work, engine, cand, base, seed, opt, options=()):
    tag = f'{cand}-vs-{base}-{opt.get("tc") or opt.get("nodes")}-s{seed}'.replace('/', '_')
    log = work / 'match' / f'{tag}.log'
    if log.exists() and '\nfinal:' in '\n' + log.read_text():
        return
    budget = ['--tc', opt['tc']] if opt.get('tc') else ['--nodes', str(opt.get('nodes', 5000))]
    seeds = len(opt['seeds'])
    started = time.time()
    book, distinct = panel(work, seed)
    stop = ['--elo0', '0', '--elo1', '10'] if opt.get('sprt') else ['--no-sprt-stop']
    extra = [x for o in options for x in ('--cand-opt', o, '--base-opt', o)]
    with log.open('w') as o:
        subprocess.run([sys.executable, str(T / 'sprt.py'), '--candidate', engine, '--baseline', engine, '--cand-opt', f'EvalFile={work}/nets/{cand}-s{seed}.bnn',
                        '--base-opt', f'EvalFile={work}/nets/{base}-s{seed}.bnn', '--openings', str(book), *budget,
                        '--concurrency', str(2 if opt.get('tc') else 4), '--max-pairs', str(min(opt.get('pairs', 500) // seeds, distinct)), *stop, *extra,
                        '--state', str(work / 'match' / f'{tag}.jsonl')], check=True, stdout=o, stderr=subprocess.STDOUT)
    timing(work, 'match', tag, started)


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
    (work / f'summary-{recipe["name"]}.json').write_text(json.dumps(out, indent=1))
    for m in out['matches']:
        print(f"{m['cand']:>14} vs {m['base']:<14} [{m['budget']}] {m['elo']:+.1f} {m['ci']} pairs {m['pairs']} per seed {m['per_seed']}")


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('recipe', type=Path); p.add_argument('work', type=Path)
    p.add_argument('--only', nargs='*'); p.add_argument('--no-match', action='store_true'); p.add_argument('--threads', type=int, default=2); p.add_argument('--jobs', type=int, default=2, help='parallel trainings'); p.add_argument('--lr', type=float, help='default learning rate (arms with their own lr keep it)')
    a = p.parse_args(argv)
    recipe = json.loads(os.path.expandvars(a.recipe.read_text()))   # $VARS in the recipe: data locations
    recipe['name'] = a.recipe.stem
    work = a.work
    for d in ('packs', 'runs', 'nets', 'match', 'init'):
        (work / d).mkdir(parents=True, exist_ok=True)
    val = load(recipe['validation'])
    held = hm.load(recipe['holdout'], 'AB') if recipe.get('holdout') else np.empty(0, np.uint64)
    val = val[~hm.excluded_mask(val, held)]
    held = np.union1d(held, data_audit.canon(val))
    arms = {n: {**DEFAULTS, **({'lr': a.lr} if a.lr else {}), **recipe.get('defaults', {}), **v} for n, v in recipe['arms'].items() if not a.only or n in a.only}
    for name, arm in arms.items():
        if not arm['reuse']:
            build_pack(work / 'packs' / name, arm, val, held)
    # arms that start from another arm's checkpoint wait for the first wave
    for wave in (0, 1, 2):
        jobs = [(n, m, s) for n, m in arms.items() for s in m['seeds'] if (2 if m['reuse'] else int(bool(m['init'] or m['widen_from']))) == wave]
        with ThreadPoolExecutor(a.jobs) as pool:
            for _ in pool.map(lambda j: (print(f'train {j[0]} s{j[2]}', flush=True), train(work, j[0], j[1], j[2], a.threads)), jobs):
                pass
    for cand, base, opt in recipe['matches']:
        if a.no_match or (a.only and not (cand in a.only and base in a.only)):
            continue
        opt = dict(opt, seeds=[s for s in arms.get(cand, DEFAULTS)['seeds'] if (work / 'nets' / f'{base}-s{s}.bnn').exists()])
        for seed in opt['seeds']:
            print(f'match {cand} vs {base} s{seed}', flush=True)
            match(work, recipe['engine'], cand, base, seed, opt, recipe.get('options', ()))
    summary(work, recipe)


if __name__ == '__main__':
    main()
