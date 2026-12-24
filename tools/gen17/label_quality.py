#!/usr/bin/env python3
"""Quality report of rows labelled by our own teacher: composition, calibration of sigmoid(cp/scale) against the game result per phase,
and static-vs-search error by simple board features. usage: label_quality.py ROWS.btd LABEL_DIR --nets GEN13.pt N7A.pt [--signals signals.npz]
The game result is that of the pool's self-play game (played by a different, weaker setup than the teacher). RESEARCH_ONLY."""
import argparse
from collections import Counter
import chess
import numpy as np
from hard_select import boards, labelled, static_eval, wexp


def features(b, stm):
    """Per-row features from board codes (python-chess bitboards)."""
    names = ('attacked_king', 'open_king', 'adv_passer', 'ocb_pure', 'ocb_any')
    f = {k: np.zeros(len(b), bool) for k in names}
    for i, row in enumerate(b):
        bb = chess.BaseBoard.empty()
        bb.set_piece_map({s: chess.Piece(int(c) % 6 + 1, bool(c < 6)) for s, c in enumerate(row) if c < 12})
        for colour in chess.COLORS:
            k = bb.king(colour); zone = chess.BB_KING_ATTACKS[k] | chess.BB_SQUARES[k]
            att = 0
            for s in chess.scan_forward(zone):
                att |= bb.attackers_mask(not colour, s)
            if chess.popcount(att & ~bb.pawns & ~bb.kings) >= 2:
                f['attacked_king'][i] = True
            step = 1 if colour else -1
            shield = sum(1 for df in (-1, 0, 1) for dr in (1, 2)
                         if 0 <= chess.square_file(k) + df < 8 and 0 <= chess.square_rank(k) + dr * step < 8
                         and bb.pawns & bb.occupied_co[colour] & chess.BB_SQUARES[chess.square(chess.square_file(k) + df, chess.square_rank(k) + dr * step)])
            if shield <= 1 and bb.queens & bb.occupied_co[not colour]:
                f['open_king'][i] = True
            enemy = bb.pawns & bb.occupied_co[not colour]
            for s in chess.scan_forward(bb.pawns & bb.occupied_co[colour]):
                r, fl = chess.square_rank(s), chess.square_file(s)
                rel = r if colour else 7 - r
                if rel >= 4 and not any(abs(chess.square_file(e) - fl) <= 1 and (chess.square_rank(e) - r) * step > 0 for e in chess.scan_forward(enemy)):
                    f['adv_passer'][i] = True
        w, bl = bb.bishops & bb.occupied_co[True], bb.bishops & bb.occupied_co[False]
        if chess.popcount(w) == 1 and chess.popcount(bl) == 1 and bool(w & chess.BB_LIGHT_SQUARES) != bool(bl & chess.BB_LIGHT_SQUARES):
            f['ocb_any'][i] = True
            f['ocb_pure'][i] = not (bb.knights | bb.rooks | bb.queens)
    return f


