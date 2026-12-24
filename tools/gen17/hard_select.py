#!/usr/bin/env python3
"""Pick hard positions from rows already labelled by OUR OWN teacher, without any further search, and plan an equal-budget experiment.
usage: hard_select.py ROWS.btd LABEL_DIR OUT_DIR --nets GEN13.pt N7A.pt [--index FILE.npy] [--hard-frac 0.1]
LABEL_DIR: own_label.py parts (contiguous from 0) for the first rows of ROWS (or of --index).
Signals, in win expectation w = sigmoid(cp/400): |static A - search|, |static A - static B|, |search - game result|; their ranks
are summed with --weights. In check / best move capture or promotion rows are not "hard" candidates (--tactical keeps them).

Mixture 70/20/10 = representative / hard / endgame-special (non-pawn material of both sides <= 16, at least 5 men). N = hard / 0.2.
Control: N representative rows. Both arms get the same TOTAL teacher nodes; the screening labels of the whole pool are charged to the
mixture (--screen-free does not charge the pool rows that the mixture does not train on).
OUT_DIR: rep.npy hard.npy endgame.npy control.npy (indices into ROWS), rep.btd (20k labels already there), mixture.json (commands,
budgets), recipe.json (arms "mix" and "control" for tools/research_scaling/run.py). RESEARCH_ONLY."""
import argparse, json, sys
from pathlib import Path
import numpy as np
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import data_audit, holdout_manifest as hm  # noqa: E402,E401
PART = 20000


def labelled(rows, labels, index=None):
    """-> (row indices, BTDATA rows, int16 labels) of all finished contiguous parts."""
    parts = sorted(Path(labels).glob('part-?????.npy'))
    assert parts and [int(f.stem[5:]) for f in parts] == list(range(len(parts))), 'label parts must be contiguous from 0'
    lab = np.concatenate([np.load(f) for f in parts])
    d = np.memmap(rows, np.uint8, 'r').reshape(-1, 32)
    idx = np.load(index)[:len(lab)] if index else np.arange(len(lab))
    return idx, np.array(d[idx]), lab


def static_eval(pt, d, batch=4096):
    """Static evaluation of a .pt checkpoint in cp, side to move."""
    import torch
    import nnue_train as T
    torch.set_num_threads(1)
    c = torch.load(pt, map_location='cpu', weights_only=True); cfg = c['config']
    net = T.BTNet(cfg['hidden'], 1, qat=True, arch=int(cfg['arch'][-1]), scheme=cfg.get('bucket_scheme', 0)); net.load_state_dict(c['model']); net.eval()
    out = np.empty(len(d), np.float32)
    with torch.no_grad():
        for i in range(0, len(d), batch):
            q = T.decode(torch.from_numpy(d[i:i + batch].copy()), net.arch, net.scheme, need_classical=False)
            out[i:i + batch] = net(q['f_stm'], q['f_nstm'], q['bucket']).numpy() * 400
    return out


def wexp(cp):
    return 1 / (1 + np.exp(-np.clip(np.asarray(cp, np.float64), -4000, 4000) / 400))


def rank01(x):
    r = np.empty(len(x)); r[np.argsort(x, kind='stable')] = np.arange(len(x))
    return r / max(1, len(x) - 1)


def boards(d):
    """-> board codes (n,64; colour*6+type, 12 empty), men, game phase 0..24, non-pawn material points, colour-blind material key."""
    b = hm.record_boards(d)[0]
    cnt = np.stack([(b == c).sum(1) for c in range(12)], 1)
    npm = (cnt[:, :6] + cnt[:, 6:]) @ np.array([0, 3, 3, 5, 9, 0])
    side = [cnt[:, o:o + 5] @ (16 ** np.arange(5)) for o in (0, 6)]
    key = np.minimum(*side) * (1 << 20) + np.maximum(*side)
    return b, cnt.sum(1), np.minimum(data_audit.NPM[b].sum(1), 24), npm, key


def greedy(order, k, game, mat, phase, per_game, per_material, per_phase):
    """First k rows of `order` that respect the diversity caps (phase: 0 = 25-32 men, 1 = 13-24, 2 = fewer)."""
    used = ({}, {}, {}); out = []
    for i in order:
        keys = (int(game[i]), int(mat[i]), int(phase[i]))
        if any(u.get(x, 0) >= cap for u, x, cap in zip(used, keys, (per_game, per_material, per_phase))):
            continue
        for u, x in zip(used, keys):
            u[x] = u.get(x, 0) + 1
        out.append(i)
        if len(out) == k:
            break
    return np.array(out, np.int64)


