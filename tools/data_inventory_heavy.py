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
    from bench_gate import wait_for_benchmarks; wait_for_benchmarks()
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
        # --- game end reasons per generation (games.tsv: idx, ?, ?, plies, reason) incl. ply-limit/threefold/50-move shares
        import collections
        for k in range(6, 15):
            sp = R / f'sp-auto-{k}'
            if not sp.exists(): continue
            c = collections.Counter(); n = 0; plies = 0
            for f in sp.glob('worker-*/block-*/games.tsv'):
                for l in f.read_text().splitlines():
                    t = l.split('\t')
                    if len(t) >= 5: c[t[4]] += 1; n += 1; plies += int(t[3])
            out.setdefault(str(k), {})['game_end_reasons'] = {a: round(b / n, 4) for a, b in c.most_common()}; out[str(k)]['games_counted'] = n; out[str(k)]['mean_plies'] = round(plies / max(n, 1), 1)
        # --- Gen14 training pool (p0..p4): multiplicity of identical positions across the pool and label conflicts between identical positions
        PO = R / 'pack-auto-14-train-p4'; hs = []; sc = []; age = []
        for i in range(5):
            f = PO / f'p{i}-train.btd'; r = np.fromfile(f, dtype=np.uint8).reshape(-1, 32); u = r[:, :24].copy().view('<u8').reshape(-1, 3)
            h = (u[:, 0] * np.uint64(0x9E3779B97F4A7C15)) ^ (u[:, 1] * np.uint64(0xC2B2AE3D27D4EB4F)) ^ (u[:, 2] * np.uint64(2) + r[:, 27].astype(np.uint64)) * np.uint64(0x165667B19E3779F9)
            s_ = r[:, 24].astype(np.int32) | (r[:, 25].astype(np.int32) << 8); hs.append(h); sc.append(np.where(s_ >= 32768, s_ - 65536, s_).astype(np.int32)); age.append(np.full(len(r), i, np.int8)); del r, u
        h = np.concatenate(hs); sc = np.concatenate(sc); age = np.concatenate(age); del hs
        o = np.argsort(h, kind='stable'); h = h[o]; sc = sc[o]; age = age[o]
        b = np.flatnonzero(np.r_[True, h[1:] != h[:-1]]); cnt = np.diff(np.r_[b, len(h)])
        mn = np.minimum.reduceat(sc, b); mx = np.maximum.reduceat(sc, b); multi = cnt > 1
        pool = {'rows': int(len(h)), 'unique_positions(64-bit hash; collision expectation ~1e-4)': int(len(b)), 'unique_share': float(len(b) / len(h)),
                'rows_in_positions_occurring_>1x': float(cnt[multi].sum() / len(h)), 'multiplicity_hist(1,2,3,4,>=5)': [int((cnt == m).sum()) for m in (1, 2, 3, 4)] + [int((cnt >= 5).sum())],
                'pool_rows_by_age(p0 newest..p4 oldest)': np.bincount(age, minlength=5).tolist(), 'mean_views_per_position_over_20_epochs': float(20 * len(h) / len(b))}
        sp_ = (mn[multi] < 0) & (mx[multi] > 0); spread = (mx - mn)[multi]
        pool['label_conflicts_among_repeated_positions'] = {'positions': int(multi.sum()), 'spread_cp_median': float(np.median(spread)) if spread.size else 0, 'spread_cp_p90': float(np.percentile(spread, 90)) if spread.size else 0,
                                                             'share_spread>100cp': float((spread > 100).mean()), 'share_spread>300cp': float((spread > 300).mean()), 'share_with_sign_conflict(min<0<max)': float(sp_.mean())}
        out['gen14_pool'] = pool
        O = R / 'n7/analysis'; O.mkdir(exist_ok=True); (O / 'data-inventory-heavy.json').write_text(json.dumps(out, indent=1))
if __name__ == '__main__': main()
