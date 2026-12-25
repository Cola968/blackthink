#!/usr/bin/env python3
"""Reproducible proof of one label file (RESEARCH_ONLY). usage: verify_rows.py SCRATCHPAD OUT.json
Checks: row source (re-derived from the pool), every row's binding to source and label parts, each part's shape/hash/time, re-evaluation of the
first and last row of every part plus a seeded sample with the teacher, duplicates, game split, overlap with every exclusion list found."""
import hashlib, json, subprocess, sys, tempfile, time
from pathlib import Path
import numpy as np
D = Path(__file__).resolve().parent; sys.path[:0] = [str(D), str(D.parent)]
import own_label as L, data_audit, holdout_manifest as hm  # noqa: E401,E402
S = Path(sys.argv[1]); G = S / 'gen17'; REPO = D.parents[1]; sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
rep = dict(started=time.strftime('%FT%TZ', time.gmtime()))
pool = sorted((S / 'scale').glob('pool*.btd')); rep['pool'] = {p.name: sha(p) for p in pool}
with tempfile.TemporaryDirectory(dir=S) as t:   # row selection from scratch
    subprocess.run([sys.executable, str(D / 'select_rows.py'), t, *map(str, pool), '--holdout', str(REPO / 'docs/holdout/20261223')], check=True, stdout=subprocess.DEVNULL)
    rep['source'] = dict(train=sha(G / 'rows/train.btd'), rederived=sha(Path(t) / 'train.btd'), val=sha(G / 'rows/val.btd'), val_rederived=sha(Path(t) / 'val.btd'))
rep['source']['reproduced'] = rep['source']['train'] == rep['source']['rederived'] and rep['source']['val'] == rep['source']['val_rederived']
src = np.memmap(G / 'rows/train.btd', np.uint8, 'r').reshape(-1, 32)
files = sorted((G / 'elite/d20').glob('part-?????.npy')); assert [int(f.stem[5:]) for f in files] == list(range(len(files)))
parts = [np.load(f) for f in files]; lab = np.concatenate(parts)
rep['parts'] = [dict(part=i, rows=len(a), dtype=str(a.dtype), columns=a.shape[1], sha256=sha(f), written=time.strftime('%FT%TZ', time.gmtime(f.stat().st_mtime))) for i, (f, a) in enumerate(zip(files, parts))]
rows = np.array(src[:len(lab)]); ok = (lab[:, 4] == 0) & (lab[:, 5] & 4 == 0)
rows[:, 24:26] = np.clip(lab[:, 0], -2000, 2000).astype('<i2').reshape(-1, 1).view(np.uint8); want = rows[ok]
got = np.fromfile(G / 'elite/t/d20full.btd', np.uint8).reshape(-1, 32)
rep['binding'] = dict(file_sha256=sha(G / 'elite/t/d20full.btd'), labelled=len(lab), dropped=int((~ok).sum()), rows=len(got), every_row_identical=bool(got.shape == want.shape and (got == want).all()))
TE = dict(build_wide=S / 'build-wide/blackthink', pgolto=S / 'speed/pgolto/blackthink'); net = G / 'nets/gen13-c0.bnn'
rep['teacher'] = dict(net_sha256=sha(net), nodes=20000, profile=['='.join(x) for x in L.PROFILE], hash_mb=2, threads=1,
                      binaries={k: dict(sha256=sha(v), built=time.strftime('%FT%TZ', time.gmtime(v.stat().st_mtime))) for k, v in TE.items()},
                      note='parts written before the pgolto build were labelled by build_wide, later ones by pgolto (chain night4.sh); nodes and binary are not stored inside the parts')
edge = [i for p in range(len(parts)) for i in (p * L.PART, p * L.PART + len(parts[p]) - 1)]
sample = np.random.default_rng(20261225).choice(len(lab), 744, replace=False)
idx = np.array(sorted(set(edge) | set(int(x) for x in sample))); rep['reeval'] = {}
for k, engine in TE.items():
    with tempfile.TemporaryDirectory(dir=S) as t:
        t = Path(t); np.save(t / 'idx.npy', idx); L.work((str(engine), str(net), G / 'rows/train.btd', t, 20000, 0, t / 'idx.npy'))
        res = np.load(t / 'part-00000.npy'); same = (res == lab[idx]).all(1)
    rep['reeval'][k] = dict(rows=len(idx), identical_all_columns=int(same.sum()), mismatching_rows=[int(x) for x in idx[~same][:20]])
key = data_audit.canon(got); uniq = np.unique(key); game = got[:, 28:32].copy().view('<u4').reshape(-1)
val = data_audit.canon(np.fromfile(G / 'elite/t/val20k.btd', np.uint8).reshape(-1, 32))
rep['separation'] = dict(canonical_duplicates=int(len(key) - len(uniq)), rows_from_validation_games=int((game % 100 == 0).sum()), canonical_overlap_with_val20k=int(np.isin(uniq, val).sum()))
rep['lists'] = {}
for tier in ('A', 'B'):
    held = hm.load(str(REPO / 'docs/holdout/20261223'), tier)
    rep['lists'][f'20261223 tier {tier}'] = int(hm.excluded_mask(got, held).sum())
for f in sorted(REPO.glob('docs/holdout/202612*/*.u64')):
    if f.parent.name != '20261223':
        v = np.fromfile(f, '<u8'); rep['lists'][f'{f.parent.name}/{f.name}'] = dict(keys=len(v), rows_hit=int(np.isin(key, v).sum()))
hit = np.zeros(len(got), bool)
for tier in ('A', 'B'): hit |= hm.excluded_mask(got, hm.load(str(REPO / 'docs/holdout/20261223'), tier))
for f in sorted(REPO.glob('docs/holdout/202612*/*.u64')):   # members-* list training members (for reconciliation), not exclusions
    if f.parent.name != '20261223' and not f.name.startswith('members-'): hit |= np.isin(key, np.fromfile(f, '<u8'))
got[~hit].tofile(G / 'elite/t/d20full-clean.btd')
rep['clean'] = dict(removed=int(hit.sum()), rows=int((~hit).sum()), sha256=sha(G / 'elite/t/d20full-clean.btd'))
rep['finished'] = time.strftime('%FT%TZ', time.gmtime())
Path(sys.argv[2]).write_text(json.dumps(rep, indent=1) + '\n')
print(json.dumps({k: v for k, v in rep.items() if k not in ('parts', 'pool')}, indent=1))
