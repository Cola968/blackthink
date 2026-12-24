#!/usr/bin/env python3
"""Frozen random order of the research pool for relabelling. usage: select_rows.py OUT POOL.btd... --holdout DIR
OUT/train.btd (random order over all games) and OUT/val.btd (positions of games with game_index % 100 == 0; never in train).
Accessible holdout positions and canonical duplicates (bt-canon-1) are removed. RESEARCH_ONLY."""
import argparse, hashlib, json, sys
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import data_audit, holdout_manifest as hm  # noqa: E402,E401
p = argparse.ArgumentParser(description=__doc__); p.add_argument('out', type=Path); p.add_argument('pools', nargs='+'); p.add_argument('--holdout', required=True); a = p.parse_args()
d = np.concatenate([np.fromfile(f, np.uint8).reshape(-1, 32) for f in sorted(a.pools)]); n0 = len(d)
held = hm.load(a.holdout, 'AB')
d = d[~hm.excluded_mask(d, held)]; n1 = len(d)
_, first = np.unique(data_audit.canon(d), return_index=True); d = d[np.sort(first)]; n2 = len(d)
game = d[:, 28:32].copy().view('<u4').reshape(-1); v = game % 100 == 0
rng = np.random.default_rng(20261224); tr, va = d[~v], d[v]
tr, va = tr[rng.permutation(len(tr))], va[rng.permutation(len(va))]
a.out.mkdir(parents=True, exist_ok=True); tr.tofile(a.out / 'train.btd'); va.tofile(a.out / 'val.btd')
info = dict(pool_rows=n0, after_holdout=n1, unique=n2, train=len(tr), val=len(va), **{f'{k}_sha256': hashlib.sha256((a.out / f'{k}.btd').read_bytes()).hexdigest() for k in ('train', 'val')})
(a.out / 'rows.json').write_text(json.dumps(info, indent=1)); print(info)
