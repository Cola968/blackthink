#!/usr/bin/env python3
"""Controlled continuation of the MAX-A2 champion net on the owner's PC: old labels vs 40k labels vs an optimised recipe.
RESEARCH_ONLY: the champion files are only read; nothing is installed, promoted or made a default.

  python tools/local_champion_ab.py --champion-net h512-n7a-g14m-avg3.bnn --champion-pt avg3.pt --engine blackthink.exe \
      --holdout-report recheck.json --arm A-old=PACK_A --arm B-40k=PACK_B [--arm C-new=PACK_C] --out champion-ab \
      --device cuda --owner-approved-gpu

A and B must hold the same positions in the same order; only the labels may differ. recheck.json is the output of
tools/holdout_recheck.py over exactly these packs and must say PASS. Resumable. Every arm is matched against the
unchanged champion at fixed nodes and under time control; a candidate whose 95 % interval is not above zero in both is
reported as KEEP_CHAMPION."""
import argparse, hashlib, json, subprocess, sys
from pathlib import Path
import numpy as np

T = Path(__file__).resolve().parent
sys.path.insert(0, str(T))
sys.path.insert(0, str(T / "research_scaling"))
from run import pooled  # noqa: E402

CHAMPION = {'net': '49aef5912e8801ee738cb8a99f809ff11500dcd597244f4df16d8ccd036cdd22',
            'pt': '6848393f71e8fb7eb8db2d39cce7796a29751ea42fa979f5eff3a4535bd03e1f'}
OPTIONS = ['PawnHist=1', 'ContHist=1', 'CaptHist=1', 'BadCaptOrder=2', 'IIR=1', 'TTEval=2', 'Razor=1', 'LmrAdapt=1', 'LmrHist=1', 'HistPrune=1', 'FutLmr=1']


