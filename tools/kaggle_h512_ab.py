#!/usr/bin/env python3
"""Matched H512 A/B training (BT-A3, QAT) for Kaggle or any Linux box: e.g. teacher labels A against teacher labels B.

What it guarantees, and why:
  * holdout filter (tools/holdout_manifest.py, tiers A+B) on every input, before anything is trained; coverage is PARTIAL
  * ONE common validation pack for both arms (F5): val losses with different label sources are otherwise not comparable
  * validation positions (and their mirrors) are removed from both training sets (F5)
  * equal row counts per arm (seeded subsample), hence equal optimiser steps; --keep-all-rows switches that off
  * same seed, recipe and code for both arms; resumable (rerun the same command)
It does NOT measure playing strength and promotes nothing. With fewer than a few million rows an H512 net from random
initialisation says something about the labels (common val loss), nothing about Elo.

  python kaggle_h512_ab.py --arm A=packs/a --arm B=packs/b --eval-pack packs/ref200k --holdout docs/holdout/20261223 \\
      --out /kaggle/working/ab --seeds 6 7 --epochs 20 --device cuda --owner-approved-gpu
--eval-pack needs shards with split "validation"; the arm packs need split "train"."""
import argparse, hashlib, json, subprocess, sys
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import holdout_manifest as hm  # noqa: E402
import data_audit  # noqa: E402


def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for c in iter(lambda: f.read(1 << 20), b''):
            h.update(c)
    return h.hexdigest()


def read_pack(path, split):
    m = json.loads((path / 'manifest.json').read_text())
    if m.get('format') != 'BTDATA1' or m.get('record_bytes') != 32:
        raise SystemExit(f'{path}: not a BTDATA1 pack')
    parts = []
    for f in m['files']:
        if f['split'] != split:
            continue
        if sha(path / f['file']) != f['sha256'] or (path / f['file']).stat().st_size != 32 * f['rows']:
            raise SystemExit(f'{path}/{f["file"]}: checksum or size mismatch')
        parts.append(np.fromfile(path / f['file'], np.uint8).reshape(-1, 32))
    if not parts:
        raise SystemExit(f'{path}: no {split} shards')
    return np.concatenate(parts), sha(path / 'manifest.json')


def digests_of(rows, chunk=200000):
    return np.concatenate([hm.canon_digests(*hm.record_boards(rows[i:i + chunk])) for i in range(0, len(rows), chunk)])


def write_pack(path, train, val, info):
    path.mkdir(parents=True)
    files = []
    for name, split, a in (('train-00000.btd', 'train', train), ('validation-00000.btd', 'validation', val)):
        a.tofile(path / name)
        files.append(dict(file=name, split=split, rows=len(a), sha256=sha(path / name)))
    (path / 'manifest.json').write_text(json.dumps(dict(format='BTDATA1', record_bytes=32, files=files, built_from=info), indent=1, sort_keys=True))


def prepare(a, arms):
    packs = a.out / 'packs'
    if (a.out / 'data.json').exists():
        info = json.loads((a.out / 'data.json').read_text())
        if {k: sha(v / 'manifest.json') for k, v in arms.items()} != info['inputs'] or sha(a.eval_pack / 'manifest.json') != info['eval_input']:
            raise SystemExit('input packs differ from the ones this output directory was built from')
        return info
    if packs.exists():
        raise SystemExit(f'{packs} is incomplete from an earlier abort: remove it')
    held = hm.load(a.holdout, 'AB')
    val, eval_sha = read_pack(a.eval_pack, 'validation')
    val = val[~hm.excluded_mask(val, held)]
    val_d = digests_of(val)
    barred = np.union1d(held, val_d)
    train, info = {}, dict(inputs={}, eval_input=eval_sha, holdout_manifest_sha256=sha(a.holdout / 'manifest.json'),
                           holdout_coverage='PARTIAL', validation_rows=len(val), arms={})
    for name, path in arms.items():
        rows, info['inputs'][name] = read_pack(path, 'train')
        hold = hm.excluded_mask(rows, held)
        bad = hm.excluded_mask(rows, barred)
        train[name] = rows[~bad]
        info['arms'][name] = dict(input_rows=len(rows), removed_holdout=int(hold.sum()), removed_validation_overlap=int((bad & ~hold).sum()))
    n = min(map(len, train.values()))
    if n == 0 or len(val) == 0:
        raise SystemExit('nothing left after filtering')
    for name in arms:
        rows = train[name]
        if not a.keep_all_rows and len(rows) > n:
            rows = rows[np.sort(np.random.default_rng(20261223).permutation(len(rows))[:n])]
        info['arms'][name]['train_rows'] = len(rows)
        write_pack(packs / name, rows, val, dict(status='RESEARCH_ONLY', source_manifest_sha256=info['inputs'][name], eval_manifest_sha256=eval_sha))
        audit = data_audit.audit(packs / name, waive=a.waive_audit)
        info['arms'][name]['audit'] = dict(verdict=audit['verdict'], fail=audit['fail'], warnings=audit['warnings'])
        (a.out / f'audit-{name}.json').write_text(json.dumps(audit, indent=1))
    failed = {k: v['audit']['fail'] for k, v in info['arms'].items() if v['audit']['fail']}
    if failed:
        raise SystemExit(f'data audit failed, nothing trained (remove {packs} before retrying): {failed}')
    (a.out / 'data.json').write_text(json.dumps(info, indent=1))
    return info


