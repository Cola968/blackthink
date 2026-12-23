#!/usr/bin/env python3
"""Relabel 1,000,000 pool positions with 10,000 nodes (owner approval 2026-12-23, within the thermal limits).
  set      uniform over the pool's training rows; castling-ambiguous rows, positions of the validation shard and of the sealed
           label set are excluded (clean holdout)
  labels   strongest verified configuration (MAX-A2 build, Mirror AVG3), one thread per engine, resumable in chunks of 2,000
  output   two packs with IDENTICAL positions: pack-qs-old1m (stored labels) and pack-qs-10k1m (new labels); both use the same
           cleaned validation shard. Rows whose new label is a mate score are dropped from both. Originals stay untouched.
usage: relabel.py [--positions N] [--workers W] [--out DIR] [--after-training]"""
import hashlib, json, sys, threading, time
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).parent))
import common as c
import pilot

W = Path(c.W_DIR); R = W / 'gen2-run'; POOL = R / 'pack-auto-16-train-p4'
sys.path.insert(0, str(W / 'bt-nr/tools'))
NODES, CHUNK = 10000, 2000
arg = lambda name, default: sys.argv[sys.argv.index(name) + 1] if name in sys.argv else default


def L(out, m):
    with open(out / 'relabel.log', 'a', encoding='utf-8') as f:
        f.write(time.strftime('%F %T ') + m + '\n')


def keys(a):
    return c.hash_boards(c.boards(a), a[:, 27])


def build_set(out, n):
    f = out / 'set.npy'
    if f.exists():
        return np.load(f, mmap_mode='r')
    man = json.loads((POOL / 'manifest.json').read_text())['files']
    train = [x for x in man if x['split'] == 'train']; total = sum(x['rows'] for x in train)
    val = np.concatenate([np.array(np.memmap(POOL / x['file'], dtype=np.uint8, mode='r').reshape(-1, 32)) for x in man if x['split'] != 'train'])
    sealed = np.load(R / 'n7/label-quality/set.npy')
    block = np.sort(np.concatenate([keys(val[i:i + 500000]) for i in range(0, len(val), 500000)] + [keys(sealed)]))
    rng = np.random.default_rng(20261225); parts = []
    for x in train:
        a = np.memmap(POOL / x['file'], dtype=np.uint8, mode='r').reshape(-1, 32)
        k = min(len(a), int(n * x['rows'] / total * 1.5) + 100)
        r = np.array(a[np.sort(rng.choice(len(a), k, replace=False))])
        keep = np.zeros(len(r), bool)
        for i in range(0, len(r), 200000):
            part = r[i:i + 200000]
            keep[i:i + 200000] = ~c.castling_ambiguous(c.boards(part)) & ~np.isin(keys(part), block)
        r = r[keep]
        parts.append(r[:int(round(n * x['rows'] / total))])
    s = np.concatenate(parts)
    s = s[rng.permutation(len(s))]
    np.save(f, s)
    # cleaned validation shard: rows whose position also occurs in training are removed
    train_h = np.sort(np.concatenate([np.load(R / f"n7/dfqs/cache/{x['file']}.h.npy") for x in train]))
    vh = np.concatenate([keys(val[i:i + 500000]) for i in range(0, len(val), 500000)])
    at = np.minimum(np.searchsorted(train_h, vh), len(train_h) - 1)
    clean = val[train_h[at] != vh]
    clean.tofile(out / 'validation-clean.btd')
    L(out, f'set: {len(s)} positions; validation {len(val)} -> {len(clean)} without training positions')
    return np.load(f, mmap_mode='r')


def label(out, s, workers):
    (out / 'chunks').mkdir(exist_ok=True)
    todo = iter([i for i in range(0, len(s), CHUNK) if not (out / 'chunks' / f'{i:08d}.npy').exists()])
    lock = threading.Lock(); t0 = time.time(); count = [0]

    def work():
        e = pilot.Engine()
        while True:
            with lock:
                start = next(todo, None)
            if start is None:
                break
            part = np.array(s[start:start + CHUNK]); b = c.boards(part)
            cp = np.array([e.search(c.fen(b[i], int(part[i, 27])), NODES)['cp'] for i in range(len(part))], np.int32)
            tmp = out / 'chunks' / f'{start:08d}.tmp.npy'
            np.save(tmp, cp); tmp.replace(out / 'chunks' / f'{start:08d}.npy')
            with lock:
                count[0] += len(part)
                if (start // CHUNK) % 25 == 0:
                    L(out, f'labelled {count[0]} in {time.time() - t0:.0f} s ({count[0] / (time.time() - t0):.0f}/s)')
        e.send('quit')

    threads = [threading.Thread(target=work) for _ in range(workers)]
    for t in threads: t.start()
    for t in threads: t.join()


def packs(out, s):
    cp = np.concatenate([np.load(out / 'chunks' / f'{i:08d}.npy') for i in range(0, len(s), CHUNK)])
    assert len(cp) == len(s), 'labels incomplete'
    keep = np.abs(cp) < 29000
    old = np.array(s)[keep]
    new = old.copy()
    new[:, 24:26] = np.ascontiguousarray(cp[keep].astype(np.int16)).view(np.uint8).reshape(-1, 2)
    val = (out / 'validation-clean.btd').read_bytes()
    for name, a in (('old1m', old), ('10k1m', new)):
        d = out / f'pack-qs-{name}'; d.mkdir(exist_ok=True)
        files = []
        for fname, data, split in (('p0-train.btd', a.tobytes(), 'train'), ('p0-validation.btd', val, 'validation')):
            (d / fname).write_bytes(data)
            files.append(dict(file=fname, rows=len(data) // 32, sha256=hashlib.sha256(data).hexdigest(), split=split))
        (d / 'manifest.json').write_text(json.dumps(dict(format='BTDATA1', record_bytes=32, files=files, source=str(POOL.name), labels=name,
                                                         nodes=NODES if name == '10k1m' else 'as stored', dropped_mate_rows=int((~keep).sum()),
                                                         status='quarantine-own-selfplay', release_approved=False), indent=1))
    L(out, f'packs written: {int(keep.sum())} rows each, {int((~keep).sum())} mate rows dropped')


def main():
    out = Path(arg('--out', str(R / 'n7/dfqs/relabel-10k-1m'))); out.mkdir(parents=True, exist_ok=True)
    n, workers = int(arg('--positions', 1_000_000)), int(arg('--workers', 4))
    s = build_set(out, n)
    if '--after-training' in sys.argv:
        chain = R / 'n7/h768v3/chain.log'
        while not any(x in chain.read_text(encoding='utf-8') for x in ('train k512lr2: rc=0', 'ERROR')):   # no relabel beside GPU training
            time.sleep(15)
    import n6_leases as nl
    with nl.Lease(str(R), 'cpu_fixed', units=8, owner='claude-relabel', note=f'relabel {n} positions 10k', max_hold=12 * 3600, timeout=24 * 3600):
        label(out, s, workers)
    packs(out, s)


if __name__ == '__main__':
    main()
