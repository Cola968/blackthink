#!/usr/bin/env python3
"""Phase 2-4: analyse the pilot labels. Errors are mean squared differences of win probabilities sigmoid(cp/400) against the 200k search
(a reference, not the truth). Position selection and adaptive-budget policies are simulated on the measured labels."""
import json, sys
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).parent))
import common as c

OUT = Path(c.W_DIR) / 'gen2-run/n7/dfqs'
B = (2500, 10000, 40000, 100000, 200000)


def load():
    z = np.load(OUT / 'pilot-set.npz')
    rows = sorted((json.loads(x) for x in (OUT / 'labels.jsonl').read_text().splitlines()), key=lambda r: r['i'])
    rows = [r for r in rows if all(r[str(n)]['cp'] is not None for n in B) and r['static'] is not None]
    idx = np.array([r['i'] for r in rows])
    return z['rec'][idx], z['shard'][idx], rows, int(z['excluded']), int(z['drawn'])


def classes(rec, rows):
    b = c.boards(rec); cnt = c.counts(b); pieces = (b != c.EMPTY).sum(1)
    check_or_capture = np.zeros(len(rows), bool)
    for i, r in enumerate(rows):
        m = r['200000']['best']
        if len(m) >= 4:
            to = (ord(m[2]) - 97) + 8 * (int(m[3]) - 1)
            check_or_capture[i] = b[i, to] != c.EMPTY
    npm = c.material(cnt)
    pawns_only = npm == 0
    return {'all': np.ones(len(rows), bool), 'opening (>=26 pieces)': pieces >= 26, 'middlegame (14-25)': (pieces >= 14) & (pieces < 26),
            'endgame (<=13)': pieces < 14, 'pawn endgame': pawns_only, 'rook endgame': (cnt[:, 3] + cnt[:, 9] > 0) & (npm <= 10) & (cnt[:, 1] + cnt[:, 2] + cnt[:, 4] + cnt[:, 7] + cnt[:, 8] + cnt[:, 10] == 0),
            'best move is a capture': check_or_capture, 'best move is quiet': ~check_or_capture,
            'material imbalance >=2': np.abs((cnt[:, :6] * [1, 3, 3, 5, 9, 0]).sum(1) - (cnt[:, 6:] * [1, 3, 3, 5, 9, 0]).sum(1)) >= 2}


def metrics(x, ref, mask):
    x, ref = x[mask], ref[mask]
    if not mask.sum(): return None
    clip = lambda v: np.clip(v, -2000, 2000)
    flip = (np.abs(x) > 50) & (np.abs(ref) > 50) & (np.sign(x) != np.sign(ref))
    return dict(n=int(mask.sum()), mse_wp=float(((c.winprob(x) - c.winprob(ref)) ** 2).mean()), mae_cp=float(np.abs(clip(x) - clip(ref)).mean()),
                median_abs_cp=float(np.median(np.abs(clip(x) - clip(ref)))), sign_flip=float(flip.mean()))


