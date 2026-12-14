#!/usr/bin/env python3
"""Build INDEPENDENT quality-assurance suites (development + frozen confirmation) for N6 - middlegame, quiet defence, conversion,
endgame, drawn-endgame defence. Positions come from raw campaign chunks that are NOT in the 25M pack, are filtered against all pack
train/validation keys, the holdout exclusion keys and (by board+side) the frozen dev suite 504 and holdout 515, and are classified by
MECHANICAL rules from the stored teacher label and the board only (never by engine mistakes). The dev set may be used for development;
the confirmation set is written once, hashed, and must be opened exactly once. Read-only on all inputs; writes only into --out.
Castling/ep are not stored in BTDATA1 and are set to '-'. No engine is run here (judging is done by n6_indep_score.py)."""
import argparse, csv, hashlib, json, re, sys
from pathlib import Path
import numpy as np
import chess

SYM = 'PNBRQKpnbrqk'
M = np.uint64
VAL = {chess.KNIGHT: 3, chess.BISHOP: 3, chess.ROOK: 5, chess.QUEEN: 9}


def h64(a):
    a = np.ascontiguousarray(a); w = a[:, :24].copy().view('<u8').reshape(-1, 3)
    with np.errstate(over='ignore'):
        x = w[:, 0] * M(0x9E3779B97F4A7C15) ^ (w[:, 1] * M(0xC2B2AE3D27D4EB4F)) ^ (w[:, 2] * M(0x165667B19E3779F9)) ^ (a[:, 27].astype(np.uint64) * M(0xFF51AFD7ED558CCD))
        x ^= x >> M(29); x *= M(0xBF58476D1CE4E5B9); x ^= x >> M(32)
    return x


