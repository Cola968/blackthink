#!/usr/bin/env python3
"""Byte-26 audit (owner's check 4): for packed training records, compare the stored W/D/L byte (byte 26: 0 loss, 1 draw, 2 win for the SIDE TO MOVE) with the real game
outcome in the raw game record (data/games/<game_index>.json, field 'result', White's view) and the stored side to move (byte 27: 0 white, 1 black; game_index = bytes 28..31).
Every mismatch is a sign / perspective error. Also reports the class distribution per side to move and the agreement between the stored result and the sign of the stored score.
usage: n5_byte26_audit.py PACK_DIR GAMES_DIR OUT.json [--max-rows N] [--seed S]"""
import argparse, json, random, struct, sys
from pathlib import Path
import numpy as np
ap = argparse.ArgumentParser(); ap.add_argument("pack"); ap.add_argument("games"); ap.add_argument("out"); ap.add_argument("--max-rows", type=int, default=0); ap.add_argument("--seed", type=int, default=1)
a = ap.parse_args()
man = json.loads((Path(a.pack) / "manifest.json").read_text())
parts = [np.fromfile(Path(a.pack) / f["file"], dtype=np.uint8).reshape(-1, 32) for f in man["files"] if f["split"] == "train"]
rec = np.concatenate(parts); n_all = len(rec)
if a.max_rows and n_all > a.max_rows: rec = rec[np.random.default_rng(a.seed).choice(n_all, a.max_rows, replace=False)]
wdl = rec[:, 26]; stm = rec[:, 27]; gidx = rec[:, 28:32].copy().view("<u4").ravel(); score = rec[:, 24:26].copy().view("<i2").ravel()
cache = {}
def white_result(g):
    if g not in cache:
        r = json.loads((Path(a.games) / f"{int(g):09d}.json").read_text())["result"]
        cache[g] = {"1-0": 1.0, "0-1": 0.0, "1/2-1/2": 0.5}.get(r)
    return cache[g]
bad_rows = []; unknown = 0; checked = 0; stm_bad = 0
for i in range(len(rec)):
    w = white_result(gidx[i])
    if w is None or wdl[i] == 255: unknown += 1; continue
    stm_res = w if stm[i] == 0 else 1.0 - w                      # result for the side to move
    exp = {0.0: 0, 0.5: 1, 1.0: 2}[stm_res]
    checked += 1
    if int(wdl[i]) != exp:
        if len(bad_rows) < 20: bad_rows.append({"row": int(i), "game": int(gidx[i]), "stm": int(stm[i]), "stored_wdl": int(wdl[i]), "expected_wdl": exp, "white_result": w})
mism = sum(1 for _ in range(0))  # placeholder to keep the structure obvious
exp_all = np.array([{0.0: 0, 0.5: 1, 1.0: 2}[(white_result(g) if s == 0 else 1.0 - white_result(g))] if white_result(g) is not None else 255 for g, s in zip(gidx, stm)], dtype=np.uint8)
ok = exp_all != 255
mismatches = int(((exp_all != wdl) & ok).sum())
dec = (wdl != 1) & (np.abs(score.astype(int)) >= 300)           # decisive result and a clear search score: they should agree in sign
agree = float((((wdl == 2) & (score > 0)) | ((wdl == 0) & (score < 0)))[dec].mean()) if dec.any() else None
dist = {side: {k: int(((stm == s) & (wdl == v)).sum()) for k, v in (("loss", 0), ("draw", 1), ("win", 2), ("unknown", 255))} for side, s in (("white_to_move", 0), ("black_to_move", 1))}
rep = {"pack": str(a.pack), "pack_manifest_sha256": __import__("hashlib").sha256((Path(a.pack) / "manifest.json").read_bytes()).hexdigest(), "rows_in_pack": n_all, "rows_audited": len(rec),
       "unique_games": len(cache), "rows_compared": int(ok.sum()), "rows_unknown": int((~ok).sum()), "mismatches_vs_raw_game_result": mismatches, "example_mismatches": bad_rows[:10],
       "class_distribution_by_side_to_move": dist, "sign_agreement_result_vs_score_when_decisive_and_abs_score_ge_300": agree,
       "verdict": "NO perspective/sign error found" if mismatches == 0 else "MISMATCHES FOUND - do not use wdl-lambda > 0"}
Path(a.out).write_text(json.dumps(rep, indent=1)); print(json.dumps(rep, indent=1))
sys.exit(0 if mismatches == 0 else 1)
