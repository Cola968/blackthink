#!/usr/bin/env python3
"""Independent D1-D5 audit for an N1 JSONL dataset and BTDATA pack."""
import argparse
import json
import math
import sys
from collections import Counter, defaultdict
from pathlib import Path

import chess

sys.path.insert(0, str(Path(__file__).resolve().parent))
import nnue_data as nd  # noqa: E402
import nnue_pack as npk  # noqa: E402


def ranks(values):
    order = sorted(range(len(values)), key=lambda i: values[i])
    out = [0.0] * len(values)
    i = 0
    while i < len(order):
        j = i + 1
        while j < len(order) and values[order[j]] == values[order[i]]:
            j += 1
        rank = (i + 1 + j) / 2.0
        for k in order[i:j]:
            out[k] = rank
        i = j
    return out


def spearman(x, y):
    rx, ry = ranks(x), ranks(y)
    mx, my = sum(rx) / len(rx), sum(ry) / len(ry)
    cov = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    sx = math.sqrt(sum((a - mx) ** 2 for a in rx))
    sy = math.sqrt(sum((b - my) ** 2 for b in ry))
    return cov / (sx * sy) if sx and sy else 0.0


def audit(dataset, pack, openings):
    dataset, pack = Path(dataset), Path(pack)
    d1 = nd.verify_dataset(dataset)
    p1 = npk.verify_pack(pack)
    if sum(p1["rows"].values()) != d1["positions"]:
        raise ValueError("D1 failed: packed row count differs from the verified JSONL dataset")
    manifest = nd.read_json(dataset / "manifest.json")
    expected_opening_ids = set(manifest["export"].get("opening_exclusion_positions", []))
    raw_hashes, all_opening_ids = [], set()
    for path in openings:
        raw, ids = nd.opening_positions(path)
        raw_hashes.append(nd.digest(raw))
        all_opening_ids.update(ids)
    if not expected_opening_ids or not all_opening_ids.issubset(expected_opening_ids):
        raise ValueError("D2 failed: evaluation openings are not covered by the export exclusion manifest")
    if manifest["export"].get("opening_exclusion_sha256") != nd.digest(
            b"".join(Path(p).read_bytes() for p in openings)):
        raise ValueError("D2 opening exclusion source hash mismatch")

    score_bins, piece_counts, bucket_counts = defaultdict(list), Counter(), Counter()
    seen = set()
    duplicate_count = 0
    overlap_count = 0
    train_rows = 0
    unknown = 0
    with (dataset / "manifest.json").open(encoding="utf-8") as f:
        dm = json.load(f)
    for entry in dm["files"]:
        split = entry["file"].split("-")[0]
        with (dataset / entry["file"]).open(encoding="utf-8") as f:
            for line in f:
                row = json.loads(line)
                board = chess.Board(row["fen"])
                lid = nd.leakage_id(board)
                if lid in all_opening_ids:
                    overlap_count += 1
                if lid in seen:
                    duplicate_count += 1
                seen.add(lid)
                pieces = len(board.piece_map())
                bucket = min(7, max(0, (pieces - 2) // 4))
                piece_counts[str(pieces)] += 1
                if split == "train":
                    train_rows += 1
                    bucket_counts[bucket] += 1
                if row["result_stm"] is None:
                    unknown += 1
                else:
                    score = row["score_cp"]
                    b = min(20, max(0, (score + 1000) // 100))
                    score_bins[b].append(row["result_stm"])
    bins = sorted(score_bins)
    means = [sum(score_bins[b]) / len(score_bins[b]) for b in bins]
    rho = spearman(bins, means) if len(bins) >= 3 else 0.0
    bucket_report = {str(b): {"train_rows": bucket_counts[b], "weak_lt_500": bucket_counts[b] < 500}
                     for b in range(8)}
    result = {
        "D1": {"pass": True, "dataset": d1, "pack": p1},
        "D2": {"pass": overlap_count == 0, "opening_hashes": raw_hashes,
               "opening_positions": len(all_opening_ids), "dataset_overlap_rows": overlap_count},
        "D3": {"pass": unknown == 0 and rho >= 0.9, "spearman_score_bin_vs_mean_result": rho,
               "populated_bins": len(bins), "unknown_result_rows": unknown,
               "bins": {str(b): {"rows": len(score_bins[b]), "mean_result_stm": sum(score_bins[b]) / len(score_bins[b])}
                        for b in bins}},
        "D4": {"piece_counts": dict(sorted(piece_counts.items(), key=lambda item: int(item[0]))),
               "training_buckets": bucket_report},
        "D5": {"pass": duplicate_count == 0, "duplicate_rows": duplicate_count,
               "training_rows": train_rows},
        "total_positions": d1["positions"],
    }
    result["pass"] = result["D1"]["pass"] and result["D2"]["pass"] and result["D3"]["pass"] and result["D5"]["pass"]
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--dataset", required=True, type=Path)
    p.add_argument("--pack", required=True, type=Path)
    p.add_argument("--openings", required=True, type=Path, nargs="+")
    p.add_argument("--out", required=True, type=Path)
    a = p.parse_args()
    report = audit(a.dataset, a.pack, a.openings)
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2, sort_keys=True))
    if not report["pass"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()

