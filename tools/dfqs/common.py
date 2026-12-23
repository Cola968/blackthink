"""DataForge Ultra - Quality Scaling: BTDATA1 records, position classes, keys. Read-only on all packs.
Record (32 bytes): u64 occupancy | 16 B piece nibbles (ascending squares, low first; piece = colour*6+type) | i16 score (side to move)
| u8 result for side to move (0/1/2, 255 unknown) | u8 side to move | u32 game_index."""
import numpy as np

W_DIR = r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work'
EMPTY = 12
PHASE_NAMES = ('opening >=26', 'middlegame 14-25', 'endgame <=13')


def occupancy(a):
    return a[:, :8].copy().view(np.uint64).reshape(-1)


def boards(a):
    """(n, 64) piece codes 0..11 (white P..K = 0..5, black 6..11), 12 = empty; a1 = 0"""
    bits = np.unpackbits(a[:, :8], axis=1, bitorder='little').astype(bool)
    nib = np.empty((len(a), 32), np.uint8)
    nib[:, 0::2] = a[:, 8:24] & 15
    nib[:, 1::2] = a[:, 8:24] >> 4
    idx = np.clip(np.cumsum(bits, axis=1) - 1, 0, 31)
    return np.where(bits, np.take_along_axis(nib, idx, axis=1), EMPTY).astype(np.uint8)


def scores(a):
    return a[:, 24:26].copy().view(np.int16).reshape(-1)


def counts(b):
    """(n, 12) number of each piece"""
    return np.stack([(b == p).sum(1) for p in range(12)], axis=1).astype(np.int8)


def material(c):
    """non-pawn material of both sides (N=B=3, R=5, Q=9)"""
    v = np.array([0, 3, 3, 5, 9, 0, 0, 3, 3, 5, 9, 0])
    return (c * v).sum(1)


def signature(c):
    """material signature without kings as one integer (order: white PNBRQ, black PNBRQ; base 11)"""
    out = np.zeros(len(c), np.int64)
    for p in (0, 1, 2, 3, 4, 6, 7, 8, 9, 10):
        out = out * 11 + np.minimum(c[:, p], 10)
    return out


_M1, _M2 = np.uint64(0x9E3779B97F4A7C15), np.uint64(0xBF58476D1CE4E5B9)


def hash_boards(b, stm):
    """64-bit hash of placement + side to move"""
    words = b.reshape(len(b), 8, 8).copy().view(np.uint64).reshape(len(b), 8)
    h = stm.astype(np.uint64) + _M1
    with np.errstate(over='ignore'):
        for i in range(8):
            h = (h ^ words[:, i]) * _M2
            h ^= h >> np.uint64(31)
    return h


def colour_mirror(b, stm):
    """the same position with colours swapped (ranks flipped): equal value for the side to move"""
    m = b.reshape(-1, 8, 8)[:, ::-1, :].reshape(-1, 64)
    lut = np.array([6, 7, 8, 9, 10, 11, 0, 1, 2, 3, 4, 5, 12], np.uint8)
    return lut[m], 1 - stm


def pawn_key(b):
    weights = (np.uint64(1) << np.arange(64, dtype=np.uint64))
    wp = ((b == 0) * weights).sum(1, dtype=np.uint64)
    bp = ((b == 6) * weights).sum(1, dtype=np.uint64)
    with np.errstate(over='ignore'):
        h = (wp * _M1) ^ (bp * _M2)
    return h


def castling_ambiguous(b):
    """True if a castling right could exist (king on its home square and a rook on a home corner): BTDATA1 does not store rights"""
    white = (b[:, 4] == 5) & ((b[:, 0] == 3) | (b[:, 7] == 3))
    black = (b[:, 60] == 11) & ((b[:, 56] == 9) | (b[:, 63] == 9))
    return white | black


def fen(row_board, stm):
    sym = 'PNBRQKpnbrqk'
    ranks = []
    for r in range(7, -1, -1):
        s, n = '', 0
        for f in range(8):
            p = int(row_board[r * 8 + f])
            if p == EMPTY:
                n += 1
                continue
            s += (str(n) if n else '') + sym[p]
            n = 0
        ranks.append(s + (str(n) if n else ''))
    return '/'.join(ranks) + (' w' if stm == 0 else ' b') + ' - - 0 1'


def winprob(cp):
    return 1.0 / (1.0 + np.exp(-np.clip(np.asarray(cp, float), -4000, 4000) / 400.0))