def run(cmd, log):
    with open(log, 'a') as f:
        f.write('$ ' + ' '.join(map(str, cmd)) + '\n'); f.flush()
        rc = subprocess.run(list(map(str, cmd)), stdout=f, stderr=subprocess.STDOUT).returncode
    if rc:
        raise SystemExit(f'failed (rc {rc}), see {log}:\n' + Path(log).read_text()[-2000:])


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--arm', action='append', required=True, help='NAME=PACKDIR (give two or more)')
    p.add_argument('--eval-pack', type=Path, required=True); p.add_argument('--holdout', type=Path, required=True)
    p.add_argument('--out', type=Path, required=True); p.add_argument('--keep-all-rows', action='store_true')
    p.add_argument('--seeds', type=int, nargs='+', default=[6]); p.add_argument('--epochs', type=int, default=20)
    p.add_argument('--hidden', type=int, default=512); p.add_argument('--batch', type=int, default=0, help='0 = 16384, smaller for small data')
    p.add_argument('--lr', type=float, default=0.0, help='0 = 2e-4 with --init-checkpoint (AVG3 recipe), else 1e-3 (untested choice)')
    p.add_argument('--init-checkpoint', type=Path)
    p.add_argument('--waive-audit', nargs='*', default=[], help='data_audit criteria to downgrade to warnings, for deliberate experiments')
    p.add_argument('--arm-model', action='append', default=[], help='NAME=HIDDEN[:CHECKPOINT], overrides --hidden / --init-checkpoint for one arm (H768 v4 against H512)')
    p.add_argument('--device', default='cpu'); p.add_argument('--owner-approved-gpu', action='store_true')
    a = p.parse_args(argv)
    arms = {k: Path(v) for k, v in (x.split('=', 1) for x in a.arm)}
    if len(arms) < 2 or len(arms) != len(a.arm):
        raise SystemExit('need at least two arms with different names')
    models = {k: (a.hidden, a.init_checkpoint) for k in arms}
    for item in a.arm_model:
        name, spec = item.split('=', 1)
        if name not in models:
            raise SystemExit(f'--arm-model for unknown arm {name}')
        width, _, ck = spec.partition(':')
        models[name] = (int(width), Path(ck) if ck else None)
    if len({ck is None for _, ck in models.values()}) > 1:
        raise SystemExit('either every arm or no arm starts from a checkpoint')
    a.out.mkdir(parents=True, exist_ok=True)
    info = prepare(a, arms)
    rows = min(x['train_rows'] for x in info['arms'].values())
    batch = a.batch or max(256, min(16384, 1 << max(0, (rows // 64).bit_length() - 1)))
    lr = a.lr or (2e-4 if next(iter(models.values()))[1] else 1e-3)
    results = []
    for seed in a.seeds:
        for name in arms:
            run_dir = a.out / f'run-{name}-s{seed}'; pack = a.out / 'packs' / name; log = a.out / f'run-{name}-s{seed}.log'
            hidden, init = models[name]
            cmd = [sys.executable, '-u', HERE / 'nnue_train.py', '--pack', pack, '--out', run_dir, '--hidden', hidden, '--arch', 3,
                   '--bucket-scheme', 1, '--qat', '--wdl-lambda', 0.0, '--seed', seed, '--epochs', a.epochs, '--batch', batch,
                   *(['--allow-single-colour'] if 'side_to_move' in a.waive_audit else []), '--lr', lr, '--lr-final-ratio', 0.1, '--save-best', '--checkpoint-every', 1000, '--device', a.device]
            if init:
                cmd += ['--init-checkpoint', init]
            if a.owner_approved_gpu:
                cmd += ['--owner-approved-gpu']
            run(cmd, log)
            res = dict(arm=name, seed=seed, val_by_epoch=[r['val_loss'] for r in map(json.loads, (run_dir / 'metrics.jsonl').read_text().splitlines()) if 'val_loss' in r])
            for tag, ck in (('final', 'checkpoint.pt'), ('best', 'best.pt')):
                net = a.out / f'{name}-s{seed}-{tag}.bnn'
                run([sys.executable, '-u', HERE / 'nnue_export.py', '--run', run_dir, '--pack', pack, '--checkpoint', ck, '--out', net,
                     '--report', net.with_suffix('.json'), '--fast-validation'], log)
                res[tag] = dict(net=net.name, sha256=sha(net))
            results.append(res)
            (a.out / 'summary.json').write_text(json.dumps(dict(data=info, recipe=dict(batch=batch, lr=lr, epochs=a.epochs,
                models={k: dict(hidden=h, init_sha256=sha(c) if c else None) for k, (h, c) in models.items()}), results=results,
                status='RESEARCH_ONLY', strength_claim='none'), indent=1))
            print(f'{name} seed {seed}: final val {res["val_by_epoch"][-1]:.6f} best {min(res["val_by_epoch"]):.6f}', flush=True)


if __name__ == '__main__':
    main()
