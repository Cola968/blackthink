"""External-memory exact dedup on canonical keys with split priority: excluded (holdout) > validation > train.

One entry per row (key, priority, source, row) is written into 2^bits partition files; each partition is then sorted alone, so
RAM is about total_rows * 19 bytes / partitions plus sort workspace."""
from pathlib import Path

import numpy as np

EXCLUDE, VALIDATION, TRAIN = 0, 1, 2
ENTRY = np.dtype([('key', '<u8'), ('prio', 'u1'), ('src', '<u2'), ('row', '<u8')])


class Partitioner:
    def __init__(self, scratch, bits=6):
        self.dir = Path(scratch)
        self.dir.mkdir(parents=True, exist_ok=False)
        self.bits = bits

    def add(self, keys, prio, src, rows):
        """keys/rows: equal-length arrays of the candidate rows of source `src`."""
        e = np.empty(len(keys), dtype=ENTRY)
        e['key'], e['prio'], e['src'], e['row'] = keys, prio, src, rows
        part = (e['key'] >> np.uint64(64 - self.bits)).astype(np.int64) if self.bits else np.zeros(len(e), np.int64)
        for p in np.unique(part):
            with open(self.dir / f'part-{int(p):04d}.bin', 'ab') as f:
                f.write(e[part == p].tobytes())

    def resolve(self):
        """Yields (src, rows, keys) of the surviving rows, partition by partition. Excluded entries never survive and they
        remove every other row with the same key. Result does not depend on the order of add() calls."""
        for path in sorted(self.dir.glob('part-*.bin')):
            e = np.fromfile(path, dtype=ENTRY)
            e = e[np.lexsort((e['row'], e['src'], e['prio'], e['key']))]
            first = np.ones(len(e), dtype=bool)
            first[1:] = e['key'][1:] != e['key'][:-1]
            w = e[first & (e['prio'] != EXCLUDE)]
            for s in np.unique(w['src']):
                m = w['src'] == s
                yield int(s), w['row'][m], w['key'][m]


def leakage(train_keys, other_keys):
    """Number of distinct keys shared by two sets (must be 0 after resolve)."""
    return int(len(np.intersect1d(train_keys, other_keys)))
