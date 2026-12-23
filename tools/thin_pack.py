#!/usr/bin/env python3
"""Randomised sampling independent of the generator: generate with --sample-every 1, then keep each position with probability p.

  python thin_pack.py --pack DIR --out DIR --keep 0.2 [--seed 1]
Note (2026-12-23): in the cloud experiment random thinning was not better than a fixed odd step (docs/research/SAMPLING-BUG-20261223.md).
The decision is a hash of (position, game, seed): deterministic, no periodic pattern, both sides to move in expectation."""
import argparse, hashlib, json
from pathlib import Path
import numpy as np


def keep_mask(rec, keep, seed):
    x = rec[:, :24].copy().view('<u8').reshape(-1, 3)
    extra = rec[:, 27].astype(np.uint64) | (rec[:, 28:32].copy().view('<u4').reshape(-1).astype(np.uint64) << np.uint64(8))
    h = np.full(len(rec), (seed * 0x9E3779B97F4A7C15 + 1) % 2**64, np.uint64)
    with np.errstate(over='ignore'):
        for c in (x[:, 0], x[:, 1], x[:, 2], extra):
            h = (h ^ c) * np.uint64(0xBF58476D1CE4E5B9); h ^= h >> np.uint64(31)
        h *= np.uint64(0x94D049BB133111EB); h ^= h >> np.uint64(29)
    return (h >> np.uint64(11)).astype(np.float64) / 2**53 < keep


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--pack', type=Path, required=True); p.add_argument('--out', type=Path, required=True)
    p.add_argument('--keep', type=float, required=True); p.add_argument('--seed', type=int, default=1)
    a = p.parse_args(argv)
    if not 0 < a.keep <= 1:
        p.error('--keep must be in (0, 1]')
    man = json.loads((a.pack / 'manifest.json').read_text())
    a.out.mkdir(parents=True)
    files = []
    for f in man['files']:
        data = (a.pack / f['file']).read_bytes()
        if hashlib.sha256(data).hexdigest() != f['sha256']:
            raise SystemExit(f'{f["file"]}: checksum mismatch')
        rec = np.frombuffer(data, np.uint8).reshape(-1, 32)
        out = rec[keep_mask(rec, a.keep, a.seed)].tobytes()
        (a.out / f['file']).write_bytes(out)
        files.append(dict(file=f['file'], split=f['split'], rows=len(out) // 32, sha256=hashlib.sha256(out).hexdigest()))
    (a.out / 'manifest.json').write_text(json.dumps(dict(format='BTDATA1', record_bytes=32, files=files, thinned_from=hashlib.sha256((a.pack / 'manifest.json').read_bytes()).hexdigest(), keep=a.keep, seed=a.seed), indent=1))


if __name__ == '__main__':
    main()
