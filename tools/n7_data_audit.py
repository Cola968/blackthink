#!/usr/bin/env python3
"""Training-data audit (owner 2026-12-22). Read-only on the packs.
usage: n7_data_audit.py PACK_DIR OUT_DIR [--rows N]           audit (duplicates, adjacency, phases, labels, results, train/validation overlap)
       n7_data_audit.py --testset SOURCE.btd OUT_DIR N        independent test positions: from SOURCE, excluding every position of every pack
A position = piece placement + side to move (record bytes 0..23 and 27). The packs carry no game id: similarity "within a game" is estimated
from neighbouring records and is only meaningful if the pack keeps game order (the report states how often neighbours are related)."""
import json, sys
from pathlib import Path
import numpy as np
W = Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work'); R = W / 'gen2-run'
def hashes(a):
    """64-bit hash of placement + side to move (FNV-like mix over three words and the stm byte)"""
    w = a[:, :24].copy().view(np.uint64).reshape(-1, 3); h = np.full(len(a), 0xcbf29ce484222325, dtype=np.uint64)
    with np.errstate(over='ignore'):
        for c in (w[:, 0], w[:, 1], w[:, 2], a[:, 27].astype(np.uint64)):
            h = (h ^ c) * np.uint64(0x100000001b3); h ^= h >> np.uint64(29)
    return h
def records(pack, split, rows=None):
    man = json.loads((pack / 'manifest.json').read_text())
    for f in [f for f in man['files'] if f['split'] == split]:
        a = np.memmap(pack / f['file'], dtype=np.uint8, mode='r').reshape(-1, 32)
        yield f['file'], np.array(a[:rows] if rows else a)
def popcount64(x): return np.unpackbits(x.view(np.uint8).reshape(len(x), 8), axis=1).sum(1)
def audit(pack, out, rows=None):
    res = {'pack': pack.name, 'row_limit': rows}; all_h = {}
    for split in ('train', 'validation'):
        H, pieces, score, wdl, stm, near, total, pairs_n = [], np.zeros(33, np.int64), [], np.zeros(4, np.int64), 0, 0, 0, 0
        for name, a in records(pack, split, rows):
            occ = a[:, :8].copy().view(np.uint64).reshape(-1); n = popcount64(occ); pieces += np.bincount(n, minlength=33)[:33]
            H.append(hashes(a)); s = a[:, 24].astype(np.int32) | (a[:, 25].astype(np.int32) << 8); score.append(np.where(s >= 32768, s - 65536, s).astype(np.int16))
            wdl += np.bincount(np.minimum(a[:, 26], 3), minlength=4); stm += int(a[:, 27].sum()); total += len(a)
            diff = popcount64(occ[1:] ^ occ[:-1]); near += int((diff <= 6).sum()); pairs_n += len(diff)
        h = np.concatenate(H); s = np.concatenate(score).astype(np.int32); uniq, counts = np.unique(h, return_counts=True); all_h[split] = uniq
        res[split] = dict(rows=total, unique=len(uniq), duplicate_share=round(1 - len(uniq) / total, 5), most_repeated=int(counts.max()), rows_in_positions_seen_10x=int(counts[counts >= 10].sum()),
                          neighbours_related_share=round(near / max(pairs_n, 1), 4),
                          phase={'opening >= 26 pieces': round(float(pieces[26:].sum() / total), 4), 'middlegame 14-25': round(float(pieces[14:26].sum() / total), 4), 'endgame <= 13': round(float(pieces[:14].sum() / total), 4)},
                          label={'abs_cp_le_50': round(float((np.abs(s) <= 50).mean()), 4), '51_200': round(float(((np.abs(s) > 50) & (np.abs(s) <= 200)).mean()), 4), '201_600': round(float(((np.abs(s) > 200) & (np.abs(s) <= 600)).mean()), 4), 'gt_600': round(float((np.abs(s) > 600).mean()), 4)},
                          result_codes={str(i): int(wdl[i]) for i in range(4)}, black_to_move_share=round(stm / total, 4))
    both = np.intersect1d(all_h['train'], all_h['validation'], assume_unique=True)
    res['overlap'] = dict(unique_validation_positions_also_in_train=len(both), share_of_validation=round(len(both) / max(len(all_h['validation']), 1), 5))
    out.mkdir(parents=True, exist_ok=True); (out / f'audit-{pack.name}.json').write_text(json.dumps(res, indent=1)); print(json.dumps(res, indent=1))
def testset(source, out, n):
    seen = []
    for man in R.glob('pack-*/manifest.json'):
        for split in ('train', 'validation'):
            for _, a in records(man.parent, split): seen.append(np.unique(hashes(a)))
    seen = np.unique(np.concatenate(seen))
    a = np.fromfile(source, dtype=np.uint8).reshape(-1, 32); h = hashes(a); _, first = np.unique(h, return_index=True); first.sort()
    fresh = first[~np.isin(h[first], seen)]; rng = np.random.default_rng(20261223); pick = np.sort(rng.choice(fresh, size=min(n, len(fresh)), replace=False))
    out.mkdir(parents=True, exist_ok=True); a[pick].tofile(out / 'testset.btd')
    (out / 'testset.json').write_text(json.dumps(dict(source=str(source), source_rows=len(a), unique=len(first), not_in_any_pack=len(fresh), taken=len(pick), packs_checked=len(list(R.glob('pack-*/manifest.json')))), indent=1)); print((out / 'testset.json').read_text())
if __name__ == '__main__':
    if sys.argv[1] == '--testset': testset(Path(sys.argv[2]), Path(sys.argv[3]), int(sys.argv[4]))
    else: audit(R / sys.argv[1], Path(sys.argv[2]), int(sys.argv[sys.argv.index('--rows') + 1]) if '--rows' in sys.argv else None)
