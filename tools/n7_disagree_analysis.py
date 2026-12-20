"""Label-change analysis for the disagreement pilot (reads stage-1 outputs; no training). Output n7/pilot/label-analysis.json (+ .md summary)."""
import json, sys
import numpy as np
from pathlib import Path
W = Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work'); R = W / 'gen2-run'; P = R / 'n7/pilot'; sys.path.insert(0, str(W / 'bt-nr/tools'))
from n7_disagree_stage1 import pool_rows, get_rows, score_of
sig = lambda x: 1 / (1 + np.exp(-x / 400.0))
VAL = {'P': 1, 'N': 3, 'B': 3, 'R': 5, 'Q': 9}
def rank(a): o = np.argsort(a, kind='stable'); r = np.empty(len(a)); r[o] = np.arange(len(a)); return r
def spearman(a, b): return float(np.corrcoef(rank(a), rank(b))[0, 1]) if len(a) > 2 else float('nan')
def feats(rec):
    pc = np.unpackbits(rec[:, :8], axis=1).sum(1); nib = np.stack([rec[:, 8:24] & 15, rec[:, 8:24] >> 4], -1).reshape(len(rec), 32)
    occ = pc[:, None] > np.arange(32)[None, :]; col = nib // 6; typ = nib % 6; v = np.array([1, 3, 3, 5, 9, 0])[typ] * occ
    stm = rec[:, 27].astype(np.int64); mine = (col == stm[:, None]); imb = (v * mine).sum(1) - (v * ~mine).sum(1); npm = (v * (typ > 0) * (typ < 5)).sum(1)
    return pc, imb, npm