def main():
    rec, shard, rows, excluded, drawn = load()
    n = len(rows)
    cp = {k: np.array([r[str(k)]['cp'] for r in rows], float) for k in B}
    t = {k: np.array([r[str(k)]['t'] for r in rows]) for k in B}
    nodes = {k: np.array([r[str(k)]['nodes'] for r in rows]) for k in B}
    cp['stored'] = c.scores(rec).astype(float)
    cp['static'] = np.array([r['static'] for r in rows], float)
    ref = cp[200000]
    res = dict(positions=n, excluded_castling_ambiguous=excluded, drawn=drawn, reference='200000 nodes, same engine family', classes={}, cost={}, per_shard={})
    for name, mask in classes(rec, rows).items():
        res['classes'][name] = {str(k): metrics(cp[k], ref, mask) for k in ('stored', 'static', 2500, 10000, 40000, 100000)}
    for i in range(int(shard.max()) + 1):
        m = shard == i
        res['per_shard'][str(i)] = dict(stored=metrics(cp['stored'], ref, m), static=metrics(cp['static'], ref, m))
    for k in B:
        best = np.array([r[str(k)]['best'] for r in rows]); bref = np.array([r['200000']['best'] for r in rows])
        res['cost'][str(k)] = dict(mean_seconds=float(t[k].mean()), mean_nodes_reported=float(nodes[k].mean()), bestmove_as_200k=float((best == bref).mean()))
    # the 200k reference against 1M on the control subset
    deep = [i for i, r in enumerate(rows) if '1000000' in r]
    if deep:
        d = np.array([rows[i]['1000000']['cp'] for i in deep], float)
        m = np.ones(len(deep), bool)
        res['control_1M'] = {str(k): metrics(cp[k][deep], d, m) for k in ('stored', 2500, 10000, 40000, 100000, 200000)}
        res['control_1M_seconds'] = float(np.mean([rows[i]['1000000']['t'] for i in deep]))
    # results of the games against each label (Brier score)
    wdl = rec[:, 26].astype(float); ok = wdl < 3
    res['brier_vs_game_result'] = {str(k): float(((c.winprob(cp[k])[ok] - wdl[ok] / 2) ** 2).mean()) for k in ('stored', 'static', 2500, 10000, 40000, 100000, 200000)}
    res['stored_vs_fresh_2500'] = metrics(cp['stored'], cp[2500], np.ones(n, bool))
    # Phase 3: which cheap signals find positions whose stored label is far from the reference?
    err = (c.winprob(cp['stored']) - c.winprob(ref)) ** 2
    wp = c.winprob
    signals = {'random': np.random.default_rng(1).random(n),
               'static net vs stored label': np.abs(wp(cp['static']) - wp(cp['stored'])),
               'result surprise |stored - game result|': np.where(ok, np.abs(wp(cp['stored']) - wdl / 2), 0),
               'balanced score (near 0)': -np.abs(cp['stored']),
               '2.5k vs stored': np.abs(wp(cp[2500]) - wp(cp['stored'])),
               '10k vs 2.5k (costs 12.5k nodes)': np.abs(wp(cp[10000]) - wp(cp[2500])),
               'static vs 2.5k (costs 2.5k nodes)': np.abs(wp(cp['static']) - wp(cp[2500]))}
    res['selection'] = {}
    for name, s in signals.items():
        order = np.argsort(-s, kind='stable')
        res['selection'][name] = {f'top {int(q*100)} %': float(err[order[:int(q * n)]].sum() / err.sum()) for q in (0.05, 0.10, 0.25)}
    # Phase 4: policies at (about) equal node budget; error of the resulting label set against the reference
    base = (wp(cp[2500]) - wp(ref)) ** 2
    e = {k: (wp(cp[k]) - wp(ref)) ** 2 for k in B}
    pol = {'A uniform 2.5k': (2500.0, base.mean()), 'A uniform 10k': (10000.0, e[10000].mean()), 'A uniform 40k': (40000.0, e[40000].mean())}
    rng = np.random.default_rng(2)
    sig_static = np.abs(wp(cp['static']) - wp(cp[2500]))
    for share in (0.10, 0.25):
        k = int(share * n)
        pick = rng.permutation(n)[:k]
        x = base.copy(); x[pick] = e[40000][pick]
        pol[f'B random {int(share*100)} % at 40k'] = (2500 + share * 40000, x.mean())
        pick = np.argsort(-sig_static)[:k]
        x = base.copy(); x[pick] = e[40000][pick]
        pol[f'C priority {int(share*100)} % (static vs 2.5k) at 40k'] = (2500 + share * 40000, x.mean())
    first = np.argsort(-sig_static)[:int(0.30 * n)]
    second = first[np.argsort(-np.abs(wp(cp[10000]) - wp(cp[2500]))[first])][:int(0.08 * n)]
    x = base.copy(); x[first] = e[10000][first]; x[second] = e[100000][second]
    pol['D staged 30 % at 10k, then 8 % at 100k'] = (2500 + 0.30 * 10000 + 0.08 * 100000, x.mean())
    res['policies'] = {k: dict(nodes_per_position=v[0], mse_wp=float(v[1])) for k, v in pol.items()}
    res['note'] = 'errors against a deeper search of the same engine family; they are not playing strength'
    (OUT / 'analysis.json').write_text(json.dumps(res, indent=1), encoding='utf-8')
    print(json.dumps({k: res[k] for k in ('positions', 'selection', 'policies', 'cost', 'brier_vs_game_result')}, indent=1))


if __name__ == '__main__':
    main()
