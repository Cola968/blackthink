"""Build a clean, leak-free BTDATA1 pack.   usage: python -m dfu.pipeline CONFIG.json OUT_DIR

CONFIG: {"seed": int, "mirror_files": true, "min_changed_squares": 5 (0 = off), "cap_per_game": 0 (0 = off),
         "train_rows": 0 (0 = all), "value_share": 0.0, "partition_bits": 6, "chunk_rows": 1000000,
         "inputs": [{"path": ..., "split": "train"|"validation", "campaign_seed": int|null, "validation_percent": 10}],
         "exclude": [".btd or .hex files (holdouts, sealed sets, test sets)"]}
Output records are byte-identical copies of input records. OUT_DIR must not exist.
Rows are processed in chunks; a game cut by a chunk boundary is filtered as two games (rare, recorded as a limitation)."""
import json
import sys
from pathlib import Path

import numpy as np

from . import dedup, diversity, keys, manifest, records, scores

DEFAULTS = {'mirror_files': True, 'min_changed_squares': 5, 'cap_per_game': 0, 'train_rows': 0, 'value_share': 0.0,
            'partition_bits': 6, 'chunk_rows': 1_000_000}


def _exclusion_records(path):
    return keys.records_from_hex_keys(path) if str(path).endswith('.hex') else records.load(path)


def build(config, out):
    cfg = dict(DEFAULTS, **config)
    out = Path(out)
    if out.exists():
        raise FileExistsError(out)
    if not cfg.get('exclude'):
        raise ValueError('no exclusion files: refusing to build without holdout protection')
    out.mkdir(parents=True)
    part = dedup.Partitioner(out / 'scratch', cfg['partition_bits'])
    chunk = cfg['chunk_rows']
    stats, sources, excluded = [], [], []
    for path in cfg['exclude']:
        a = _exclusion_records(path)
        k = keys.canonical_keys(a, cfg['mirror_files'])
        part.add(k, dedup.EXCLUDE, 0, np.arange(len(k)))
        excluded.append({'name': Path(path).name, 'rows': len(a), 'sha256': manifest.sha256_file(path)})
    for src, spec in enumerate(cfg['inputs']):
        a = records.load(spec['path'])
        st = {'name': Path(spec['path']).name, 'split': spec['split'], 'rows': len(a), 'sha256': manifest.sha256_file(spec['path']),
              'qc_rejected': 0, 'near_or_cap_rejected': 0, 'game_method': [], 'split_violations': 0}
        if spec.get('campaign_seed') is not None:
            bad = records.split_violations(a, spec['campaign_seed'], spec.get('validation_percent', 10), spec['split'])
            if bad:
                raise ValueError(f"{spec['path']}: {len(bad)} games on the wrong side of the split, e.g. {bad[:5]}")
        for s in range(0, len(a), chunk):
            c = np.asarray(a[s:s + chunk])
            run, method = records.segment_games(c)
            flags = records.qc_flags(c)
            if method == 'game_index':
                flags |= records.flag_inconsistent_results(c, run)
            keep = flags == 0
            st['qc_rejected'] += int((~keep).sum())
            if spec['split'] == 'train':
                before = int(keep.sum())
                if cfg['min_changed_squares']:
                    idx = np.flatnonzero(keep)
                    keep[idx] = diversity.near_duplicate_filter(c[idx], run[idx], cfg['min_changed_squares'])
                if cfg['cap_per_game']:
                    keep = diversity.cap_per_game(keep, run, cfg['cap_per_game'])
                st['near_or_cap_rejected'] += before - int(keep.sum())
            idx = np.flatnonzero(keep)
            prio = dedup.VALIDATION if spec['split'] == 'validation' else dedup.TRAIN
            part.add(keys.canonical_keys(c[idx], cfg['mirror_files']), prio, src, s + idx)
            if method not in st['game_method']:
                st['game_method'].append(method)
        stats.append(st)
        sources.append(a)

    masks = [np.zeros(len(a), dtype=bool) for a in sources]
    for src, rows, _ in part.resolve():
        masks[src][rows.astype(np.intp)] = True
    for p in (out / 'scratch').glob('part-*.bin'):
        p.unlink()
    (out / 'scratch').rmdir()

    train = [i for i, s in enumerate(cfg['inputs']) if s['split'] == 'train']
    total_train = sum(int(masks[i].sum()) for i in train)
    if cfg['train_rows'] and cfg['train_rows'] < total_train:
        # Holds 8-byte keys and weights of all surviving train rows in RAM (about 3 GB at 1e8 rows including temporaries).
        rows = [np.flatnonzero(masks[i]) for i in train]
        k = np.concatenate([keys.canonical_keys(sources[i][r], cfg['mirror_files']) for i, r in zip(train, rows)])
        lv = np.ones(len(k))
        if cfg['value_share']:
            # Without static/deep scores only reliability and material rarity enter LV.
            rel, mat = [], []
            for i, r in zip(train, rows):
                c = np.asarray(sources[i])
                run, _ = records.segment_games(c)
                rel.append(scores.reliability(scores.signals(c, run))[r])
                mat.append(scores.material_signature(c[r]))
            lv = scores.learning_value(np.concatenate(rel), np.zeros(len(k)), scores.rarity(np.concatenate(mat)))
        chosen = np.zeros(len(k), dtype=bool)
        chosen[scores.mixed_sample(k, lv, cfg['train_rows'], cfg['seed'], cfg['value_share'])] = True
        at = 0
        for i, r in zip(train, rows):
            masks[i][r[~chosen[at:at + len(r)]]] = False
            at += len(r)

    files = []
    for split in ('train', 'validation'):
        name = f'{split}.btd'
        n = 0
        with open(out / name, 'xb') as f:
            for i, spec in enumerate(cfg['inputs']):
                if spec['split'] != split:
                    continue
                r = np.flatnonzero(masks[i])
                for s in range(0, len(r), chunk):
                    f.write(np.asarray(sources[i][r[s:s + chunk]]).tobytes())
                stats[i]['kept'] = len(r)
                n += len(r)
        files.append({'file': name, 'split': split, 'rows': n, 'sha256': manifest.sha256_file(out / name)})
    result = {'format': 'BTDATA1', 'record_bytes': 32, 'files': files,
              'dataforge_ultra': {'config': {k: cfg[k] for k in sorted(DEFAULTS)} | {'seed': cfg['seed']},
                                  'inputs': stats, 'exclude': excluded, 'code': manifest.code_hashes(), 'numpy': np.__version__}}
    manifest.write(out / 'manifest.json', result)
    return result


def main():
    cfg = json.loads(Path(sys.argv[1]).read_text(encoding='utf-8'))
    print(manifest.canonical(build(cfg, sys.argv[2])), end='')


if __name__ == '__main__':
    main()
