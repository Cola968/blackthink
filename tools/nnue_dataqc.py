#!/usr/bin/env python3
"""Data-quality report for a BTDATA pack (docs/V0.5/N1-PLAN.md gate D1-D5). Read-only; writes JSON + Markdown.

D1 pack verifies (checksums, no game in both splits) and no position in both splits; D2 no training position equals a position of the opening
sets used for strength tests; D3 labels are sane (game result rises monotonically with the score bin, Spearman >= 0.9, no unknown results);
D4 coverage of the 8 output buckets (a bucket with < 500 training rows is flagged weak, not failed); D5 no duplicate positions (network key: occupancy,
pieces, side to move) inside train or inside validation; D6 (added 2026-12-08 after the N1 finding) side-to-move balance: black-to-move fraction of the
train split in [0.40, 0.60].
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

import chess
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import nnue_pack as npk  # noqa: E402

WEAK_BUCKET_ROWS = 500


def keys_of(rec):
    """Position identity inside a pack: occupancy + piece nibbles + side to move (castling/ep/clocks are not stored)."""
    return [bytes(r[:24]) + bytes([r[27]]) for r in rec]


def opening_keys(root):
    keys = set()
    files = sorted((root / "tools/openings").glob("*.txt"))
    for f in files:
        for line in f.read_text().splitlines():
            if not line.strip() or line.startswith("#"):
                continue
            b = chess.Board()
            for mv in line.split():
                b.push_uci(mv)
                keys.add(keys_of([np.frombuffer(npk.pack_board(b, 0, 1, 0), dtype=np.uint8)])[0])
    # the independent Codex opening set of the V0.4 acceptance (EPD lines), if present in the repository history
    try:
        epd = subprocess.run(["git", "show", "origin/codex/review-v04:docs/test-logs/v0.4/matches/codex-f1-vs-seeq-20261208/openings.epd"],
                             capture_output=True, text=True, cwd=root, check=True).stdout
        files.append(Path("codex-openings-20261208.epd"))
        for line in epd.splitlines():
            if line.strip():
                b = chess.Board(" ".join(line.split()[:4]) + " 0 1")
                keys.add(keys_of([np.frombuffer(npk.pack_board(b, 0, 1, 0), dtype=np.uint8)])[0])
    except Exception:
        pass
    return keys, [f.name for f in files]


def spearman(x, y):
    rx, ry = np.argsort(np.argsort(x)), np.argsort(np.argsort(y))
    return float(np.corrcoef(rx, ry)[0, 1])


def bucket_label_diagnostics(bucket, score, wdl):
    """Report label reliability without relabelling or changing D1-D6."""
    result = []
    for k in range(8):
        mask = bucket == k
        x, y = score[mask], wdl[mask]
        known = y != 255
        win_score = known & (x >= 300)
        loss_score = known & (x <= -300)
        result.append({
            "bucket": k, "rows": int(len(x)), "unknown": int((~known).sum()),
            "wdl_loss_draw_win": [int((y == i).sum()) for i in (0, 1, 2)],
            "score_ge_300_known": int(win_score.sum()),
            "score_ge_300_draw": int((win_score & (y == 1)).sum()),
            "score_ge_300_loss": int((win_score & (y == 0)).sum()),
            "score_le_minus300_known": int(loss_score.sum()),
            "score_le_minus300_draw": int((loss_score & (y == 1)).sum()),
            "score_le_minus300_win": int((loss_score & (y == 2)).sum()),
        })
    return result


def split_stats(rec, *, diagnostics=False):
    # BTDATA stores every statistic needed by these gates explicitly.
    # No NNUE features, PST computation, or Torch tensor is needed.
    if not len(rec):raise ValueError("empty train or validation split")
    score=rec[:,24:26].copy().view("<i2").ravel().astype(np.float32)
    wdl=rec[:,26]
    pieces=np.empty(len(rec),dtype=np.int64)
    for start in range(0,len(rec),npk._CHUNK):
        pieces[start:start+npk._CHUNK]=npk.record_piece_counts(rec[start:start+npk._CHUNK])
    bucket=np.clip((pieces-2)//4,0,7)
    games = rec[:, 28:32].copy().view("<u4").ravel()
    per_game = np.bincount(np.unique(games, return_inverse=True)[1])
    bins = np.arange(-1000, 1001, 200)
    centre, mean_wdl, count = [], [], []
    known = wdl != 255
    for lo, hi in zip(bins[:-1], bins[1:]):
        m = known & (score >= lo) & ((score < hi) if hi < 1000 else (score <= hi))
        if m.sum() >= 20:
            centre.append((lo + hi) / 2); mean_wdl.append(float(wdl[m].mean() / 2)); count.append(int(m.sum()))
    report = {"rows": int(len(rec)), "games": int(len(per_game)), "rows_per_game_mean": float(per_game.mean()),
            "rows_per_game_p50_p90_max": [int(np.percentile(per_game, 50)), int(np.percentile(per_game, 90)), int(per_game.max())],
            "unknown_results": int((~known).sum()), "result_counts_stm_loss_draw_win": [int((wdl == k).sum()) for k in (0, 1, 2)],
            "score_cp": {"mean": float(score.mean()), "std": float(score.std()), "abs_p50": float(np.percentile(np.abs(score), 50)),
                         "abs_p90": float(np.percentile(np.abs(score), 90)), "abs_gt_500_fraction": float((np.abs(score) > 500).mean())},
            "stm_black_fraction": float(rec[:, 27].mean()),
            "bucket_rows": [int((bucket == k).sum()) for k in range(8)],
            "piece_count_p05_p50_p95": [int(np.percentile(pieces, q)) for q in (5, 50, 95)],
            "label_curve": {"score_bin_centre": centre, "mean_result_stm": mean_wdl, "rows": count},
            "label_spearman": spearman(centre, mean_wdl) if len(centre) >= 4 else None}


    if diagnostics:
        report["bucket_label_diagnostics"] = bucket_label_diagnostics(bucket, score, wdl)
    return report


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--pack", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path, help="prefix; writes <out>.json and <out>.md")
    ap.add_argument("--repo", type=Path, default=Path(__file__).resolve().parent.parent)
    ap.add_argument("--bucket-diagnostics", action="store_true", help="optional WDL vs score statistics per material bucket")
    a = ap.parse_args()
    verified,records,keys,dups,overlap_tv=npk.audit_pack(a.pack,keep_records=True)
    st=split_stats(records.pop("train"),diagnostics=a.bucket_diagnostics);sv=split_stats(records.pop("validation"),diagnostics=a.bucket_diagnostics)
    dup_train,dup_val=dups["train"],dups["validation"]
    okeys,ofiles=opening_keys(a.repo)
    opening=np.array(sorted(okeys),dtype="V25")
    overlap_open=npk._intersection_count(keys["train"],opening)
    overlap_open_val=npk._intersection_count(keys["validation"],opening)
    weak = [k for k, n in enumerate(st["bucket_rows"]) if n < WEAK_BUCKET_ROWS]
    gates = {"D1_pack_verified_no_split_overlap": overlap_tv == 0,
             "D2_no_opening_position_in_train": bool(okeys) and overlap_open == 0,
             "D3_labels_sane": (st["label_spearman"] or 0) >= 0.9 and st["unknown_results"] == 0,
             "D4_weak_buckets_reported_not_failed": True, "D5_no_duplicates": dup_train == 0 and dup_val == 0,
             "D6_side_to_move_balance": 0.40 <= st["stm_black_fraction"] <= 0.60}
    rep = {"pack_manifest_sha256": verified["manifest_sha256"], "label_source": verified["label_source"], "train": st, "validation": sv,
           "train_duplicates": dup_train, "validation_duplicates": dup_val, "train_validation_position_overlap": overlap_tv,
           "opening_sets_checked": ofiles, "opening_positions": len(okeys), "train_rows_equal_to_opening_position": overlap_open,
           "validation_rows_equal_to_opening_position": overlap_open_val, "weak_buckets_lt_500_rows": weak, "gates": gates,
           "all_gates_pass": all(gates.values())}
    a.out.with_suffix(".json").write_text(json.dumps(rep, indent=1, sort_keys=True))
    md = [f"# Data-quality report", "", f"pack manifest sha256 `{rep['pack_manifest_sha256']}`, labels: {rep['label_source']}", "",
          f"| | train | validation |", "|---|---|---|",
          f"| rows | {st['rows']} | {sv['rows']} |", f"| games | {st['games']} | {sv['games']} |",
          f"| rows per game (mean / p50 / p90 / max) | {st['rows_per_game_mean']:.1f} / {st['rows_per_game_p50_p90_max']} | {sv['rows_per_game_mean']:.1f} / {sv['rows_per_game_p50_p90_max']} |",
          f"| result stm loss/draw/win | {st['result_counts_stm_loss_draw_win']} | {sv['result_counts_stm_loss_draw_win']} |",
          f"| |score| median / p90 / >500 cp | {st['score_cp']['abs_p50']:.0f} / {st['score_cp']['abs_p90']:.0f} / {st['score_cp']['abs_gt_500_fraction']:.3f} | {sv['score_cp']['abs_p50']:.0f} / {sv['score_cp']['abs_p90']:.0f} / {sv['score_cp']['abs_gt_500_fraction']:.3f} |",
          f"| black to move | {st['stm_black_fraction']:.3f} | {sv['stm_black_fraction']:.3f} |",
          f"| pieces p5 / p50 / p95 | {st['piece_count_p05_p50_p95']} | {sv['piece_count_p05_p50_p95']} |",
          f"| rows per output bucket 0..7 | {st['bucket_rows']} | {sv['bucket_rows']} |", "",
          f"label sanity (train): Spearman(score bin, mean result) = {st['label_spearman']}; bins {st['label_curve']['score_bin_centre']} -> {[round(x, 3) for x in st['label_curve']['mean_result_stm']]}", "",
          f"duplicates train {dup_train}, validation {dup_val}; train∩validation positions: {overlap_tv}; opening sets {ofiles} ({len(okeys)} positions): train rows equal to an opening position {overlap_open}, validation {overlap_open_val}",
          f"weak buckets (< {WEAK_BUCKET_ROWS} training rows): {weak}", "", "gates: " + ", ".join(f"{k} = {'PASS' if v else 'FAIL'}" for k, v in gates.items()),
          f"**all gates pass: {rep['all_gates_pass']}**"]
    if a.bucket_diagnostics:
        md += ["", "## High-confidence score vs eventual result (diagnostic, not a gate)", "",
               "| split | bucket | rows | score >= +300: known/draw/loss | score <= -300: known/draw/win |",
               "|---|---:|---:|---:|---:|"]
        for split, stats in (("train", st), ("validation", sv)):
            for b in stats["bucket_label_diagnostics"]:
                md.append(f"| {split} | {b['bucket']} | {b['rows']} | {b['score_ge_300_known']}/{b['score_ge_300_draw']}/{b['score_ge_300_loss']} | {b['score_le_minus300_known']}/{b['score_le_minus300_draw']}/{b['score_le_minus300_win']} |")
    a.out.with_suffix(".md").write_text("\n".join(md) + "\n")
    print("\n".join(md))


if __name__ == "__main__":
    main()

