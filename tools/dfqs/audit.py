#!/usr/bin/env python3
"""Phase 1: full audit of the training pool (all rows). Read-only. usage: audit.py [POOL]  -> gen2-run/n7/dfqs/audit.json
Provenance comes from the self-play run.json of each generation, matched to the pool shards by SHA-256. Nothing is estimated:
what is not recorded in the data is reported as not available."""
import hashlib, json, sys, time
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).parent))
import common as c

W = Path(c.W_DIR); R = W / 'gen2-run'; OUT = R / 'n7/dfqs'; CACHE = OUT / 'cache'
CHUNK = 500_000


def L(*a):
    print(time.strftime('%T'), *a, flush=True)


def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for block in iter(lambda: f.read(1 << 24), b''):
            h.update(block)
    return h.hexdigest()


def provenance(pool):
    man = json.loads((R / pool / 'manifest.json').read_text())
    gen_of = {}
    for m in R.glob('pack-auto-*-train/manifest.json'):
        for f in json.loads(m.read_text())['files']:
            if f['file'] == 'p0-train.btd':
                gen_of[f['sha256']] = int(m.parent.name.split('-')[2])
    shards = []
    for f in man['files']:
        g = gen_of.get(f['sha256'])
        if g is None and f['split'] == 'validation':
            g = int(pool.split('-')[2])
        e = dict(file=f['file'], split=f['split'], rows=f['rows'], sha256=f['sha256'], hash_verified=sha(R / pool / f['file']) == f['sha256'], generation=g)
        run = R / f'sp-auto-{g}/run.json'
        if run.exists():
            j = json.loads(run.read_text())
            e.update(teacher=Path(j['network']).name, teacher_sha256=j['network_sha256'], nodes=j['nodes'], games=j['games'], seed=j['seed'],
                     generator_sha256=j['engine_sha256'], random_plies=j['random_plies'], max_plies=j['max_plies'], sample_every=j['sample_every'])
        shards.append(e)
    return shards


def stats(path, keep):
    a = np.memmap(path, dtype=np.uint8, mode='r').reshape(-1, 32)
    n = len(a)
    res = dict(rows=n, phase=np.zeros(3, np.int64), result=np.zeros(3, np.int64), result_unknown=0, stm_black=0,
               score_abs=np.zeros(8, np.int64), castling_ambiguous=0, contradiction_400=0, decided_400=0, queens=np.zeros(3, np.int64))
    cal_edges = np.array([-32768, -600, -300, -150, -50, 50, 150, 300, 600, 32767])
    cal_n, cal_sum = np.zeros(9), np.zeros(9)
    h, hm, sig, pawn, score = [], [], [], [], []
    for i in range(0, n, CHUNK):
        x = np.array(a[i:i + CHUNK])
        b = c.boards(x); stm = x[:, 27]; s = c.scores(x).astype(np.int32); wdl = x[:, 26]; cnt = c.counts(b)
        pieces = (b != c.EMPTY).sum(1)
        res['phase'] += [(pieces >= 26).sum(), ((pieces >= 14) & (pieces < 26)).sum(), (pieces < 14).sum()]
        q = cnt[:, 4] + cnt[:, 10]
        res['queens'] += [(q == 0).sum(), (q == 1).sum(), (q >= 2).sum()]
        res['result'] += np.bincount(wdl[wdl < 3], minlength=3); res['result_unknown'] += int((wdl > 2).sum())
        res['stm_black'] += int(stm.sum())
        res['score_abs'] += np.histogram(np.abs(s), bins=[0, 20, 50, 100, 200, 400, 800, 2000, 40000])[0]
        res['castling_ambiguous'] += int(c.castling_ambiguous(b).sum())
        big = (np.abs(s) >= 400) & (wdl < 3)
        res['decided_400'] += int(big.sum())
        res['contradiction_400'] += int((big & (((s > 0) & (wdl == 0)) | ((s < 0) & (wdl == 2)))).sum())
        k = np.clip(np.searchsorted(cal_edges, s, side='right') - 1, 0, 8); ok = wdl < 3
        cal_n += np.bincount(k[ok], minlength=9); cal_sum += np.bincount(k[ok], weights=wdl[ok] / 2.0, minlength=9)
        hh = c.hash_boards(b, stm); h.append(hh)
        mb, ms = c.colour_mirror(b, stm); hm.append(np.minimum(hh, c.hash_boards(mb, ms)))
        sig.append(c.signature(cnt)); pawn.append(c.pawn_key(b)); score.append(c.scores(x).copy())
    out = {k: (v.tolist() if isinstance(v, np.ndarray) else v) for k, v in res.items()}
    out['mean_result_by_score_bin'] = dict(edges=cal_edges.tolist(), n=cal_n.astype(int).tolist(), mean=[float(s / m) if m else None for s, m in zip(cal_sum, cal_n)])
    keep['h'].append(np.concatenate(h)); keep['hm'].append(np.concatenate(hm)); keep['sig'].append(np.concatenate(sig))
    keep['pawn'].append(np.concatenate(pawn)); keep['score'].append(np.concatenate(score))
    return out


PARTS = 16


