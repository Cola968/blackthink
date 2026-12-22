#!/usr/bin/env python3
"""DataForge pilot (owner approval 2026-12-22): sampling strategies from the SAME self-play pool (same label quality, same number of
positions, nothing duplicated). Games are estimated from neighbouring records (the packs carry no game id).
PRE-REGISTERED arms, N = 10,000,000 training positions each, random games (seed 20261223), common validation shard:
 A all positions of a game (~45)  B at most 20 evenly spaced  C at most 10 evenly spaced
 D diversity: a position is kept when the board changed by >= 12 occupancy bits (summed move by move) since the last kept one, max 20.
usage: n7_dataforge.py build | quality"""
import os
os.environ['OMP_NUM_THREADS'] = os.environ['MKL_NUM_THREADS'] = os.environ['OPENBLAS_NUM_THREADS'] = '1'
import hashlib, json, sys, time
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).parent))
from n7_data_audit import hashes
from n7_night_analysis import quiet_process, gate
W = Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work'); R = W / 'gen2-run'; POOL = R / 'pack-auto-16-train-p4'; O = R / 'n7/dataforge'; O.mkdir(exist_ok=True)
N, SEED, VAL = 10_000_000, 20261223, 'p0-validation.btd'
def L(m): print(m, flush=True); open(O / 'run.log', 'a', encoding='utf-8').write(time.strftime('%F %T ') + m + '\n')
def occ(a): return np.ascontiguousarray(a[:, :8]).view(np.uint64).reshape(-1)
def games(a):
    """start flags and summed changes: a new game starts where the board differs in more than 6 squares from the previous record"""
    o = occ(a); d = np.bitwise_count(o[1:] ^ o[:-1]).astype(np.int16); start = np.concatenate([[True], d > 6]); return start, np.concatenate([[0], d])
