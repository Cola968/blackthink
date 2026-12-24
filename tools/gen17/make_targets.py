#!/usr/bin/env python3
"""Teacher labels -> BTDATA1 files with identical rows and different targets. usage: make_targets.py ROWS.btd LABEL_DIR OUT_DIR --base BASE.pt [--k K]
raw.btd: teacher cp; fit.btd: teacher cp * k; quiet.btd: like fit without rows in check or with a capture/promotion as best move;
old.btd: original labels. map.btd: monotone odd map of the teacher cp (binned mean win expectation of the base net, isotonic), for a non-linear scale. k minimises the squared difference of sigmoid(k*teacher/400) and sigmoid(base net/400) on these TRAINING rows, so that the
new net keeps the cp scale the search margins are tuned to. Mates and scores are clipped to +-2000 after scaling. RESEARCH_ONLY."""
import argparse, hashlib, json, sys
from pathlib import Path
import numpy as np, torch
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import nnue_train as T  # noqa: E402
PART, CLIP = 20000, 2000
p = argparse.ArgumentParser(description=__doc__); p.add_argument('rows', type=Path); p.add_argument('labels', type=Path); p.add_argument('out', type=Path)
p.add_argument('--base', type=Path, required=True); p.add_argument('--k', type=float); p.add_argument('--map', type=Path, help='reuse the map of a training targets.json'); p.add_argument('--fit-rows', type=int, default=200000); a = p.parse_args()
parts = sorted(a.labels.glob('part-?????.npy')); assert [int(f.stem[5:]) for f in parts] == list(range(len(parts))), 'label parts must be contiguous'
lab = np.concatenate([np.load(f) for f in parts]); d = np.fromfile(a.rows, np.uint8, len(lab) * 32).reshape(-1, 32); assert len(d) == len(lab)
ok = (lab[:, 5] & 4) == 0; d, lab = d[ok], lab[ok]; quiet = (lab[:, 5] & 3) == 0
old = d[:, 24:26].copy().view('<i2').reshape(-1).astype(np.float64); sf = lab[:, 0].astype(np.float64)
c = torch.load(a.base, weights_only=True); cfg = c['config']; net = T.BTNet(cfg['hidden'], 1, qat=True, arch=int(cfg['arch'][-1]), scheme=cfg['bucket_scheme']); net.load_state_dict(c['model'])
n = min(a.fit_rows, len(d)); out = []
with torch.no_grad():
    grid = net.grid_params()
    for s in range(0, n, 20000):
        q = T.decode(torch.from_numpy(d[s:min(s + 20000, n)].copy()), net.arch, net.scheme, need_classical=False); out.append(net(q['f_stm'], q['f_nstm'], q['bucket'], grid=grid).double().numpy() * 400)
base = np.concatenate(out); sg = lambda x: 1 / (1 + np.exp(-np.clip(x, -8000, 8000) / 400))
def fit_map(x, y):
    # odd symmetry: fold both sides; bins of equal count; pool adjacent violators; ends extrapolated with the last slope, clipped later
    y = np.where(x < 0, 1 - y, y); x = np.minimum(abs(x), 1500); o = np.argsort(x, kind='stable'); bx = [float(b.mean()) for b in np.array_split(x[o], 60)]; by = [[float(b.mean()), 1] for b in np.array_split(y[o], 60)]
    st = []
    for v, w in by:
        st.append([v, w])
        while len(st) > 1 and st[-2][0] > st[-1][0]:
            v2, w2 = st.pop(); v1, w1 = st.pop(); st.append([(v1 * w1 + v2 * w2) / (w1 + w2), w1 + w2])
    iso = np.clip(np.concatenate([[v] * w for v, w in st]), 0.5, 0.9999); my = 400 * np.log(iso / (1 - iso)); keep = np.asarray(bx) >= 100   # below 100 cp a straight line through 0: there the base net keeps large scores in positions the teacher calls drawn, an error to correct, not a scale
    return [0.0] + np.asarray(bx)[keep].tolist(), [0.0] + my[keep].tolist()
def apply_map(m, x):
    mx, my = map(np.asarray, m); ax = abs(x); slope = max(1.0, (my[-1] - my[-6]) / max(mx[-1] - mx[-6], 1)); return np.sign(x) * np.where(ax > mx[-1], my[-1] + slope * (ax - mx[-1]), np.interp(ax, mx, my))
def err(k, m): return float(np.mean((sg(np.clip(k * sf[:n][m], -CLIP, CLIP)) - sg(base[m])) ** 2))
ks = np.arange(0.3, 2.51, 0.02); curve = [err(k, quiet[:n]) for k in ks]; kfit = float(ks[int(np.argmin(curve))]); k = a.k or kfit
q = quiet[:n]; mp = json.loads(a.map.read_text())['map'] if a.map else fit_map(sf[:n][q], sg(base[q])); mapped = apply_map(mp, sf)
stats = dict(map=mp, wdl_mse_base_vs_map=float(np.mean((sg(np.clip(mapped[:n][q], -CLIP, CLIP)) - sg(base[q])) ** 2)), rows=len(d), quiet=int(quiet.sum()), dropped_no_score=int((~ok).sum()), mates=int((lab[:, 4] != 0).sum()), k_fitted=kfit, k_used=k,
             wdl_mse_base_vs_raw=err(1.0, quiet[:n]), wdl_mse_base_vs_fit=err(k, quiet[:n]), wdl_mse_old_label_vs_fit=float(np.mean((sg(old[:n]) - sg(np.clip(k * sf[:n], -CLIP, CLIP))) ** 2)),
             std_cp_clipped=dict(base=float(np.clip(base, -CLIP, CLIP).std()), teacher=float(np.clip(sf[:n], -CLIP, CLIP).std()), old=float(old[:n].std())))
a.out.mkdir(parents=True, exist_ok=True); sha = {}
def write(name, score, mask):
    r = d[mask].copy(); r[:, 24:26] = np.rint(np.clip(score[mask], -CLIP, CLIP)).astype('<i2').reshape(-1, 1).view(np.uint8); r.tofile(a.out / f'{name}.btd'); sha[name] = hashlib.sha256(r.tobytes()).hexdigest()
al = np.ones(len(d), bool); write('raw', sf, al); write('fit', sf * k, al); write('quiet', sf * k, quiet); write('old', old, al); write('map', mapped, al)
stats['sha256'] = sha; (a.out / 'targets.json').write_text(json.dumps(stats, indent=1)); print(json.dumps(stats, indent=1))
