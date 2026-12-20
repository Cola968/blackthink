"""Plasticity diagnostics (READ-ONLY: no weights are changed, no neuron is reset). Nets: older H512 (a5..a13c0, a14c0 = A2) and Mirror AVG3 (A3).
Sample: 20,000 positions drawn with seed 1 from the Gen14 VALIDATION split (own data, never trained on by the nets that precede Gen14; Gen14 nets saw only train rows).
Per net: dead / saturated / rarely active hidden neurons (pre-activation), activation-rate quantiles, redundancy (pairs with |corr|>0.95), effective rank (exp spectral entropy and participation ratio of the
activation covariance), king-bucket usage in the sample, per-bucket weight norm, share of all-zero feature rows, and consecutive-generation weight change (relative norm, share of unchanged quantised rows) per bucket.
Runs 1 CPU thread, waits for a cpu_fixed lease (1 unit) and for >= 2026-12-21 09:00 (night rule)."""
import datetime, json, sys, time
import numpy as np, torch
from pathlib import Path
W = Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work'); R = W / 'gen2-run'; sys.path.insert(0, str(W / 'bt-nr/tools'))
from n6_leases import Lease
import nnue_train as T
NETS = [('a5', R / 'champions/h512-a5-best.pt', 2), ('a6f', R / 'champions/h512-a6f-best.pt', 2), ('a8f', R / 'champions/h512-a8f-best.pt', 2), ('a10w', R / 'champions/h512-a10w-best.pt', 2),
        ('a11w', R / 'champions/h512-a11w-best.pt', 2), ('a12c0', R / 'champions/h512-a12c0-best.pt', 2), ('a13c0', R / 'champions/h512-a13c0-best.pt', 2), ('a14c0', R / 'h512-a14c0/best.pt', 2),
        ('mirror-avg3', R / 'h512-n7a-g14m/avg3.pt', 3)]
def stats(net, rec, arch):
    d = T.decode(rec, arch=arch, scheme=1, need_classical=False)
    with torch.no_grad():
        pre = torch.cat([net.ft(d['f_stm']) + net.b0, net.ft(d['f_nstm']) + net.b0]).double().numpy()   # (2N, H), units of the QA grid
    act = np.clip(pre, 0, 1) ** 2; H = pre.shape[1]
    rate_pos = (pre > 0).mean(0); rate_sat = (pre >= 1).mean(0)
    dead = int((rate_pos < 0.001).sum()); sat = int((rate_sat > 0.999).sum()); rare = int((rate_pos < 0.01).sum())
    c = np.corrcoef(act.T[(act.std(0) > 1e-9)]); iu = np.triu_indices(c.shape[0], 1)
    ev = np.clip(np.linalg.eigvalsh(np.cov(act.T)), 0, None); p = ev / ev.sum()
    kb = ((d['f_stm'].numpy() // 768).max(1)) if arch in (2, 3) else None
    bucket_use = np.bincount(np.where(d['f_stm'].numpy() >= 6144, -1, d['f_stm'].numpy() // 768).max(1).clip(0), minlength=8).tolist()
    return {'dead(<0.1% active)': dead, 'rare(<1% active)': rare, 'saturated(>99.9% at 1)': sat, 'activation_rate_quantiles(0,10,50,90,100)': np.percentile(rate_pos, [0, 10, 50, 90, 100]).round(3).tolist(),
            'mean_act': float(act.mean()), 'pairs_abs_corr>0.95': int((np.abs(c[iu]) > 0.95).sum()), 'effective_rank_exp_entropy': float(np.exp(-(p[p > 0] * np.log(p[p > 0])).sum())), 'participation_ratio': float(ev.sum() ** 2 / (ev ** 2).sum()),
            'king_bucket_positions_in_sample(stm persp.)': bucket_use}
def main():
    while datetime.datetime.now() < datetime.datetime(2026, 12, 21, 9, 21): time.sleep(120)
    torch.set_num_threads(1)
    with Lease(R, 'cpu_fixed', owner='claude-plasticity', note='plasticity diagnostics, read-only, 1 thread', units=1, max_hold=2 * 3600, timeout=48 * 3600):
        rec = T.load_split(R / 'pack-auto-14', 'validation'); idx = np.random.RandomState(1).choice(len(rec), 20000, replace=False); rec = torch.from_numpy(rec[np.sort(idx)])
        out = {}; prev = None
        for name, ck, arch in NETS:
            if not Path(ck).exists(): out[name] = 'missing'; continue
            try:
                sd = torch.load(ck, map_location='cpu', weights_only=True)['model']
                net = T.BTNet(512, 0, qat=False, arch=arch, scheme=1); net.load_state_dict(sd); net.eval(); s = stats(net, rec, arch)
            except Exception as e: out[name] = 'ERROR ' + repr(e)[:200]; continue
            w = sd['ft.weight'][:6144].float().reshape(8, 768, 512)
            s['ft_row_norm_mean_per_bucket'] = w.norm(dim=2).mean(1).numpy().round(3).tolist(); s['all_zero_rows_per_bucket'] = (w.abs().sum(2) == 0).sum(1).tolist()
            if prev is not None and prev[1] == arch:
                dw = w - prev[0]; s['rel_change_vs_prev_per_bucket'] = (dw.norm(dim=(1, 2)) / prev[0].norm(dim=(1, 2)).clamp(min=1e-9)).numpy().round(4).tolist()
                s['unchanged_quantised_rows_share_per_bucket'] = (((w * 255).round() == (prev[0] * 255).round()).all(2).float().mean(1)).numpy().round(4).tolist()
            out[name] = s; prev = (w, arch)
        O = R / 'n7/analysis'; O.mkdir(exist_ok=True); (O / 'plasticity.json').write_text(json.dumps(out, indent=1))
if __name__ == '__main__': main()