def write_btd(path, d, lab):
    d = d.copy(); ok = (lab[:, 4] == 0) & (lab[:, 5] & 4 == 0)
    d[:, 24:26] = np.clip(lab[:, 0], -2000, 2000).astype('<i2').reshape(-1, 1).view(np.uint8)
    d[ok].tofile(path)
    return int(ok.sum())


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('rows'); p.add_argument('labels'); p.add_argument('out', type=Path); p.add_argument('--nets', nargs=2, required=True); p.add_argument('--index')
    p.add_argument('--hard-frac', type=float, default=0.1, help='hard rows K as a share of the labelled pool (<= 0.15)')
    p.add_argument('--weights', type=float, nargs=3, default=(0.5, 0.3, 0.2)); p.add_argument('--tactical', action='store_true')
    p.add_argument('--per-game', type=int, default=2); p.add_argument('--material-share', type=float, default=0.01); p.add_argument('--phase-share', type=float, default=0.5)
    p.add_argument('--nodes-base', type=int, default=20000); p.add_argument('--nodes-hard', type=int, default=80000)
    p.add_argument('--screen-free', action='store_true'); p.add_argument('--seed', type=int, default=17); a = p.parse_args()
    assert 0 < a.hard_frac <= 0.15
    idx, d, lab = labelled(a.rows, a.labels, a.index)
    ok = (lab[:, 4] == 0) & (lab[:, 5] & 4 == 0); C_all = len(d); idx, d, lab = idx[ok], d[ok], lab[ok]; n = len(d)
    s_a, s_b = (static_eval(x, d) for x in a.nets)
    t = wexp(lab[:, 0]); res = d[:, 26]
    sig = [np.abs(wexp(s_a) - t), np.abs(wexp(s_a) - wexp(s_b)), np.where(res <= 2, np.abs(t - res / 2.0), 0.0)]
    score = sum(w * rank01(x) for w, x in zip(a.weights, sig))
    _, men, _, npm, mat = boards(d)
    phase = np.where(men >= 25, 0, np.where(men >= 13, 1, 2))
    game = d[:, 28:32].copy().view('<u4').reshape(-1)
    K = int(round(a.hard_frac * n)); N = 5 * K; n_rep = int(round(0.7 * N)); n_eg = N - n_rep - K
    rng = np.random.default_rng(a.seed); perm = rng.permutation(n)
    rep = np.sort(perm[:n_rep]); rest = perm[n_rep:]                          # representative first: an unbiased sample of the pool
    quiet = np.ones(n, bool) if a.tactical else (lab[:, 5] & 3 == 0)
    cand = np.zeros(n, bool); cand[rest] = True; cand &= quiet
    order = np.argsort(-score, kind='stable')
    cap = max(1, int(a.material_share * K))
    hard = greedy(order[cand[order]], K, game, mat, phase, a.per_game, cap, int(a.phase_share * K))
    cand[hard] = False; cand &= (npm <= 16) & (men >= 5)
    eg = greedy(order[cand[order]], n_eg, game, mat, phase, a.per_game, max(1, int(a.material_share * n_eg * 2)), n_eg)
    control = np.sort(np.concatenate([rep, rng.choice(rest, len(hard) + len(eg), replace=False)]))
    N = len(rep) + len(hard) + len(eg)
    screened = C_all if not a.screen_free else len(rep)
    total = screened * a.nodes_base + (len(hard) + len(eg)) * a.nodes_hard
    ctl_nodes = int(round(total / len(control)))
    a.out.mkdir(parents=True, exist_ok=True)
    sets = dict(rep=rep, hard=np.sort(hard), endgame=np.sort(eg), control=control)
    for k, v in sets.items():
        np.save(a.out / f'{k}.npy', idx[v])
    np.savez_compressed(a.out / 'signals.npz', row=idx, static_a=s_a, static_b=s_b, search=lab[:, 0], score=score)
    n_rep_ok = write_btd(a.out / 'rep.btd', d[rep], lab[rep])

    def describe(v):
        return dict(rows=len(v), men_25_32=round(float((phase[v] == 0).mean()), 3), men_13_24=round(float((phase[v] == 1).mean()), 3),
                    men_2_12=round(float((phase[v] == 2).mean()), 3), distinct_material=int(len(np.unique(mat[v]))), distinct_games=int(len(np.unique(game[v]))),
                    static_vs_search=round(float(sig[0][v].mean()), 4), static_vs_static=round(float(sig[1][v].mean()), 4),
                    search_vs_result=round(float(sig[2][v].mean()), 4), abs_search_over_500=round(float((np.abs(lab[v, 0]) > 500).mean()), 3))
    out, nets = a.out.resolve(), [str(Path(x).resolve()) for x in a.nets]
    cmds = []
    for k, nodes in (('hard', a.nodes_hard), ('endgame', a.nodes_hard), ('control', ctl_nodes)):
        parts = -(-len(sets[k]) // PART)
        cmds += [f'own_label.py $ENGINE $NET {a.rows} {out}/lab-{k} --nodes {nodes} --parts 0:{parts} --rows {out}/{k}.npy',
                 f'own_targets.py {a.rows} {out}/lab-{k} {out}/{k}.btd --index {out}/{k}.npy']
    info = dict(pool_labelled=C_all, pool_usable=n, hard_candidates=int((quiet[rest]).sum()), mixture_rows=N, control_rows=len(control),
                nodes=dict(base=a.nodes_base, hard=a.nodes_hard, control=ctl_nodes), screening_charged_rows=screened,
                teacher_nodes=dict(mixture=total, control=ctl_nodes * len(control)), nets=nets, args={k: str(v) for k, v in vars(a).items()},
                sets={k: describe(v) for k, v in sets.items()}, commands=cmds)
    (a.out / 'mixture.json').write_text(json.dumps(info, indent=1))
    recipe = json.loads((HERE / 'elite-b.json').read_text())
    use = lambda rows: int(rows * 0.98)                                      # mate scores are dropped by own_targets
    recipe['arms'] = {'control': {'sources': [[f'{out}/control.btd', use(len(control))]]},
                      'mix': {'sources': [[f'{out}/rep.btd', use(n_rep_ok)], [f'{out}/hard.btd', use(len(hard))], [f'{out}/endgame.btd', use(len(eg))]]}}
    recipe['matches'] = [['mix', 'control', {'nodes': 5000, 'pairs': 786}], ['control', 'gen13', {'nodes': 5000, 'pairs': 786}]]
    (a.out / 'recipe.json').write_text(json.dumps(recipe, indent=1))
    print(json.dumps({k: v for k, v in info.items() if k not in ('args', 'commands', 'nets')}, indent=1))


if __name__ == '__main__':
    main()