def sha(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for block in iter(lambda: f.read(1 << 20), b''):
            h.update(block)
    return h.hexdigest()


def check_inputs(a, arms):
    got = {'net': sha(a.champion_net), 'pt': sha(a.champion_pt)}
    if got != CHAMPION and not a.test_stand_in:
        raise SystemExit(f'not the documented champion files: {got}')
    report = json.loads(a.holdout_report.read_text())
    if not a.test_stand_in:
        if report['status'] != 'PASS':
            raise SystemExit(f'holdout re-check is {report["status"]}, not PASS')
        checked = {p['manifest_sha256'] for p in report['packs']}
        unchecked = [n for n, p in arms.items() if sha(p / 'manifest.json') not in checked]
        if unchecked:
            raise SystemExit(f'packs not covered by the holdout report: {unchecked}')
    if {'A-old', 'B-40k'} <= set(arms):   # positions identical, labels free: bytes 0..23 and 27 are board and side to move
        x, y = (np.concatenate([np.fromfile(f, np.uint8) for f in sorted(arms[n].glob('train-*.btd'))]).reshape(-1, 32) for n in ('A-old', 'B-40k'))
        board = list(range(24)) + [27]
        if x.shape != y.shape or not np.array_equal(x[:, board], y[:, board]):
            raise SystemExit('A-old and B-40k do not hold the same positions in the same order')
    return got


def preflight(a, arms):
    """Engine loads the champion net; optional Python/engine parity; no duplicate training positions inside a pack."""
    from sprt import check_nets_load
    import data_audit
    check_nets_load(str(a.engine), ['EvalFile=' + str(a.champion_net.resolve())])
    if a.parity_dump:
        subprocess.run([sys.executable, str(a.parity_test), str(a.parity_dump), str(T), str(a.champion_net)], check=True)
    for name, pack in arms.items():
        rec = np.concatenate([np.fromfile(f, np.uint8) for f in sorted(pack.glob('train-*.btd'))]).reshape(-1, 32)
        share = 1 - len(np.unique(data_audit.canon(rec))) / len(rec)
        print(f'preflight {name}: {len(rec)} rows, canonical duplicate share {share:.2%}')
        if share > a.max_duplicates:
            raise SystemExit(f'{name}: duplicate share {share:.2%} above the limit')


def run(cmd, log):
    with log.open('w') as o:
        subprocess.run([str(c) for c in cmd], check=True, stdout=o, stderr=subprocess.STDOUT)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for name in ('champion-net', 'champion-pt', 'engine', 'holdout-report', 'out'):
        p.add_argument('--' + name, required=True, type=Path)
    p.add_argument('--arm', action='append', required=True, help='NAME=PACK_DIR')
    p.add_argument('--arm-init', action='append', default=[], help='NAME=none (train from scratch) or NAME=checkpoint.pt (e.g. a pretrained net); default: the champion checkpoint')
    p.add_argument('--seeds', type=int, nargs='+', default=[6, 7])
    p.add_argument('--epochs', type=int, default=16); p.add_argument('--checkpoints', type=int, nargs='+', default=[4, 8, 16])
    p.add_argument('--openings', type=Path, default=T / 'openings/balanced_8ply.txt', help='fresh openings for the primary test'); p.add_argument('--hash', type=int, default=64); p.add_argument('--lr', type=float, default=5e-5)
    p.add_argument('--batch', type=int, default=16384); p.add_argument('--device', default='cpu')
    p.add_argument('--owner-approved-gpu', action='store_true')
    p.add_argument('--pairs', type=int, default=1000); p.add_argument('--nodes', type=int, default=25000); p.add_argument('--tc', default='10+0.1')
    p.add_argument('--concurrency', type=int, default=4); p.add_argument('--option', action='append', help='engine option (default: MAX-A2 set)')
    p.add_argument('--parity-dump', type=Path, help='parity_dump binary: also require zero Python/engine mismatches')
    p.add_argument('--parity-test', type=Path, help='tests/test_parity_games.py of the engine source')
    p.add_argument('--max-duplicates', type=float, default=0.02)
    p.add_argument('--test-stand-in', action='store_true', help='dry run with any net as stand-in; the result is marked as not about the champion')
    a = p.parse_args()
    arms = {n: Path(d) for n, d in (x.split('=', 1) for x in a.arm)}
    inits = dict(x.split('=', 1) for x in a.arm_init)
    before = check_inputs(a, arms)
    preflight(a, arms)
    a.out.mkdir(parents=True, exist_ok=True)
    options = a.option or OPTIONS
    options = options + [f'Hash={a.hash}', 'Threads=1']
    results, selected = [], {}

    def match(label, cand, base, kind, seed):
        budget = ['--nodes', a.nodes] if kind == 'nodes' else ['--tc', a.tc]
        log, state = a.out / f'match-{label}-{kind}-s{seed}.log', a.out / f'match-{label}-{kind}-s{seed}.jsonl'
        if not (log.exists() and '\nfinal:' in '\n' + log.read_text()):
            extra = [x for o in options for x in ('--cand-opt', o, '--base-opt', o)]
            run([sys.executable, T / 'sprt.py', '--candidate', a.engine, '--baseline', a.engine, '--cand-opt', f'EvalFile={cand}',
                 '--base-opt', f'EvalFile={base}', '--openings', a.openings, *budget, '--concurrency', a.concurrency if kind == 'nodes' else max(1, a.concurrency // 2),
                 '--max-pairs', a.pairs // len(a.seeds), '--no-sprt-stop', *extra, '--state', state], log)
        return state

    for name, pack in arms.items():
        dev = {}
        for seed in a.seeds:   # one run per seed with one common learning-rate schedule; the checkpoints are points on it
            tag = f'{name}-s{seed}'
            run_dir = a.out / tag
            if not (run_dir / f'epoch-{a.epochs:02d}.pt').exists():
                cmd = [sys.executable, T / 'nnue_train.py', '--pack', pack, '--out', run_dir, '--hidden', 512, '--arch', 3, '--bucket-scheme', 1, '--qat',
                       '--wdl-lambda', 0, '--seed', seed, '--epochs', a.epochs, '--batch', a.batch, '--lr', a.lr, '--lr-final-ratio', 0.1, '--save-every-epoch',
                       '--device', a.device] + (['--owner-approved-gpu'] if a.owner_approved_gpu else [])
                init = inits.get(name, a.champion_pt)
                if str(init) != 'none':
                    cmd += ['--init-checkpoint', init]
                run(cmd, a.out / f'train-{tag}.log')
            metrics = [json.loads(line) for line in (run_dir / 'metrics.jsonl').read_text().splitlines()]
            for e in a.checkpoints:
                dev.setdefault(e, []).append([m['val_loss'] for m in metrics if m.get('epoch') == e and 'val_loss' in m][-1])
                net = a.out / f'{tag}-e{e}.bnn'
                if not net.exists():
                    run([sys.executable, T / 'nnue_export.py', '--run', run_dir, '--pack', pack, '--out', net, '--report', a.out / f'{tag}-e{e}.json',
                         '--checkpoint', f'epoch-{e:02d}.pt', '--fast-validation'], a.out / f'export-{tag}-e{e}.log')
        best = min(dev, key=lambda e: sum(dev[e]))   # chosen on validation loss only, then frozen
        selected[name] = dict(epoch=best, dev_loss={e: v for e, v in dev.items()})
        (a.out / 'selection.json').write_text(json.dumps(selected, indent=1))
    low, high = min(a.checkpoints), max(a.checkpoints)
    for name in arms:
        e = selected[name]['epoch']
        for kind in ('tc', 'nodes'):   # primary: selected candidate against the unchanged champion under time control
            states = [match(f'{name}-e{e}', a.out / f'{name}-s{s}-e{e}.bnn', a.champion_net, kind, s) for s in a.seeds]
            results.append(dict(arm=name, epoch=e, comparison='vs champion', budget=kind, **pooled(states)))
        states = [match(f'{name}-e{high}-vs-e{low}', a.out / f'{name}-s{s}-e{high}.bnn', a.out / f'{name}-s{s}-e{low}.bnn', 'nodes', s) for s in a.seeds]
        results.append(dict(arm=name, comparison=f'epoch {high} vs {low}', budget='nodes', **pooled(states)))
    after = {'net': sha(a.champion_net), 'pt': sha(a.champion_pt)}
    verdict = {n: ('CANDIDATE_FOR_OWNER_REVIEW' if all(r['ci'][0] > 0 for r in results if r['arm'] == n and r['comparison'] == 'vs champion') else 'KEEP_CHAMPION') for n in arms}
    out = dict(status='RESEARCH_ONLY', about_champion=not a.test_stand_in, champion_unchanged=before == after, champion=after,
               engine_sha256=sha(a.engine), arm_init={n: str(inits.get(n, 'champion')) for n in arms}, results=results, verdict=verdict,
               note='Intervals are per arm and not corrected for testing several arms; confirm a candidate with fresh openings and a new seed.')
    (a.out / 'report.json').write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))


if __name__ == '__main__':
    main()
