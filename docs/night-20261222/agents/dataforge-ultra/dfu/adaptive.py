"""Adaptive teacher search: which rows get more nodes. Pure planning; no engine is started here.

Offline relabelling from BTDATA1 cannot restore castling rights, en passant or the clock. Rows where castling could exist are
therefore not eligible (they keep their original label and are NOT removed)."""
import numpy as np

from . import keys, records
from .scores import win_prob

TIERS = (10_000, 40_000)      # nodes; base label is 2,500; 200,000 is reserved for calibration/holdout references


def eligible(a):
    return ~keys.castling_possible(records.boards(a))


def plan(a, uncertainty, value, pos_keys, node_budget, seed, control_share=0.1, nodes=TIERS[0]):
    """Returns (priority_rows, control_rows). Priority = uncertainty * (0.25 + value). `control_share` of the budget goes to a
    uniform random sample: it is the unbiased estimate of label error and the comparison arm for the priority rule."""
    ok = np.flatnonzero(eligible(a))
    total = min(int(node_budget // nodes), len(ok))
    nc = int(round(total * control_share))
    from .scores import sample_priority
    control = ok[np.argsort(sample_priority(pos_keys[ok], np.ones(len(ok)), seed), kind='stable')[:nc]]
    rest = ok[~np.isin(ok, control)]
    prio = np.asarray(uncertainty)[rest] * (0.25 + np.asarray(value)[rest])
    order = np.lexsort((pos_keys[rest], -prio))
    return np.sort(rest[order[:total - nc]]), np.sort(control)


def escalate(base_cp, tier1_cp, threshold=0.08):
    """Rows whose label moved by more than `threshold` in win probability between tiers get the next tier."""
    return np.abs(win_prob(base_cp) - win_prob(tier1_cp)) > threshold


def apply_labels(a, rows, cp, max_abs_score=1000):
    """Copy of `a` with new scores at `rows`, plus a keep mask. A deeper score outside the generator's range (including mate
    encodings) drops the row, mirroring the generator's own filter. Original labels stay in the untouched source file."""
    out = np.array(a)
    keep = np.ones(len(a), dtype=bool)
    rows = np.asarray(rows, dtype=np.intp)
    cp = np.asarray(cp, dtype=np.int64)
    bad = np.abs(cp) > max_abs_score
    keep[rows[bad]] = False
    u = (cp[~bad] & 0xFFFF).astype(np.uint16)
    out[rows[~bad], 24] = (u & 0xFF).astype(np.uint8)
    out[rows[~bad], 25] = (u >> 8).astype(np.uint8)
    return out, keep
