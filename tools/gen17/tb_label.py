#!/usr/bin/env python3
"""Exact WDL targets from Syzygy tables for pool rows with few men. usage: tb_label.py ROWS.btd OUT.btd --tb DIR [--max-men 5] [--verify 2000]
Score = +-2000 cp or 0 (side to move), result byte = the tablebase result; cursed win and blessed loss count as draw. Probed with a
halfmove clock of 0 and without en passant (BTDATA1 stores neither). Rows that keep a castling right or whose table is missing are left
out. OUT.npy holds the indices into ROWS, OUT.json the counts. --verify checks that many rows against a one-ply minimax. RESEARCH_ONLY."""
import argparse, json, sys
from collections import Counter
from pathlib import Path
import chess
import chess.syzygy
import numpy as np
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))
from own_label import board_of  # noqa: E402


def exact(wdl):
    """Syzygy WDL -2..2 -> -1, 0, 1 under the fifty-move rule."""
    return (wdl == 2) - (wdl == -2)


def minimax(tb, b):
    if b.is_checkmate():
        return -1
    if b.is_stalemate() or b.is_insufficient_material():
        return 0
    best = -1
    for m in list(b.legal_moves):
        b.push(m)
        v = 0 if b.is_stalemate() or b.is_insufficient_material() else 1 if b.is_checkmate() else -exact(tb.probe_wdl(b))
        b.pop()
        best = max(best, v)
    return best


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('rows'); p.add_argument('out', type=Path); p.add_argument('--tb', required=True); p.add_argument('--max-men', type=int, default=5)
    p.add_argument('--verify', type=int, default=0); a = p.parse_args()
    d = np.memmap(a.rows, np.uint8, 'r').reshape(-1, 32)
    bits = np.array([bin(i).count('1') for i in range(256)], np.uint8)
    idx = np.concatenate([i + np.flatnonzero(bits[d[i:i + 1000000, :8]].sum(1) <= a.max_men) for i in range(0, len(d), 1000000)])
    out = np.array(d[idx]); keep = np.zeros(len(idx), bool); val = np.zeros(len(idx), np.int8)
    missing = Counter(); castling = 0; game = Counter(); wrong = checked = 0
    pick = set(np.random.default_rng(1).choice(len(idx), min(a.verify, len(idx)), replace=False).tolist())
    with chess.syzygy.open_tablebase(a.tb) as tb:
        for i, rec in enumerate(out):
            b = board_of(rec.tobytes())
            if b.castling_rights:
                castling += 1; continue
            try:
                v = exact(tb.probe_wdl(b))
                if i in pick:
                    checked += 1; wrong += minimax(tb, b) != v
            except KeyError:   # chess.syzygy.MissingTableError
                missing[chess.popcount(b.occupied)] += 1; continue
            keep[i] = True; val[i] = v
    out, val, idx = out[keep], val[keep], idx[keep]
    res = out[:, 26].copy(); known = res <= 2
    for tbv in (-1, 0, 1):
        for r in (0, 1, 2):
            game[f'tb {("loss", "draw", "win")[tbv + 1]} game {("loss", "draw", "win")[r]}'] = int((known & (val == tbv) & (res == r)).sum())
    out[:, 24:26] = (val.astype('<i2') * 2000).reshape(-1, 1).view(np.uint8); out[:, 26] = (val + 1).astype(np.uint8)
    out.tofile(a.out); np.save(a.out.with_suffix('.npy'), idx)
    info = dict(rows=len(out), rows_total=len(d), skipped_castling=castling, missing_table_by_men=dict(missing),
                loss_draw_win=[int((val == v).sum()) for v in (-1, 0, 1)], game_result_differs=int((known & (res != val + 1)).sum()),
                game_vs_tb=dict(game), verified=checked, verify_mismatches=int(wrong))
    a.out.with_suffix('.json').write_text(json.dumps(info, indent=1)); print(json.dumps(info, indent=1))


if __name__ == '__main__':
    main()
