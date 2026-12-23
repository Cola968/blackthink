#!/usr/bin/env python3
"""A/B/C packs from ONE set of self-play games (exported with every position): only the sampling rule differs.
A = (ply-8) % 4 == 0 (old default), B = (ply-8) % 5 == 0, C = random keep (hash), all cut to the same row count.
The validation pack comes from separate games with deeper search and is common to all arms.  usage: build_arms.py TRAIN_EXPORT VAL_EXPORT OUT HOLDOUT"""
import hashlib, json, sys
from pathlib import Path
import chess
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import data_audit, holdout_manifest as hm, nnue_pack, thin_pack  # noqa: E402,E401


def records(export):
    recs, plies = [], []
    for f in sorted(Path(export).glob('*.jsonl')):
        for line in f.open():
            r = json.loads(line)
            if r.get('score_cp') is None:
                continue
            recs.append(nnue_pack.pack_board(chess.Board(r['fen']), r['score_cp'], nnue_pack.wdl_of(r['result_stm']), r['game_index']))
            plies.append(r['ply'])
    return np.frombuffer(b''.join(recs), np.uint8).reshape(-1, 32).copy(), np.array(plies)


def write(path, train, val):
    path.mkdir(parents=True, exist_ok=True)
    files = []
    for name, split, a in (('train-000.btd', 'train', train), ('validation-000.btd', 'validation', val)):
        a.tofile(path / name)
        files.append(dict(file=name, split=split, rows=len(a), sha256=hashlib.sha256(a.tobytes()).hexdigest()))
    (path / 'manifest.json').write_text(json.dumps(dict(format='BTDATA1', record_bytes=32, files=files, status='RESEARCH_ONLY'), indent=1))


train_export, val_export, out, holdout = sys.argv[1:]
out = Path(out)
held = hm.load(holdout, 'AB')
val, _ = records(val_export)
val = val[~hm.excluded_mask(val, held)]
train, ply = records(train_export)
keep = ~hm.excluded_mask(train, np.union1d(held, data_audit.canon(val)))
train, ply = train[keep], ply[keep]
arms = {'A': train[(ply - 8) % 4 == 0], 'B': train[(ply - 8) % 5 == 0], 'C': train[thin_pack.keep_mask(train, 0.22, 7)]}
n = min(map(len, arms.values()))
info = dict(all_positions=len(train), validation=len(val), rows_per_arm=n)
for name, a in arms.items():
    a = a[np.sort(np.random.default_rng(5).choice(len(a), n, replace=False))]
    write(out / name, a, val)
    r = data_audit.audit(out / name)
    info[name] = dict(black_to_move=r['splits']['train']['black_to_move'], mean_score=r['splits']['train']['score']['mean'], verdict=r['verdict'], fail=r['fail'])
    (out / f'audit-{name}.json').write_text(json.dumps(r, indent=1))
(out / 'arms.json').write_text(json.dumps(info, indent=1))
print(json.dumps(info))
