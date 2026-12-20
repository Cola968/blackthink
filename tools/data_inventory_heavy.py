"""Data inventory part 2 (read-only, 1 thread, after 09:00, cpu_fixed 1 unit): per pack (gen 6..14, train split): WDL label distribution (0 loss/1 draw/2 win/255 unknown, side to move), |score| quantiles,
piece-count (phase) histogram, king-bucket histogram (A2 convention, side to move), unique positions (network key), and overlap with the previous generation's train split and with ALL earlier generations
(share of this generation's unique positions that already existed). Also 'times seen': rows x epochs for the standard recipe. Output n7/analysis/data-inventory-heavy.json."""
import datetime, json, sys, time
import numpy as np, torch
from pathlib import Path
W = Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work'); R = W / 'gen2-run'; sys.path.insert(0, str(W / 'bt-nr/tools'))
from n6_leases import Lease
import nnue_train as T
KD = np.dtype([('a', '<u8'), ('b', '<u8'), ('c', '<u8')])
def keys(rec):  # rec (N,32) uint8: bytes 0..23 (occ+nibbles) + stm byte 27
    k = np.empty(len(rec), dtype=KD); u = rec[:, :24].copy().view('<u8').reshape(-1, 3); k['a'] = u[:, 0]; k['b'] = u[:, 1]; k['c'] = u[:, 2] * np.uint64(2) + rec[:, 27]
    return np.unique(k)
def main():
    while datetime.datetime.now() < datetime.datetime(2026, 12, 21, 9, 21): time.sleep(120)
    torch.set_num_threads(1)
    with Lease(R, 'cpu_fixed', owner='claude-inventory', note='data inventory part 2, 1 thread', units=1, max_hold=3 * 3600, timeout=48 * 3600):
        out = {}; prev = None; allprev = np.empty(0, dtype=KD)
        for k in range(6, 15):
            p = R / f'pack-auto-{k}'
            if not p.exists(): continue
            rec = T.load_split(p, 'train'); s = {'rows': len(rec)}
            w = np.bincount(rec[:, 26], minlength=256); s['wdl_share'] = {'loss': float(w[0] / len(rec)), 'draw': float(w[1] / len(rec)), 'win': float(w[2] / len(rec)), 'unknown': float(w[255] / len(rec))}
            sc = rec[:, 24].astype(np.int32) | (rec[:, 25].astype(np.int32) << 8); sc = np.where(sc >= 32768, sc - 65536, sc); a = np.abs(sc)
            s['abs_score_quantiles(10,50,90,99)'] = np.percentile(a, [10, 50, 90, 99]).tolist(); s['share_abs_gt600'] = float((a > 600).mean())
            pc = np.unpackbits(rec[:, :8], axis=1).sum(1); s['piece_count_hist(<=8,9-12,13-16,17-20,21-24,25-28,29-32)'] = np.histogram(pc, bins=[0, 9, 13, 17, 21, 25, 29, 33])[0].tolist()
            kb = np.zeros(8, dtype=np.int64)
            for i in range(0, len(rec), 500000):
                d = T.decode(torch.from_numpy(rec[i:i + 500000]), arch=2, scheme=1, need_classical=False); f = d['f_stm']; b = torch.where(f >= 6144, torch.full_like(f, -1), f // 768).max(1).values.clamp(min=0)
                kb += np.bincount(b.numpy(), minlength=8)
            s['king_bucket_share(stm persp., A2 buckets)'] = (kb / kb.sum()).round(4).tolist()
            u = keys(rec); s['unique_positions'] = len(u); s['unique_share'] = float(len(u) / len(rec))
            if prev is not None: s['share_unique_also_in_previous_gen'] = float(np.isin(u, prev, assume_unique=True).mean())
            if len(allprev): s['share_unique_also_in_any_earlier_gen'] = float(np.isin(u, allprev, assume_unique=True).mean())
            out[str(k)] = s; prev = u; allprev = np.unique(np.concatenate([allprev, u])); print('done gen', k, flush=True)
        O = R / 'n7/analysis'; O.mkdir(exist_ok=True); (O / 'data-inventory-heavy.json').write_text(json.dumps(out, indent=1))
if __name__ == '__main__': main()
