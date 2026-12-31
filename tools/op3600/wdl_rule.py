"""The one rule for the result byte (byte 26 of a row), used by every merge program and trainer. It never looks at the search score: score 0 is an ordinary label.
  0 1 2      loss, draw, win for the side to move: the game was played to an end by the rules (files older than bt_gen12: or adjudicated, not separable per row)
  16 17 18   the same, but adjudicated from our own evaluation (bt_gen12 and later)
  33         draw by threefold repetition or fifty moves: by the rules, if claimed (bt_gen13 and later; before, such draws are 1)
  255        no game result (unknown)
Rows of 'decided' files carry the sign of the score in this byte, never a result; they are recognised by the file name or by the game id 0xC......."""
import hashlib, json, re, sys
from pathlib import Path
C = Path(__file__).resolve().parent; UNKNOWN = 255; RELEASE = C / 'WDL-RELEASED.json'
GUARDED = ['wdl_rule.py', 'train_a4.py', 'train_thr.py', 'train_pk.py', 'nnue_train_masked.py', 'xl/xl.py', 'merge_g4.py', 'merge_data.py', 'test_wdl.py', 'night/bt_gen13.exe']


def known(r):
    """validity mask of the result, for numpy and torch rows; separate from the target"""
    w = r[:, 26]; return ((w <= 2) | ((w >= 16) & (w <= 18)) | (w == 33)) & ((r[:, 31] >> 4) != 12)


def points(r):
    """0, 1, 2 where known(r) is true, meaningless elsewhere"""
    return r[:, 26] & 3


def mark(d, name):
    """raw rows of file `name` -> result byte 255 where there is no result; the row and its search score stay. Returns the number of rows changed"""
    no = ~known(d)
    if re.search(r'-[wtd]-', Path(name).name): no[:] = True   # weak-class games are cut early (the few that end are a biased part), search-tree positions and decided positions were never played on
    n = int((no & (d[:, 26] != UNKNOWN)).sum()); d[no, 26] = UNKNOWN; return n


def state(): return {f: hashlib.sha256((C / f).read_bytes()).hexdigest() for f in GUARDED}


def require(lam):
    """training with game results is locked until the correction is validated; any later change of a guarded file locks it again"""
    if not lam: return
    ok = RELEASE.exists() and json.loads(RELEASE.read_text()).get('files') == state()
    if not ok: sys.exit(f'LOCKED: training with game results (share {lam}) is not released. See WDL-AUDIT.md; training from search scores (share 0) is free.')
