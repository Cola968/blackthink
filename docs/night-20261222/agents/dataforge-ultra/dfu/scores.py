"""Hard-example signals, Reliability Score R, Learning Value LV, reproducible weighted sampling.

All differences are in win-probability space p = sigmoid(cp / 400) (the trainer's scale). The default weights are UNCALIBRATED
HYPOTHESES; fit_uncertainty() replaces them using a deep-reference calibration set that is separate from every holdout."""
import numpy as np

from . import records

FEATURES = ('search', 'static', 'temporal', 'outcome')
DEFAULT_WEIGHTS = {'search': 6.0, 'static': 2.0, 'temporal': 2.0, 'outcome': 0.5}


def win_prob(cp):
    return 1.0 / (1.0 + np.exp(-np.clip(np.asarray(cp, dtype=np.float64), -32000, 32000) / 400.0))


def signals(a, run_id, static_cp=None, deep_cp=None):
    """dict name -> float array, NaN where the signal is not available.
    temporal: disagreement with the neighbouring stored row of the same game (the ply distance is unknown because filtered
    positions are not stored, so it is a noisy proxy). outcome: distance to the game result (single game, very noisy)."""
    p = win_prob(records.scores(a))
    n = len(a)
    nan = np.full(n, np.nan)
    stm = a[:, 27]
    temporal = nan.copy()
    if n > 1:
        same_game = run_id[1:] == run_id[:-1]
        nxt = np.where(stm[1:] == stm[:-1], p[1:], 1.0 - p[1:])
        d = np.where(same_game, np.abs(p[:-1] - nxt), np.nan)
        temporal[:-1] = d
        temporal[1:] = np.fmax(temporal[1:], d)
    wdl = a[:, 26].astype(np.float64)
    return {
        'search': nan if deep_cp is None else np.abs(p - win_prob(deep_cp)),  # NaN deep_cp stays NaN
        'static': nan if static_cp is None else np.abs(p - win_prob(static_cp)),
        'temporal': temporal,
        'outcome': np.where(wdl == records.WDL_UNKNOWN, np.nan, np.abs(p - wdl / 2.0)),
    }


def _matrix(sig, fill):
    return np.stack([np.where(np.isnan(sig[k]), fill[k], sig[k]) for k in FEATURES], axis=1)


def _medians(sig):
    return {k: float(np.median(sig[k][~np.isnan(sig[k])])) if (~np.isnan(sig[k])).any() else 0.0 for k in FEATURES}


def reliability(sig, weights=None):
    """R in (0, 1]: exp(-sum w_i u_i) over the available signals, renormalised for missing ones so that a row without a
    signal is not rewarded for lacking it."""
    w = weights or DEFAULT_WEIGHTS
    u = np.stack([sig[k] for k in FEATURES], axis=1)
    ww = np.array([w[k] for k in FEATURES])
    have = ~np.isnan(u)
    total = (have * ww).sum(1)
    mean = np.where(total > 0, (np.where(have, u, 0.0) * ww).sum(1) / np.maximum(total, 1e-12), np.nan)
    return np.where(np.isnan(mean), 0.5, np.exp(-mean * ww.sum()))


def fit_uncertainty(sig, ref_cp, label_cp, ridge=1e-3):
    """Ridge least squares: |p(label) - p(reference)| ~ b0 + sum b_i u_i. Missing values are filled with the fit medians."""
    fill = _medians(sig)
    x = np.column_stack([np.ones(len(label_cp)), _matrix(sig, fill)])
    y = np.abs(win_prob(label_cp) - win_prob(ref_cp))
    reg = ridge * np.eye(x.shape[1])
    reg[0, 0] = 0.0
    beta = np.linalg.solve(x.T @ x + reg, x.T @ y)
    return {'beta': beta.tolist(), 'fill': fill}


def predict_uncertainty(sig, model):
    x = np.column_stack([np.ones(len(sig['outcome'])), _matrix(sig, model['fill'])])
    return np.clip(x @ np.array(model['beta']), 0.0, 1.0)


def material_signature(a, chunk=1_000_000):
    """uint64: 4 bits per piece code (count capped at 15)."""
    sig = np.zeros(len(a), dtype=np.uint64)
    for s in range(0, len(a), chunk):
        b = records.boards(np.asarray(a[s:s + chunk]))
        for c in range(1, 13):
            sig[s:s + chunk] |= np.minimum((b == c).sum(1), 15).astype(np.uint64) << np.uint64(4 * (c - 1))
    return sig


def rarity(groups, cap=4.0):
    """(median group size / own group size) ** 0.5, clipped to [1/cap, cap]. Computed over the set passed in."""
    _, inv, cnt = np.unique(groups, return_inverse=True, return_counts=True)
    own = cnt[inv].astype(np.float64)
    return np.clip(np.sqrt(np.median(own) / own), 1.0 / cap, cap)


def learning_value(rel, surprise, rare, floor=0.25, saturate=0.25):
    """LV = R * (floor + min(surprise / saturate, 1)) * rarity.
    surprise = |p(best label) - p(static net)|; NaN counts as 0. Unreliable rows get low LV (they are relabel candidates,
    not training favourites)."""
    s = np.minimum(np.nan_to_num(surprise) / saturate, 1.0)
    return rel * (floor + s) * rare


def sample_priority(keys, weights, seed):
    """Efraimidis-Spirakis keys, derived from (seed, position key): smallest values are selected. Independent of chunking and
    file order, so the same position always draws the same random number."""
    from .keys import _mix
    x = _mix(np.asarray(keys, dtype=np.uint64) ^ _mix(np.array([seed], dtype=np.uint64))[0])
    u = ((x >> np.uint64(11)).astype(np.float64) + 0.5) / float(1 << 53)
    return -np.log(u) / np.maximum(np.asarray(weights, dtype=np.float64), 1e-12)


def mixed_sample(keys, lv, n, seed, value_share=0.3):
    """Indices of n rows: (1 - value_share) uniform, value_share weighted by LV. The uniform part keeps the natural
    distribution represented. Keys must be unique (run after dedup)."""
    total = len(keys)
    n = min(n, total)
    nv = int(round(n * value_share))
    nu = n - nv
    chosen = np.zeros(total, dtype=bool)
    if nu:
        r = sample_priority(keys, np.ones(total), seed)
        chosen[np.argpartition(r, nu - 1)[:nu]] = True
    if nv:
        r = sample_priority(keys, lv, seed + 1)
        r[chosen] = np.inf
        chosen[np.argpartition(r, nv - 1)[:nv]] = True
    return np.flatnonzero(chosen)
