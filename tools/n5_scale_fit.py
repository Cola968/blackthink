#!/usr/bin/env python3
"""Evaluation-scale calibration against our own game results: joins relabelled scores (L/*.jsonl, teacher cp, side to move) with the source results
(S/*.jsonl, result_stm in {0,.5,1}) and fits the logistic scale K of p = 1/(1+exp(-cp/K)) (and the draw-aware expected score) overall, per phase and per
ply bucket. K tells how many label-cp correspond to a given expected score; search margins (RFP/NMP/futility/aspiration) written in cp must be read on this scale.
usage: n5_scale_fit.py S_DIR L_DIR OUT.json"""
import json, sys
from pathlib import Path
import numpy as np
S, L, OUT = sys.argv[1:4]
res = {}; phase = {}; ply = {}
for f in sorted(Path(L).glob("s-*.jsonl")):
    lab = {}
    for line in open(f, encoding="utf-8"):
        r = json.loads(line); lab[r["position_id"]] = r
    src = Path(S) / f.name
    if not src.exists(): continue
    for line in open(src, encoding="utf-8"):
        r = json.loads(line); l = lab.get(r["position_id"])
        if l is None or l["mate"] is not None or l["score_cp"] is None: continue
        res[r["position_id"]] = (l["score_cp"], r["result_stm"], r["phase"], r["ply"])
cp = np.array([v[0] for v in res.values()], dtype=np.float64); y = np.array([v[1] for v in res.values()]); ph = np.array([v[2] for v in res.values()]); pl = np.array([v[3] for v in res.values()])
Ks = np.arange(100, 1201, 25)
def best(mask):
    c, t = np.clip(cp[mask], -2000, 2000), y[mask]; b = [(float(np.mean((1 / (1 + np.exp(-c / K)) - t) ** 2)), int(K)) for K in Ks]; m = min(b)
    # logistic-regression-like check: Brier at K=400 for reference
    return {"n": int(mask.sum()), "best_K": m[1], "brier_best": round(m[0], 5), "brier_K400": round(float(np.mean((1 / (1 + np.exp(-c / 400)) - t) ** 2)), 5), "brier_const_mean": round(float(np.var(t)), 5)}
out = {"all": best(np.ones(len(cp), bool))}
for p in sorted(set(ph)): out[f"phase={p}"] = best(ph == p)
for lo, hi in ((0, 20), (20, 40), (40, 60), (60, 90), (90, 400)): out[f"ply {lo}-{hi}"] = best((pl >= lo) & (pl < hi))
for lo, hi in ((-2000, -600), (-600, -200), (-200, -50), (-50, 50), (50, 200), (200, 600), (600, 2001)):
    m = (cp >= lo) & (cp < hi); out[f"cp [{lo},{hi})"] = {"n": int(m.sum()), "mean_result": round(float(y[m].mean()), 3), "implied_K_at_mean_cp": None if m.sum() == 0 else round(float(np.mean(cp[m]) / np.log(max(1e-3, y[m].mean()) / max(1e-3, 1 - y[m].mean()))) if 0.01 < y[m].mean() < 0.99 and abs(np.log(y[m].mean() / (1 - y[m].mean()))) > 1e-3 else 0, 0)}
Path(OUT).write_text(json.dumps(out, indent=1)); print(json.dumps(out, indent=1))