def fen(r):
    occ = int.from_bytes(bytes(r[:8]), 'little'); nib = bytes(r[8:24]); sq = [i for i in range(64) if occ >> i & 1]; board = {}
    for q, s in enumerate(sq):
        code = (nib[q // 2] >> (4 * (q % 2))) & 15; board[s] = SYM[code % 6 + (6 if code >= 6 else 0)]
    rows = []
    for rk in range(7, -1, -1):
        e = 0; s = ''
        for f in range(8):
            p = board.get(rk * 8 + f)
            if p is None: e += 1
            else: s += (str(e) if e else '') + p; e = 0
        rows.append(s + (str(e) if e else ''))
    return '/'.join(rows) + (' w' if r[27] == 0 else ' b') + ' - - 0 1'


def norm(f): return ' '.join(f.split()[:2])


def classify(b, label):
    npm = sum(VAL[p.piece_type] for p in b.piece_map().values() if p.piece_type in VAL)
    if b.is_check() or b.is_game_over() or not b.is_valid(): return None, npm
    ncap = sum(1 for m in b.legal_moves if b.is_capture(m))
    if npm <= 14:
        return ('endgame_draw' if abs(label) <= 80 else 'endgame'), npm
    if label >= 250: return 'convert', npm
    if -450 <= label <= -120 and ncap <= 2: return 'quiet_defence', npm
    if npm >= 20 and abs(label) <= 250: return 'middlegame', npm
    return None, npm


def main():
    ap = argparse.ArgumentParser()
    for k in ('root', 'pack', 'excl', 'out'): ap.add_argument('--' + k, type=Path, required=True)
    ap.add_argument('--suite504', type=Path, required=True); ap.add_argument('--holdout515', type=Path, required=True)
    ap.add_argument('--per-category', type=int, default=300); ap.add_argument('--seed', type=int, default=20261215)
    ap.add_argument('--pool-rows', type=int, default=600000)
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=False)
    man = json.loads((a.pack / 'manifest.json').read_text()); used = {s['index'] for s in man['sources']}
    pk = np.concatenate([h64(np.fromfile(f, dtype='u1').reshape(-1, 32)) for f in sorted(a.pack.glob('*.btd'))]); pk.sort()
    ex = np.frombuffer(bytes.fromhex(re.sub(r'\s+', '', a.excl.read_text())), dtype='u1').reshape(-1, 25)
    exr = np.zeros((len(ex), 32), 'u1'); exr[:, :24] = ex[:, :24]; exr[:, 27] = ex[:, 24]; exk = np.sort(h64(exr))
    free = [d for d in sorted(a.root.glob('chunk-*')) if int(d.name.split('-')[1]) not in used and (d / 'block-0' / 'train.btd').is_file()]
    rng = np.random.default_rng(a.seed)
    order = rng.permutation(len(free)); rows = []; n = 0
    for i in order:
        r = np.fromfile(free[i] / 'block-0' / 'train.btd', dtype='u1').reshape(-1, 32); rows.append(r); n += len(r)
        if n >= a.pool_rows: break
    R = np.concatenate(rows); k = h64(R)
    has = lambda s, x: (lambda j: (j < len(s)) & (s[np.minimum(j, len(s) - 1)] == x))(np.searchsorted(s, x))
    keep = ~has(pk, k) & ~has(exk, k); R = R[keep]; k = k[keep]
    _, first = np.unique(k, return_index=True); R = R[np.sort(first)]; R = R[rng.permutation(len(R))]
    banned = set()
    for p in (a.suite504, a.holdout515):
        for row in csv.DictReader(open(p, encoding='utf-8')): banned.add(norm(row['fen']))
    cats = {}; seen = set(); stats = {'pool': int(n), 'after_key_filter': int(len(R)), 'dropped_suite_overlap': 0}
    need = 2 * a.per_category  # dev + confirmation
    for r in R:
        f = fen(r)
        nf = norm(f)
        if nf in banned: stats['dropped_suite_overlap'] += 1; continue
        if nf in seen: continue
        score = int(np.frombuffer(bytes(r[24:26]), '<i2')[0]); wdl = int(r[26]) / 2
        try: b = chess.Board(f)
        except ValueError: continue
        c, npm = classify(b, score)
        if c is None: continue
        lst = cats.setdefault(c, [])
        if len(lst) < need:
            lst.append({'fen': f, 'category': c, 'label_cp': score, 'result_stm': wdl, 'npm': npm}); seen.add(nf)
        if all(len(cats.get(x, [])) >= need for x in ('middlegame', 'quiet_defence', 'convert', 'endgame', 'endgame_draw')): break
    out = {}
    for tag, sl in (('dev', slice(0, a.per_category)), ('confirm', slice(a.per_category, need))):
        rowsx = [x for c in sorted(cats) for x in cats[c][sl]]
        p = a.out / f'indep-{tag}.csv'
        with open(p, 'w', newline='', encoding='utf-8') as f:
            w = csv.DictWriter(f, fieldnames=['fen', 'category', 'label_cp', 'result_stm', 'npm'], lineterminator='\n'); w.writeheader(); w.writerows(rowsx)
        out[tag] = {'file': p.name, 'rows': len(rowsx), 'sha256': hashlib.sha256(p.read_bytes()).hexdigest(),
                    'per_category': {c: len(cats[c][sl]) for c in sorted(cats)}}
    (a.out / 'manifest.json').write_text(json.dumps({'seed': a.seed, 'stats': stats, 'pack_manifest_sha256': hashlib.sha256((a.pack / 'manifest.json').read_bytes()).hexdigest(),
        'suite504_sha256': hashlib.sha256(a.suite504.read_bytes()).hexdigest(), 'holdout515_sha256': hashlib.sha256(a.holdout515.read_bytes()).hexdigest(),
        'rules': 'npm<=14: endgame (|label|<=80: endgame_draw); label>=250: convert; -450..-120 & <=2 captures: quiet_defence; npm>=20 & |label|<=250: middlegame; not in check',
        'sets': out, 'rule': 'dev = development use allowed; confirm = open once after candidate selection'}, indent=1))
    print(json.dumps(out, indent=1))


if __name__ == '__main__':
    main()
