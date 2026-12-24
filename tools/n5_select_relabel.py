#!/usr/bin/env python3
"""Targeted selection of training positions for the N5 40k relabelling (candidate C variant), own data only.

Reads the TRAIN files of a BTDATA1 pack (never the validation files), classifies every row with GENERAL board features and the row's own stored
search information (teacher score_cp, game result byte 26), and writes a selection manifest. It never starts an engine and never writes into the
pack. Quotas (share of the relabel budget): representative 50 %, quiet defence / opponent threats 20 %, winning-conversion / material trade-offs 15 %,
king safety 10 %, draw defence / difficult endgames 5 %.

Category rules (all computed from occupancy, piece nibbles, side to move, stored score and stored result; no position-specific rule, no foreign label):
  DRAW     endgame (<= 6 non-pawn pieces in total) and the side to move is not better (score <= +30) and the game was drawn, or
           the side to move is clearly worse (score <= -100) and did not lose.
  KING     middlegame (>= 6 non-pawn pieces, a queen on the board) and the king danger of either side is in the top decile (threshold measured on the
           first shard, written to the manifest). king danger = enemy piece weight within Chebyshev distance 3 + missing pawn shield + open file.
  CONVERT  the side to move is better by search (+150..+700 cp) or by material (>= +2) and the position is not trivial (>= 4 non-pawn pieces), or
           a material imbalance trade-off (score and material disagree by >= 80 cp / unequal piece mix at equal material).
  QUIET    the side to move is equal or worse by search (-350..+20 cp), >= 8 non-pawn pieces, i.e. defence rather than attack. The exact quiet /
           opponent-threat filter (stage 2, python-chess, no engine) is applied by --stage2 to the candidate pool before relabelling.
  REP      everything else, drawn proportionally by phase x side x result x material (the original recipe C stratification).
A row goes to exactly one category (order DRAW, KING, CONVERT, QUIET, REP). Inside a category rows are drawn without replacement with weight 2 when
the stored search score and the game result disagree (a hard position), weight 1 otherwise. Pool = quota x reserve (teacher mates and |cp| > 1000 are
dropped after relabelling, as in Arm D). Output order is interleaved so any prefix of the file is a stratified sample.

usage: n5_select_relabel.py PACK_DIR OUT_DIR [--budget 2250000] [--seed 7] [--exclude-fen FILE ...] [--max-shards N]
"""
import argparse, csv, json, hashlib, sys
from pathlib import Path
import numpy as np