def load(files, key, part=None, by=None):
    """one partition of a key column, shard by shard from the cache files (memory mapped)"""
    out = []
    for f in files:
        v = np.load(CACHE / f'{f}.{key}.npy', mmap_mode='r')
        if part is None:
            out.append(np.array(v)); continue
        sel = np.load(CACHE / f'{f}.{by or key}.npy', mmap_mode='r')
        m = (np.asarray(sel).astype(np.uint64) * np.uint64(0x9E3779B97F4A7C15)) >> np.uint64(60) == np.uint64(part)
        out.append(np.asarray(v)[m])
    return np.concatenate(out)


def count_keys(files, key):
    counts = []
    for part in range(PARTS):
        counts.append(np.unique(load(files, key, part), return_counts=True)[1])
    n = np.concatenate(counts)
    n.sort(); n = n[::-1]; total = n.sum()
    return dict(distinct=int(len(n)), singletons=int((n == 1).sum()), top_share={str(k): round(float(n[:k].sum() / total), 4) for k in (1, 10, 100, 1000)},
                rows_in_keys_seen_under_100_times=round(float(n[n < 100].sum() / total), 4))


def main(pool):
    OUT.mkdir(parents=True, exist_ok=True); CACHE.mkdir(exist_ok=True)
    res = dict(pool=pool, provenance=provenance(pool), shards={})
    L('provenance done')
    for e in res['provenance']:
        name = e['file']; done = CACHE / f'{name}.stats.json'
        if not done.exists():                                   # resumable per shard
            k = {x: [] for x in ('h', 'hm', 'sig', 'pawn', 'score')}
            st = stats(R / pool / name, k)
            for x, v in k.items():
                np.save(CACHE / f'{name}.{x}.npy', v[0])
            done.write_text(json.dumps(st))
        res['shards'][name] = json.loads(done.read_text())
        L('scanned', name)
    train = [e['file'] for e in res['provenance'] if e['split'] == 'train']
    val = [e['file'] for e in res['provenance'] if e['split'] != 'train']
    val_h = load(val, 'h')
    sealed = R / 'n7/label-quality/set.npy'
    sealed_h = None
    if sealed.exists():
        x = np.load(sealed); sealed_h = c.hash_boards(c.boards(x), x[:, 27])
    rows = unique = largest = groups = dup_rows = quiet_groups = val_seen = sealed_seen = 0
    sds, quiet_sds = [], []
    for part in range(PARTS):
        h = load(train, 'h', part); s = load(train, 'score', part, by='h').astype(np.float64)
        order = np.argsort(h, kind='stable'); h = h[order]; s = s[order]
        start = np.flatnonzero(np.r_[True, h[1:] != h[:-1]]); size = np.diff(np.r_[start, len(h)])
        dup = size > 1
        mean = np.add.reduceat(s, start) / size
        sd = np.sqrt(np.maximum(np.add.reduceat(s * s, start) / size - mean ** 2, 0))
        rows += len(h); unique += len(start); largest = max(largest, int(size.max())); groups += int(dup.sum()); dup_rows += int(size[dup].sum())
        quiet = dup & (np.abs(mean) <= 400); quiet_groups += int(quiet.sum())
        sds.append(sd[dup].astype(np.float32)); quiet_sds.append(sd[quiet].astype(np.float32))
        u = h[start]
        val_seen += int(np.isin(val_h, u).sum())
        if sealed_h is not None:
            sealed_seen += int(np.isin(sealed_h, u).sum())
        L('duplicates part', part)
    sds, quiet_sds = np.concatenate(sds), np.concatenate(quiet_sds)
    res['train_rows'] = rows
    res['exact'] = dict(unique=unique, duplicate_share=round(1 - unique / rows, 5), largest_group=largest)
    res['label_consistency_duplicates'] = dict(groups=groups, rows=dup_rows, sd_cp_median=float(np.median(sds)), sd_cp_p90=float(np.quantile(sds, 0.9)),
                                               groups_below_400cp=quiet_groups, sd_cp_median_below_400cp=float(np.median(quiet_sds)),
                                               note='duplicates are mostly openings and basic endgames: not representative of all positions')
    res['overlap'] = dict(validation_rows=int(len(val_h)), validation_rows_seen_in_train=val_seen,
                          external_benchmark_games='not checked here (holdout); test set generation has not run')
    if sealed_h is not None:
        res['overlap'].update(sealed_label_set_rows_in_train=sealed_seen, sealed_label_set_rows=int(len(sealed_h)))
    um = 0
    for part in range(PARTS):
        um += len(np.unique(load(train, 'hm', part)))
    res['colour_mirror'] = dict(unique=um, additional_duplicate_share=round((unique - um) / rows, 5))
    L('mirror done')
    res['material'] = count_keys(train, 'sig'); L('material done')
    res['pawn_structures'] = count_keys(train, 'pawn'); L('pawns done')
    res['not_available'] = ['search depth per position', 'actual nodes per position', 'castling rights, en passant, half-move clock', 'tactical instability (needs re-search: see pilot)']
    (OUT / 'audit.json').write_text(json.dumps(res, indent=1), encoding='utf-8')
    L('audit written')


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else 'pack-auto-16-train-p4')
