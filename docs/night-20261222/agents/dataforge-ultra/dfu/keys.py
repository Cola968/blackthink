"""Canonical position identity.

1. Colour symmetry (always exact): black to move -> flip ranks, swap colours, white to move. Score and WDL are stored from the
   side to move's view, so they carry over unchanged; BT features are perspective-relative, so the network input is identical.
2. File mirroring a<->h: applied only when no castling right can exist (BTDATA1 does not store rights). Identical network input
   only for king-mirrored feature sets (arch 3); for other arches it is a near-equivalent, so it can be switched off.
En passant and the 50-move clock are not stored and cannot be distinguished.
"""
import numpy as np

from . import records

_SWAP = np.array([0, 7, 8, 9, 10, 11, 12, 1, 2, 3, 4, 5, 6], dtype=np.uint8)
_VFLIP = np.arange(64) ^ 56
_HFLIP = np.arange(64) ^ 7


def castling_possible(b):
    """Home-square test on (N, 64) boards: True if some castling right COULD exist."""
    white = (b[:, 4] == 6) & ((b[:, 0] == 4) | (b[:, 7] == 4))
    black = (b[:, 60] == 12) & ((b[:, 56] == 10) | (b[:, 63] == 10))
    return white | black


def _words(b):
    packed = (b[:, 0::2] | (b[:, 1::2] << 4)).astype(np.uint8)
    return np.ascontiguousarray(packed).view('<u8').reshape(len(b), 4)


def _mix(x):
    """splitmix64 finaliser; unsigned overflow intended."""
    with np.errstate(over='ignore'):
        x = (x ^ (x >> np.uint64(30))) * np.uint64(0xbf58476d1ce4e5b9)
        x = (x ^ (x >> np.uint64(27))) * np.uint64(0x94d049bb133111eb)
        return x ^ (x >> np.uint64(31))


def canonical_words(a, mirror_files=True):
    b = records.boards(a)
    black = a[:, 27] == 1
    b[black] = _SWAP[b[black][:, _VFLIP]]
    w = _words(b)
    if mirror_files:
        mb = b[:, _HFLIP]
        m = _words(mb)
        less = np.zeros(len(a), dtype=bool)
        equal = np.ones(len(a), dtype=bool)
        for i in range(4):
            less |= equal & (m[:, i] < w[:, i])
            equal &= m[:, i] == w[:, i]
        # Neither orientation may allow castling, else a rights-free row would merge with one that may have rights.
        use = less & ~(castling_possible(b) | castling_possible(mb))
        w = np.where(use[:, None], m, w)
    return w


def canonical_keys(a, mirror_files=True, chunk=1_000_000):
    """uint64 key per row. Chance of any collision among n keys is about n^2 / 2^65 (~3e-4 at n = 1e8)."""
    out = np.empty(len(a), dtype=np.uint64)
    for s in range(0, len(a), chunk):
        w = canonical_words(np.asarray(a[s:s + chunk]), mirror_files)
        h = np.full(len(w), 0x9e3779b97f4a7c15, dtype=np.uint64)
        for i in range(4):
            h = _mix(h ^ w[:, i])
        out[s:s + chunk] = h
    return out


def records_from_hex_keys(path):
    """Exclusion files of n6_native_qc: one 25-byte network key (bytes 0..23 + stm) as hex per line -> pseudo records."""
    rows = []
    with open(path, encoding='ascii') as f:
        for line in f:
            if not line.strip():
                continue
            k = bytes.fromhex(line.strip())
            if len(k) != 25:
                raise ValueError('bad exclusion key')
            rows.append(k[:24] + b'\0\0\xff' + k[24:] + b'\0\0\0\0')
    return np.frombuffer(b''.join(rows), dtype=np.uint8).reshape(-1, 32)