def hist(x, bins): return (np.histogram(x, bins=bins)[0] / len(x)).round(4).tolist()
def main():
    parts, cum = pool_rows(); cand = np.load(P / 'cand_idx.npy'); dis_all = np.load(P / 'cand_dis.npy'); probs = np.load(P / 'cand_probs.npy'); meta = json.loads((P / 'meta.json').read_text()); out = {'meta': meta}
    rc = get_rows(parts, cum, cand[:200000]); pcb = [0, 9, 13, 17, 21, 25, 33]; imbb = [-100, -5.5, -2.5, -0.5, 0.5, 2.5, 5.5, 100]; npmb = [0, 7, 15, 23, 31, 100]
    pc0, imb0, npm0 = feats(rc); out['reference_candidate_sample(first 200k candidates)'] = {'piece_count_hist(0-8,9-12,13-16,17-20,21-24,25-32)': hist(pc0, pcb), 'stm_material_diff_hist': hist(imb0, imbb), 'non_pawn_material_hist': hist(npm0, npmb), 'abs_old_score_median': float(np.median(np.abs(score_of(rc))))}
    res = {}
    for name in ('D', 'R'):
        idx = np.load(P / f'sel_{name}.npy'); pos = np.load(P / f'sel_{name}_pos.npy'); rec = get_rows(parts, cum, idx); old = score_of(rec).astype(np.float64)
        fs = sorted((P / f'relabel_{name}').glob('c*.npy')); r = np.concatenate([np.load(f) for f in fs]); n = len(r)
        if n != len(idx): out[f'{name}_incomplete'] = f'{n}/{len(idx)} relabelled'
        r = r[:n]; old = old[:n]; rec = rec[:n]; pos = pos[:n]; new = r[:, 0].astype(np.float64); ok = r[:, 1] == 0; o, nw = old[ok], new[ok]; d = np.abs(nw - o); dis = dis_all[pos][ok]
        dp = np.abs(sig(nw) - sig(o)); pc, imb, npm = feats(rec[ok]); pr = probs[:, pos][:, ok]; s = {}
        s['positions'] = int(n); s['mate_found_label_kept'] = float(1 - ok.mean()); s['abs_change_cp'] = {'median': float(np.median(d)), 'mean': float(d.mean()), 'p90': float(np.percentile(d, 90))}
        s['share_abs_change>'] = {str(t): float((d > t).mean()) for t in (25, 50, 100, 200)}
        s['sign_changes'] = {'any(new*old<0)': float((nw * o < 0).mean()), 'both|.|>=50': float(((nw * o < 0) & (np.abs(nw) >= 50) & (np.abs(o) >= 50)).mean())}
        s['wdl_domain(sigmoid(cp/400))'] = {'mean_abs_change': float(dp.mean()), 'median': float(np.median(dp)), 'share>0.05': float((dp > 0.05).mean()), 'share>0.10': float((dp > 0.10).mean()), 'mse_old_vs_new': float((dp ** 2).mean())}
        s['relative_change |d|/max(|old|,50)'] = {'median': float(np.median(d / np.maximum(np.abs(o), 50))), 'mean': float(np.mean(d / np.maximum(np.abs(o), 50)))}
        s['abs_score_median_old/new'] = [float(np.median(np.abs(o))), float(np.median(np.abs(nw)))]; s['share_old_abs>600'] = float((np.abs(o) > 600).mean()); s['mean_signed_shift_in_magnitude(|new|-|old|)'] = float((np.abs(nw) - np.abs(o)).mean())
        s['piece_count_hist'] = hist(pc, pcb); s['mean_abs_change_by_piece_count_bin'] = [float(d[(pc >= a) & (pc < b)].mean()) if ((pc >= a) & (pc < b)).any() else None for a, b in zip(pcb[:-1], pcb[1:])]
        s['stm_material_diff_hist'] = hist(imb, imbb); s['non_pawn_material_hist'] = hist(npm, npmb); s['mean_abs_change_by_npm_bin'] = [float(d[(npm >= a) & (npm < b)].mean()) if ((npm >= a) & (npm < b)).any() else None for a, b in zip(npmb[:-1], npmb[1:])]
        s['corr_disagreement_vs_abs_change'] = {'spearman': spearman(dis, d), 'pearson': float(np.corrcoef(dis, d)[0, 1])}; s['corr_disagreement_vs_wdl_change'] = {'spearman': spearman(dis, dp)}
        names = meta['nets']
        s['net_error_vs_new_label(mean|p-sigmoid(new)|) / vs old label'] = {names[i]: [float(np.abs(pr[i] - sig(nw)).mean()), float(np.abs(pr[i] - sig(o)).mean())] for i in range(len(names))}
        s['disagreement_mean'] = float(dis.mean()); res[name] = s; res[name + '_arrays'] = (d, dp, dis)
    for k in ('D', 'R'): out[k] = res[k]
    dD, dpD, _ = res['D_arrays']; dR, dpR, _ = res['R_arrays']; se = lambda a: a.std() / np.sqrt(len(a))
    out['D_vs_R'] = {'mean_abs_change_cp': [float(dD.mean()), float(dR.mean())], 'diff_D_minus_R_95ci': [float(dD.mean() - dR.mean() - 1.96 * np.hypot(se(dD), se(dR))), float(dD.mean() - dR.mean() + 1.96 * np.hypot(se(dD), se(dR)))],
                     'share>100cp': [float((dD > 100).mean()), float((dR > 100).mean())], 'wdl_label_energy_D/R(mean dp^2)': float((dpD ** 2).mean() / (dpR ** 2).mean()),
                     'verdict_hint': 'D identifies more informative positions only if the CI of the difference is >0 AND the label energy ratio >1; otherwise the selection is not better than random (report as negative result)'}
    union_d = np.concatenate([res['D_arrays'][0], res['R_arrays'][0]]); union_s = np.concatenate([res['D_arrays'][2], res['R_arrays'][2]]); out['corr_union_disagreement_vs_abs_change'] = {'spearman': spearman(union_s, union_d)}
    (P / 'label-analysis.json').write_text(json.dumps(out, indent=1)); print(json.dumps(out['D_vs_R'], indent=1))
if __name__ == '__main__': main()