QUOTA = {"REP": 0.50, "QUIET": 0.20, "CONVERT": 0.15, "KING": 0.10, "DRAW": 0.05}
RESERVE = {"REP": 1.12, "QUIET": 1.25, "CONVERT": 1.50, "KING": 1.20, "DRAW": 1.20}
ORDER = ["DRAW", "KING", "CONVERT", "QUIET", "REP"]
VAL = np.array([1, 3, 3, 5, 9, 0], dtype=np.int16)               # P N B R Q K
ATK = np.array([0, 1, 1, 2, 3, 0], dtype=np.int16)               # king attack weight per piece type
FILE = (np.arange(64) % 8).astype(np.int16)
RANK = (np.arange(64) // 8).astype(np.int16)


def decode(rec):
    """rec: (n,32) uint8 -> board (n,64) uint8 with piece code 0..11 (colour*6+type) or 255, plus occupancy bits."""
    n = len(rec)
    occ = np.ascontiguousarray(rec[:, :8]).view("<u8").ravel()
    nib = rec[:, 8:24]
    codes = np.stack([nib & 15, nib >> 4], axis=2).reshape(n, 32)
    bits = ((occ[:, None] >> np.arange(64, dtype=np.uint64)) & np.uint64(1)).astype(bool)
    idx = np.clip(np.cumsum(bits, axis=1) - 1, 0, 31)
    return np.where(bits, np.take_along_axis(codes, idx, axis=1), 255).astype(np.uint8)


def features(rec):
    n = len(rec)
    board = decode(rec)
    score = rec[:, 24:26].copy().view("<i2").ravel().astype(np.int32)
    wdl = rec[:, 26]; stm = rec[:, 27]
    cnt = np.stack([(board == c).sum(1) for c in range(12)], axis=1).astype(np.int16)   # (n,12)
    mat_w = (cnt[:, :6] * VAL).sum(1); mat_b = (cnt[:, 6:] * VAL).sum(1)
    mat_stm = np.where(stm == 0, mat_w - mat_b, mat_b - mat_w)
    npm = cnt[:, 1:5].sum(1) + cnt[:, 7:11].sum(1)                                        # non-pawn, non-king pieces, both sides
    queens = cnt[:, 4] + cnt[:, 10]
    out = {"score": score, "wdl": wdl, "stm": stm, "mat_stm": mat_stm, "npm": npm, "queens": queens}
    danger = []
    for col in (0, 1):
        kcode = 5 if col == 0 else 11
        ksq = np.argmax(board == kcode, axis=1)
        kf = FILE[ksq][:, None]; kr = RANK[ksq][:, None]
        dist = np.maximum(np.abs(FILE[None, :] - kf), np.abs(RANK[None, :] - kr))
        enemy = np.zeros((n, 64), dtype=np.int16)
        for t in range(1, 5):                                                              # N B R Q of the other colour
            enemy += (board == ((6 if col == 0 else 0) + t)) * ATK[t]
        attack = (enemy * (dist <= 3)).sum(1)
        fwd = 1 if col == 0 else -1
        own_pawn = board == (0 if col == 0 else 6)
        shield = np.zeros(n, dtype=np.int16)
        for df in (-1, 0, 1):
            for dr in (1, 2):
                f = kf[:, 0] + df; r = kr[:, 0] + fwd * dr
                ok = (f >= 0) & (f < 8) & (r >= 0) & (r < 8)
                sq = np.clip(r * 8 + f, 0, 63)
                shield += (ok & np.take_along_axis(own_pawn, sq[:, None], axis=1)[:, 0]).astype(np.int16)
        file_mask = FILE[None, :] == kf
        own_on_file = (own_pawn & file_mask).any(1)
        any_pawn = (((board == 0) | (board == 6)) & file_mask).any(1)
        openf = (~own_on_file).astype(np.int16) + (~any_pawn).astype(np.int16)
        danger.append(attack + np.maximum(0, 4 - shield) + openf)
    out["danger_stm"] = np.where(stm == 0, danger[0], danger[1]); out["danger_opp"] = np.where(stm == 0, danger[1], danger[0])
    out["imbalance"] = (np.where(stm == 0, cnt[:, 3] - cnt[:, 9], cnt[:, 9] - cnt[:, 3]) != 0) & (np.abs(mat_stm) <= 1)
    # discord: stored score and game result disagree strongly -> a hard position for the teacher
    out["discord"] = ((score >= 150) & (wdl == 0)) | ((score <= -150) & (wdl == 2)) | ((np.abs(score) <= 60) & (wdl != 1))
    out["key"] = np.ascontiguousarray(np.concatenate([rec[:, :24], rec[:, 27:28]], axis=1)).view([("k", "V25")]).ravel()
    return out


def categories(f, king_thr):
    s, w, npm = f["score"], f["wdl"], f["npm"]
    draw = (npm <= 6) & (((s <= 30) & (w == 1)) | ((s <= -100) & (w != 0)))
    king = (npm >= 6) & (f["queens"] >= 1) & (np.maximum(f["danger_stm"], f["danger_opp"]) >= king_thr)
    convert = (npm >= 4) & (((s >= 150) & (s <= 700)) | (f["mat_stm"] >= 2) | (np.abs(s - 100 * f["mat_stm"]) >= 80) & (np.abs(s) >= 80) & (np.sign(s) != np.sign(f["mat_stm"])) | f["imbalance"])
    quiet = (npm >= 8) & (s >= -350) & (s <= 20)
    cat = np.full(len(s), 4, dtype=np.uint8)              # REP
    for i, c, m in ((3, "QUIET", quiet), (2, "CONVERT", convert), (1, "KING", king), (0, "DRAW", draw)):
        cat = np.where(m, i, cat).astype(np.uint8)         # later (rarer) categories override
    return cat


def fen_keys(files):
    import chess
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from nnue_pack import pack_fen
    keys = set()
    for p in files:
        p = Path(p)
        if p.suffix == ".csv":
            fens = [r["fen"] for r in csv.DictReader(p.open(encoding="utf-8"))]
        elif p.suffix == ".json":
            fens = []
            def walk(o):
                if isinstance(o, dict):
                    for v in o.values(): walk(v)
                elif isinstance(o, list):
                    for v in o: walk(v)
                elif isinstance(o, str) and o.count("/") == 7 and " " in o:
                    fens.append(o)
            walk(json.loads(p.read_text(encoding="utf-8")))
        else:
            fens = [ln.split(";")[0].strip() for ln in p.read_text(encoding="utf-8").splitlines() if ln.count("/") == 7]
        for fen in fens:
            try:
                rec = pack_fen(fen, 0, 255, 0)
            except Exception:
                continue
            keys.add(bytes(rec[:24]) + bytes(rec[27:28]))
    return keys


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pack"); ap.add_argument("out")
    ap.add_argument("--budget", type=int, default=2_250_000); ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--exclude-fen", nargs="*", default=[]); ap.add_argument("--max-shards", type=int, default=0)
    a = ap.parse_args()
    pack, out = Path(a.pack), Path(a.out); out.mkdir(parents=True, exist_ok=True)
    man = json.loads((pack / "manifest.json").read_text())
    shards = [f for f in man["files"] if f["split"] == "train"]
    if a.max_shards: shards = shards[: a.max_shards]
    excl = fen_keys(a.exclude_fen) if a.exclude_fen else set()
    rng = np.random.default_rng(a.seed)
    cats, discord, strata, shard_of, row_of, excluded, keys, stms = [], [], [], [], [], [], [], []
    king_thr = None
    for si, sh in enumerate(shards):
        rec = np.fromfile(pack / sh["file"], dtype=np.uint8).reshape(-1, 32)
        for lo in range(0, len(rec), 100_000):
            f = features(rec[lo: lo + 100_000])
            if king_thr is None:
                mg = (f["npm"] >= 6) & (f["queens"] >= 1)
                king_thr = int(np.percentile(np.maximum(f["danger_stm"], f["danger_opp"])[mg], 90))
            c = categories(f, king_thr)
            phase = np.digitize(f["npm"], [5, 10]); matbin = np.digitize(f["mat_stm"], [-3, -1, 1, 4])
            cats.append(c); discord.append(f["discord"]); stms.append(f["stm"])
            strata.append((phase * 100 + f["stm"] * 50 + f["wdl"].astype(np.int32) * 5 + matbin).astype(np.int16))
            shard_of.append(np.full(len(c), si, dtype=np.int16)); row_of.append(np.arange(lo, lo + len(c), dtype=np.int32))
            excluded.append(np.fromiter((bytes(k) in excl for k in f["key"]), dtype=bool, count=len(c)) if excl else np.zeros(len(c), dtype=bool))
            keys.append(f["key"])
    cat = np.concatenate(cats); disc = np.concatenate(discord); strat = np.concatenate(strata)
    sh_a = np.concatenate(shard_of); row_a = np.concatenate(row_of); exc = np.concatenate(excluded)
    allkeys = np.concatenate(keys); stm_a = np.concatenate(stms)
    # keep one row per network identity (occupancy + pieces + side to move) inside the pool
    _, first = np.unique(allkeys, return_index=True)
    first_mask = np.zeros(len(cat), dtype=bool); first_mask[first] = True
    ok = first_mask & ~exc
    taken = np.zeros(len(cat), dtype=bool)
    chosen = {}
    for name in ORDER:
        i = ORDER.index(name)
        pool_n = int(round(a.budget * QUOTA[name] * RESERVE[name]))
        elig = np.flatnonzero(ok & ~taken & (cat == i))
        if name == "REP":                                                            # proportional stratified draw
            take = []
            sv, cnts = np.unique(strat[elig], return_counts=True)
            for s_, c_ in zip(sv, cnts):
                idx = elig[strat[elig] == s_]
                k = int(round(pool_n * c_ / len(elig)))
                take.append(rng.choice(idx, size=min(k, len(idx)), replace=False))
            sel = np.concatenate(take)
        else:
            w = np.where(disc[elig], 2.0, 1.0)
            key = rng.random(len(elig)) ** (1.0 / w)                                  # weighted sampling without replacement
            ranked = elig[np.argsort(-key)]
            side = stm_a[ranked]
            half = pool_n // 2                                                        # keep the side to move balanced (D6) inside every category
            first_half = [ranked[side == s_][:half] for s_ in (0, 1)]
            sel = np.concatenate(first_half)
            if len(sel) < pool_n:                                                     # one side ran short: fill from the best remaining rows
                rest = ranked[~np.isin(ranked, sel)]
                sel = np.concatenate([sel, rest[: pool_n - len(sel)]])
        rng.shuffle(sel)
        taken[sel] = True; chosen[name] = sel
    # interleave: rank fraction inside each category's own pool makes every prefix proportional
    rows = []
    for name, sel in chosen.items():
        frac = (np.arange(len(sel)) + rng.random(len(sel))) / max(1, len(sel))
        rows.append(np.stack([sel, np.full(len(sel), ORDER.index(name)), (frac * 1e9).astype(np.int64)], axis=1))
    rows = np.concatenate(rows); rows = rows[np.argsort(rows[:, 2], kind="stable")]
    gi = rows[:, 0]
    np.savez_compressed(out / "selection.npz", shard=sh_a[gi], row=row_a[gi], category=rows[:, 1].astype(np.uint8))
    rep = {"pack_manifest_sha256": hashlib.sha256((pack / "manifest.json").read_bytes()).hexdigest(), "budget": a.budget, "seed": a.seed, "king_danger_threshold": king_thr,
           "train_rows_scanned": int(len(cat)), "holdout_keys_loaded": len(excl), "excluded_by_fen_keys": int(exc.sum()), "duplicate_identity_rows_skipped": int((~first_mask).sum()),
           "category_row_counts_in_train": {n: int((cat == i).sum()) for i, n in enumerate(ORDER)},
           "pool": {n: int(len(s)) for n, s in chosen.items()}, "quota_target": {n: int(round(a.budget * QUOTA[n])) for n in ORDER},
           "pool_total": int(len(rows)), "stm_black_fraction_pool": {n: round(float(stm_a[s].mean()), 4) for n, s in chosen.items()}, "validation_files_read": 0}
    (out / "selection-report.json").write_text(json.dumps(rep, indent=1)); print(json.dumps(rep, indent=1))


if __name__ == "__main__":
    main()