def spaced(pos, length, k): return (length <= k) | ((pos * k) // length != ((pos - 1) * k) // length)
def select(arm, start, diff):
    g = np.cumsum(start) - 1; first = np.flatnonzero(start); length = np.diff(np.append(first, len(start))); pos = np.arange(len(start)) - first[g]
    if arm == 'A': return np.ones(len(start), bool), g
    if arm in 'BC': return spaced(pos, length[g], 20 if arm == 'B' else 10), g
    c = np.cumsum(np.where(start, 0, diff).astype(np.int64)); since = c - c[first][g]; bucket = since // 12
    keep = start | np.concatenate([[False], bucket[1:] != bucket[:-1]]); idx = np.flatnonzero(keep); gk = g[idx]
    n = np.bincount(gk, minlength=len(first)); fk = np.concatenate([[0], np.cumsum(n)[:-1]]); p = np.arange(len(idx)) - fk[gk]
    out = np.zeros(len(start), bool); out[idx[spaced(p, n[gk], 20)]] = True; return out, g
def build():
    man = json.loads((POOL / 'manifest.json').read_text()); train = [f for f in man['files'] if f['split'] == 'train']; total = sum(f['rows'] for f in train)
    val = next(f for f in man['files'] if f['file'] == VAL)
    for arm in 'ABCD':
        d = O / f'arm-{arm}'
        if (d / 'manifest.json').exists(): continue
        d.mkdir(exist_ok=True); rng = np.random.default_rng(SEED); taken = 0; info = {'arm': arm, 'games_used': 0, 'games_available': 0, 'candidates': 0}
        h = hashlib.sha256()
        with open(d / 'train.btd', 'wb') as out:
            for i, f in enumerate(train):
                gate(); a = np.memmap(POOL / f['file'], dtype=np.uint8, mode='r').reshape(-1, 32)
                keep, g = select(arm, *games(a)); want = N - taken if i == len(train) - 1 else int(round(N * f['rows'] / total))
                per = np.bincount(g[keep], minlength=g[-1] + 1); order = rng.permutation(len(per)); cum = np.cumsum(per[order]); k = int(np.searchsorted(cum, want)) + 1
                chosen = np.zeros(len(per), bool); chosen[order[:k]] = True; idx = np.flatnonzero(keep & chosen[g])
                if len(idx) < want: L(f'arm {arm}: {f["file"]} offers only {len(idx)} of {want}')
                idx = idx[:want]
                for s in range(0, len(idx), 1_000_000): b = np.asarray(a[idx[s:s + 1_000_000]]).tobytes(); out.write(b); h.update(b)
                taken += len(idx); info['games_used'] += len(np.unique(g[idx])); info['games_available'] += len(per); info['candidates'] += int(keep.sum())
        v = (POOL / VAL).read_bytes(); (d / 'validation.btd').write_bytes(v)
        info.update(rows=taken, samples_per_game=round(taken / max(info['games_used'], 1), 2))
        (d / 'manifest.json').write_text(json.dumps(dict({k: v_ for k, v_ in man.items() if k != 'files'}, files=[dict(file='train.btd', split='train', rows=taken, sha256=h.hexdigest()), dict(file='validation.btd', split='validation', rows=val['rows'], sha256=val['sha256'])])))
        (d / 'info.json').write_text(json.dumps(info, indent=1)); L(f'arm {arm}: {info}')
def quality():
    out = O / 'quality.json'
    if out.exists(): return
    res = {}; man = json.loads((POOL / 'manifest.json').read_text())
    a = np.fromfile(POOL / VAL, dtype=np.uint8).reshape(-1, 32); hv = hashes(a); order = np.argsort(hv); hs = hv[order]
    pieces = np.bitwise_count(occ(a)); found = np.zeros(len(a), bool); by_source = {}
    for f in [f for f in man['files'] if f['split'] == 'train']:
        gate(); t = hashes(np.memmap(POOL / f['file'], dtype=np.uint8, mode='r').reshape(-1, 32)); t.sort()
        i = np.minimum(np.searchsorted(t, hs), len(t) - 1); m = np.zeros(len(a), bool); m[order] = t[i] == hs; by_source[f['file']] = round(float(m.mean()), 5); found |= m
    ph = {'opening >= 26': pieces >= 26, 'middlegame 14-25': (pieces >= 14) & (pieces < 26), 'endgame <= 13': pieces < 14}
    res['overlap'] = dict(validation_share=round(float(found.mean()), 5), by_train_file=by_source, share_by_phase={k: round(float(found[m].mean()), 5) for k, m in ph.items()},
                          overlapping_rows_by_phase={k: int(found[m].sum()) for k, m in ph.items()}, median_pieces_overlapping=float(np.median(pieces[found])) if found.any() else None)
    sim = {}
    for arm in 'ABCD':
        gate(); x = np.memmap(O / f'arm-{arm}/train.btd', dtype=np.uint8, mode='r').reshape(-1, 32); rng = np.random.default_rng(1); b = np.array(x[np.sort(rng.choice(len(x), 16384, replace=False))]); o = occ(b)
        near = np.zeros(len(o), bool)
        for s in range(0, len(o), 1024):
            d = np.bitwise_count(o[s:s + 1024, None] ^ o[None, :]); d[np.arange(len(d)), np.arange(s, s + len(d))] = 64; near[s:s + len(d)] = (d <= 4).any(1)
        sim[arm] = round(float(near.mean()), 5)
    res['share_of_a_random_batch_with_a_near_twin'] = sim
    x = np.memmap(O / 'arm-A/train.btd', dtype=np.uint8, mode='r').reshape(-1, 32); b = np.array(x[::5]); n = np.bitwise_count(occ(b)).astype(int)
    bits = np.unpackbits(b[:, :8], axis=1, bitorder='little'); nib = np.stack([b[:, 8:24] & 15, b[:, 8:24] >> 4], axis=-1).reshape(len(b), 32); used = np.arange(32) < n[:, None]
    mat = np.zeros(len(b), np.uint64)
    for c in range(12): mat |= (((nib == c) & used).sum(1).astype(np.uint64)) << np.uint64(4 * c)
    u, cnt = np.unique(mat, return_counts=True); cnt.sort()
    sq = np.where(bits.cumsum(1) * bits == 0, 0, bits.cumsum(1) * bits) - 1; pawn = np.zeros(len(b), np.uint64)
    code = np.take_along_axis(nib, np.clip(sq, 0, 31), 1); isp = (bits == 1) & ((code % 6) == 0)
    for col, side in ((code // 6 == 0, 0), (code // 6 == 1, 1)):
        m = np.packbits(isp & col, axis=1, bitorder='little').view(np.uint64).reshape(-1); pawn = (pawn ^ m) * np.uint64(0x100000001b3)
    pu, pc = np.unique(pawn, return_counts=True); pc.sort()
    res['material'] = dict(sample=len(b), distinct=len(u), share_top10=round(float(cnt[-10:].sum() / len(b)), 4), share_top100=round(float(cnt[-100:].sum() / len(b)), 4))
    res['pawn_structures'] = dict(distinct=len(pu), share_top100=round(float(pc[-100:].sum() / len(b)), 4), share_top1000=round(float(pc[-1000:].sum() / len(b)), 4), seen_once_share=round(float((pc == 1).sum() / len(b)), 4))
    s = b[:, 24].astype(np.int32) | (b[:, 25].astype(np.int32) << 8); s = np.where(s >= 32768, s - 65536, s)
    res['teacher_score_cp'] = dict(percentiles={str(p): int(np.percentile(s, p)) for p in (1, 10, 25, 50, 75, 90, 99)}, mean=round(float(s.mean()), 1), exact_zero_share=round(float((s == 0).mean()), 4), abs_over_2000_share=round(float((np.abs(s) > 2000).mean()), 4))
    out.write_text(json.dumps(res, indent=1)); L('quality: done')
if __name__ == '__main__': quiet_process(); {'build': build, 'quality': quality}[sys.argv[1]]()
