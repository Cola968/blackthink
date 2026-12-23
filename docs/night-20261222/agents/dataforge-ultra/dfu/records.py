"""BTDATA1 record access, quality control and game segmentation.

Layout (gen2-native/src/btdata_native.hpp, bt-nr/tools/nnue_pack.py), 32 bytes little endian:
  0..7 occupancy | 8..23 piece nibbles (colour*6 + type) | 24..25 i16 score (side to move) | 26 wdl (0/1/2 stm view, 255)
  | 27 stm | 28..31 u32 game_index
game_index is unique only inside ONE generation campaign (seed). The global game identity is (campaign, game_index).
"""
import hashlib
import os

import numpy as np

SIZE = 32
WDL_UNKNOWN = 255
# QC flag bits
BAD_PIECES, BAD_KINGS, BAD_CODE, BAD_PAWN, BAD_SCORE, BAD_WDL, BAD_STM, BAD_GAME_RESULT = (1 << i for i in range(8))


def load(path):
    if os.path.getsize(path) == 0:
        return np.zeros((0, SIZE), dtype=np.uint8)
    a = np.memmap(path, dtype=np.uint8, mode='r')
    if a.size % SIZE:
        raise ValueError(f'truncated record file: {path}')
    return a.reshape(-1, SIZE)


def scores(a):
    return (a[:, 24].astype(np.uint16) | (a[:, 25].astype(np.uint16) << 8)).astype(np.int16).astype(np.int32)


def game_index(a):
    return np.ascontiguousarray(a[:, 28:32]).view('<u4').reshape(-1)


def nibbles(a):
    n = np.stack([a[:, 8:24] & 15, a[:, 8:24] >> 4], axis=-1)
    return n.reshape(len(a), 32)


def occupancy_bits(a):
    return np.unpackbits(np.ascontiguousarray(a[:, :8]), axis=1, bitorder='little')


def boards(a):
    """(N, 64) uint8, a1 = 0: 0 empty, 1..6 white P..K, 7..12 black P..K."""
    bits = occupancy_bits(a)
    idx = np.clip(np.cumsum(bits, axis=1, dtype=np.int16) - 1, 0, 31)
    codes = np.take_along_axis(nibbles(a), idx.astype(np.intp), axis=1)
    return np.where(bits == 1, codes + 1, 0).astype(np.uint8)


def qc_flags(a, max_abs_score=1000):
    """Per-row bit mask of structural/label defects (0 = clean). max_abs_score matches data::pack's range."""
    bits = occupancy_bits(a)
    n = bits.sum(axis=1)
    nib = nibbles(a)
    used = np.arange(32) < n[:, None]
    b = boards(a)
    f = np.zeros(len(a), dtype=np.uint16)
    f[(n < 2) | (n > 32)] |= BAD_PIECES
    f[((b == 6).sum(1) != 1) | ((b == 12).sum(1) != 1)] |= BAD_KINGS
    f[((nib > 11) & used).any(1) | ((nib != 0) & ~used).any(1)] |= BAD_CODE
    edge = np.concatenate([b[:, :8], b[:, 56:]], axis=1)
    f[((edge == 1) | (edge == 7)).any(1)] |= BAD_PAWN
    f[np.abs(scores(a)) > max_abs_score] |= BAD_SCORE
    f[~np.isin(a[:, 26], (0, 1, 2, WDL_UNKNOWN))] |= BAD_WDL
    f[a[:, 27] > 1] |= BAD_STM
    return f


def _run_starts(values):
    s = np.ones(len(values), dtype=bool)
    if len(values) > 1:
        s[1:] = values[1:] != values[:-1]
    return s


def segment_games(a, max_jump=6, max_rows_per_game=600):
    """Returns (run_id per row, method). A game is a contiguous run of equal game_index (the generator writes a game's rows
    together). If the field looks unusable (constant, mostly singletons, implausibly long runs) fall back to the board-change
    heuristic of n7_dataforge.games; the method string must be recorded in the manifest."""
    if len(a) == 0:
        return np.zeros(0, dtype=np.int64), 'empty'
    start = _run_starts(game_index(a))
    lengths = np.diff(np.append(np.flatnonzero(start), len(a)))
    usable = len(a) < 10 or (np.median(lengths) > 1 and lengths.max() <= max_rows_per_game)
    if usable:
        return np.cumsum(start) - 1, 'game_index'
    occ = occupancy_bits(a).astype(np.int8)
    start = np.ones(len(a), dtype=bool)
    start[1:] = (occ[1:] != occ[:-1]).sum(axis=1) > max_jump
    return np.cumsum(start) - 1, 'heuristic'


def flag_inconsistent_results(a, run_id):
    """One game has one result. Converts wdl to White's view and flags every row of games that disagree with themselves."""
    wdl = a[:, 26].astype(np.int16)
    white = np.where(a[:, 27] == 0, wdl, 2 - wdl)
    known = wdl != WDL_UNKNOWN
    n = int(run_id.max()) + 1 if len(run_id) else 0
    lo = np.full(n, 3, dtype=np.int16)
    hi = np.full(n, -1, dtype=np.int16)
    np.minimum.at(lo, run_id[known], white[known])
    np.maximum.at(hi, run_id[known], white[known])
    out = np.zeros(len(a), dtype=np.uint16)
    out[(hi > lo)[run_id]] = BAD_GAME_RESULT
    return out


def is_validation(seed, game, percent):
    """Identical to tools/n6_native_qc.expected_split and bt::data::validation."""
    return int.from_bytes(hashlib.sha256(f'{seed}:split:{int(game)}'.encode()).digest()[:8], 'big') % 100 < percent


def split_violations(a, seed, percent, split):
    """Game indices present in a file of `split` that the generator's split function assigns to the other side."""
    want = split == 'validation'
    return [int(g) for g in np.unique(game_index(a)) if is_validation(seed, g, percent) != want]
