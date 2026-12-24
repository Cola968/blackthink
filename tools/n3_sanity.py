#!/usr/bin/env python3
"""Sanity check of a finished BTDATA1 pack (N3 overnight pipeline, step a).

  n3_sanity.py --pack PACK --out report.json [--sample 200000] [--seed 1]

Counts positions per split, side-to-move split, extreme-score share, unknown results, and decodes a random sample of records into boards that are checked
for legality (python-chess `Board.is_valid()`: kings, pawns on back ranks, piece counts, side not to move in check, ...).
Exit code 0 = fine, 2 = severe data error (the reason is in the JSON and on stderr). Read-only.
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np

TOOLS = Path(__file__).resolve().parent
sys.path.insert(0, str(TOOLS))
import nnue_train as nt  # noqa: E402

try:
    import chess
except ImportError:  # the check degrades to the structural part
    chess = None


def decode_board(rec):
    occ = int(np.frombuffer(rec[:8].tobytes(), dtype="<u8")[0])
    nib = rec[8:24]
    sq = [s for s in range(64) if occ >> s & 1]
    if len(sq) > 32:
        return None
    b = chess.Board(None)
    for k, s in enumerate(sq):
        code = int(nib[k // 2]) >> (4 * (k % 2)) & 15
        if code > 11:
            return None
        b.set_piece_at(s, chess.Piece(code % 6 + 1, chess.WHITE if code < 6 else chess.BLACK))
    b.turn = chess.WHITE if int(rec[27]) == 0 else chess.BLACK
    return b


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--pack", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--sample", type=int, default=200000)
    ap.add_argument("--seed", type=int, default=1)
    a = ap.parse_args()
    rng = np.random.default_rng(a.seed)
    res = {"pack": str(a.pack), "splits": {}, "problems": []}
    for split in ("train", "validation"):
        d = nt.load_split(a.pack, split)  # also verifies shard checksums
        n = int(d.shape[0])
        score = d[:, 24:26].copy().view("<i2").reshape(-1).astype(np.int64)
        wdl = d[:, 26]
        stm = d[:, 27]
        s = {"rows": n, "black_to_move_fraction": float((stm == 1).mean()), "white_to_move_fraction": float((stm == 0).mean()),
             "score_abs_median": float(np.median(np.abs(score))), "score_abs_p90": float(np.percentile(np.abs(score), 90)),
             "score_abs_gt500": float((np.abs(score) > 500).mean()), "score_abs_gt900": float((np.abs(score) > 900).mean()),
             "score_abs_max": int(np.abs(score).max()), "unknown_result_fraction": float((wdl == 255).mean()),
             "result_stm_loss_draw_win": [int((wdl == i).sum()) for i in (0, 1, 2)]}
        idx = rng.choice(n, size=min(a.sample, n), replace=False)
        bad = 0
        if chess is not None:
            for i in idx:
                b = decode_board(d[i])
                if b is None or not b.is_valid():
                    bad += 1
        s["sampled"] = int(idx.size)
        s["invalid_sampled"] = bad
        s["invalid_fraction"] = bad / max(1, idx.size)
        s["board_check"] = "python-chess is_valid()" if chess is not None else "skipped (python-chess missing)"
        res["splits"][split] = s
        if s["invalid_fraction"] > 0.001:
            res["problems"].append(f"{split}: {s['invalid_fraction']:.4%} of sampled records decode to illegal boards")
        if not 0.40 <= s["black_to_move_fraction"] <= 0.60:
            res["problems"].append(f"{split}: black-to-move fraction {s['black_to_move_fraction']:.3f} outside [0.40, 0.60]")
        if s["unknown_result_fraction"] > 0.0:
            res["problems"].append(f"{split}: {s['unknown_result_fraction']:.4%} unknown results")
        if s["score_abs_max"] > 1000:
            res["problems"].append(f"{split}: |score| up to {s['score_abs_max']} cp (> exporter max 1000)")
        if s["score_abs_gt900"] > 0.15:
            res["problems"].append(f"{split}: {s['score_abs_gt900']:.1%} of labels beyond 900 cp")
    res["ok"] = not res["problems"]
    a.out.write_text(json.dumps(res, indent=1, sort_keys=True))
    print(json.dumps({k: res[k] for k in ("ok", "problems")}))
    for sp, s in res["splits"].items():
        print(f"{sp}: rows {s['rows']}, black {s['black_to_move_fraction']:.3f}, |cp|>500 {s['score_abs_gt500']:.3f}, invalid {s['invalid_sampled']}/{s['sampled']}")
    sys.exit(0 if res["ok"] else 2)


if __name__ == "__main__":
    main()