def fit_scale(cp, res):
    """Scale s of sigmoid(cp/s) with the smallest cross-entropy against the game result (draw = 0.5)."""
    grid = np.arange(100, 1205, 5)
    loss = [-(res * np.log(p) + (1 - res) * np.log(1 - p)).mean() for p in (np.clip(1 / (1 + np.exp(-cp / s)), 1e-7, 1 - 1e-7) for s in grid)]
    return int(grid[int(np.argmin(loss))])


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('rows'); p.add_argument('labels'); p.add_argument('--nets', nargs=2, required=True); p.add_argument('--index'); p.add_argument('--signals')
    a = p.parse_args()
    idx, d, lab = labelled(a.rows, a.labels, a.index)
    n0 = len(d); mate = lab[:, 4] != 0; none = lab[:, 5] & 4 != 0; ok = ~mate & ~none
    print(f'rows {n0}: mate score {mate.sum()}, no score {none.sum()}, in check {(lab[:, 5] & 2 != 0).mean():.3f}, best move capture/promotion {(lab[:, 5] & 1 != 0).mean():.3f}')
    d, lab = d[ok], lab[ok]; n = len(d)
    if a.signals:
        z = np.load(a.signals); assert np.array_equal(z['row'], idx[ok]), 'signals belong to other rows'
        s = [z['static_a'], z['static_b']]
    else:
        s = [static_eval(x, d) for x in a.nets]
    b, men, ph24, npm, mat = boards(d)
    cp = np.clip(lab[:, 0], -2000, 2000).astype(float); stm = d[:, 27]; res = d[:, 26]
    cnt = np.stack([(b == c).sum(1) for c in range(12)], 1); both = cnt[:, :6] + cnt[:, 6:]
    P, N_, B_, R, Q = (both[:, i] for i in range(5))
    print(f'\nblack to move {stm.mean():.4f}; decided |cp|>500 {(abs(cp) > 500).mean():.3f}; >1000 {(abs(cp) > 1000).mean():.3f}; clipped at 2000 {(abs(cp) >= 2000).mean():.3f}; balanced <100 {(abs(cp) < 100).mean():.3f}')
    print(f'mean cp side to move {cp.mean():.1f}; game phase 20-24 {(ph24 >= 20).mean():.3f}, 9-19 {((ph24 >= 9) & (ph24 < 20)).mean():.3f}, 0-8 {(ph24 <= 8).mean():.3f}')
    print(f'men 25-32 {(men >= 25).mean():.3f}, 13-24 {((men >= 13) & (men < 25)).mean():.3f}, 6-12 {((men >= 6) & (men < 13)).mean():.3f}, <=5 {(men <= 5).mean():.3f}; games {len(np.unique(d[:, 28:32].copy().view("<u4")))}')
    c = Counter(mat.tolist()); top = c.most_common()

    def name(i):
        side = [''.join(l * int(cnt[i, o + t]) for t, l in ((4, 'Q'), (3, 'R'), (2, 'B'), (1, 'N'), (0, 'P'))) for o in (0, 6)]
        return 'K%s-K%s' % tuple(side)
    print(f'material configurations {len(c)}; top 20 cover {sum(v for _, v in top[:20]) / n:.3f}, top 500 {sum(v for _, v in top[:500]) / n:.3f}, singletons {sum(v == 1 for v in c.values())}')
    print('most frequent:', ', '.join(f'{name(int(np.argmax(mat == k)))} {v / n:.4f}' for k, v in top[:8]))

    known = res <= 2; r = res / 2.0
    print(f'\ncalibration (rows with result {known.sum()}; loss/draw/win {[round(float((res[known] == k).mean()), 3) for k in (0, 1, 2)]})')
    edges = [-2001, -800, -400, -200, -75, 75, 200, 400, 800, 2001]
    for label, m in (('all', known), ('25-32 men', known & (men >= 25)), ('13-24', known & (men >= 13) & (men < 25)), ('2-12', known & (men < 13))):
        print(f'  {label}: n {m.sum()}, draws {(res[m] == 1).mean():.3f}, best scale {fit_scale(cp[m], r[m])}, MSE(sigmoid(cp/400), result) {((wexp(cp[m]) - r[m]) ** 2).mean():.4f}')
        cells = []
        for lo, hi in zip(edges, edges[1:]):
            x = m & (cp > lo) & (cp <= hi)
            if x.sum() >= 100:
                cells.append(f'({lo},{hi}] exp {wexp(cp[x]).mean():.3f} got {r[x].mean():.3f}')
        print('    ' + '; '.join(cells))

    f = features(b, stm)
    pawns_only = (N_ + B_ + R + Q) == 0
    e = [np.abs(wexp(x) - wexp(cp)) for x in s]
    ec = [np.abs(np.clip(x, -2000, 2000) - cp) for x in s]
    quiet = lab[:, 5] & 3 == 0
    cats = [('all', np.ones(n, bool)), ('queens on (both)', (cnt[:, 4] > 0) & (cnt[:, 10] > 0)), ('queenless', Q == 0),
            ('queen vs no queen', (cnt[:, 4] > 0) != (cnt[:, 10] > 0)), ('king attacked by 2+ pieces, queens', f['attacked_king'] & (Q > 0)),
            ('open king (<=1 shield) vs queen', f['open_king']), ('advanced passer', f['adv_passer']), ('pawn ending', pawns_only),
            ('rook ending', (R > 0) & (N_ + B_ + Q == 0)), ('minor ending', (R + Q == 0) & (N_ + B_ > 0)), ('queen ending', (Q > 0) & (N_ + B_ + R == 0)),
            ('opposite bishops, pure', f['ocb_pure']), ('opposite bishops + pieces', f['ocb_any'] & ~f['ocb_pure']),
            ('non-pawn material unequal', (cnt[:, 1:5] != cnt[:, 7:11]).any(1)), ('pawns differ by 2+', np.abs(cnt[:, 0] - cnt[:, 6]) >= 2), ('<=12 men', men <= 12)]
    print('\nstatic vs 20k search: |dW| = |sigmoid(static/400) - sigmoid(search/400)|, dcp = mean |clip2000 difference|; Q = quiet rows only')
    print(f'{"category":38s} {"share":>6s} {"dW A":>6s} {"dW B":>6s} {"Q n":>6s} {"Q dW A":>7s} {"Q dW B":>7s} {"Q dcp A":>8s} {"Q sign A":>8s}')
    for label, m in cats:
        q = m & quiet
        if q.sum() < 50:
            print(f'{label:38s} {m.mean():6.3f} too few quiet rows ({q.sum()})'); continue
        sign = (np.sign(s[0][q]) != np.sign(cp[q]))[np.abs(cp[q]) > 100].mean()
        print(f'{label:38s} {m.mean():6.3f} {e[0][m].mean():6.3f} {e[1][m].mean():6.3f} {q.sum():6d} {e[0][q].mean():7.3f} {e[1][q].mean():7.3f} {ec[0][q].mean():8.0f} {sign:8.3f}')


if __name__ == '__main__':
    main()
