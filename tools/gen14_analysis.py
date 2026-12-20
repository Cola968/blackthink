"""Gen14 vs Gen13 data analysis (read-only, 1 thread). Waits for a cpu_fixed lease (1 unit) so it never competes with the night queue or exclusive benchmarks.
Outputs gen2-run/n7/analysis/gen14-analysis.json + .md. Key = occupancy+nibbles+stm (network_key: bytes 0..23 and 27)."""
import json, sys, time
import numpy as np
from pathlib import Path
W = Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work'); R = W / 'gen2-run'; sys.path.insert(0, str(W / 'bt-nr/tools'))
from n6_leases import Lease
DT = np.dtype([('occ', '<u8'), ('nib', 'V16'), ('score', '<i2'), ('wdl', 'u1'), ('stm', 'u1'), ('game', '<u4')])
def load(p): return np.fromfile(p, dtype=DT)
def keys(a):  # 24 bytes (occ+nib) + stm -> two u64 + u8 folded into a structured key
    k = np.empty(len(a), dtype=[('a', '<u8'), ('b', '<u8'), ('c', '<u8')])
    k['a'] = a['occ']; k['b'] = a['nib'].view('<u8').reshape(-1, 2)[:, 0]; k['c'] = a['nib'].view('<u8').reshape(-1, 2)[:, 1] * np.uint64(2) + a['stm']
    return k
def phase(a):
    pc = np.unpackbits(a['occ'].view('u1').reshape(-1, 8), axis=1).sum(1)
    return np.histogram(pc, bins=[0, 9, 13, 17, 21, 25, 29, 33])[0].tolist()
def stats(a):
    s = np.abs(a['score'].astype(np.int32))
    return {'rows': int(len(a)), 'abs_median': float(np.median(s)), 'share_lt100': float((s < 100).mean()), 'share_gt600': float((s > 600).mean()), 'wdl_draw': float((a['wdl'] == 1).mean()),
            'piece_count_hist(<=8,9-12,13-16,17-20,21-24,25-28,29-32)': phase(a), 'unique_games': int(len(np.unique(a['game'])))}
def overlap(a, b, name):
    ka, kb = keys(a), keys(b); ua = np.unique(ka); ub = np.unique(kb); both = np.intersect1d(ua, ub)
    out = {'unique_a': int(len(ua)), 'unique_b': int(len(ub)), 'shared_unique': int(len(both)), 'share_of_a_unique_in_b': float(len(both) / len(ua))}
    if len(both):  # label transfer: same position, two teachers (a=newer)
        ia = np.argsort(ka, order=('a', 'b', 'c')); ib = np.argsort(kb, order=('a', 'b', 'c'))
        sa, sb = ka[ia], kb[ib]; pa = np.searchsorted(sa, both); pb = np.searchsorted(sb, both)
        d = a['score'][ia[pa]].astype(np.int32) - b['score'][ib[pb]].astype(np.int32)
        out['label_diff_cp'] = {'mean': float(d.mean()), 'mean_abs': float(np.abs(d).mean()), 'median_abs': float(np.median(np.abs(d))), 'p90_abs': float(np.percentile(np.abs(d), 90))}
    return out
import datetime
while datetime.datetime.now() < datetime.datetime(2026, 12, 21, 9, 21): time.sleep(120)  # night rule: <=4 CPU threads until 09:00
with Lease(R, 'cpu_fixed', owner='claude-gen14-analysis', note='read-only data analysis, 1 thread', units=1, max_hold=2 * 3600, timeout=48 * 3600):
    t0 = time.time(); res = {}
    g14 = load(R / 'pack-auto-14/train.btd'); g13 = load(R / 'pack-auto-13/train.btd'); g12 = load(R / 'pack-auto-12/train.btd'); v14 = load(R / 'pack-auto-14/validation.btd')
    res['gen14_train'] = stats(g14); res['gen13_train'] = stats(g13); res['gen14_val'] = stats(v14)
    res['overlap_g14_vs_g13'] = overlap(g14, g13, 'g13'); res['overlap_g14_vs_g12'] = overlap(g14, g12, 'g12'); res['overlap_g14val_vs_g13train'] = overlap(v14, g13, 'g13')
    res['seconds'] = round(time.time() - t0)
    O = R / 'n7/analysis'; O.mkdir(exist_ok=True); (O / 'gen14-analysis.json').write_text(json.dumps(res, indent=1))
