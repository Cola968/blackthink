#!/usr/bin/env python3
"""Pattern analysis of confirmed critical Blackthink moves (s300 audit) against the base rate of all comparable Blackthink moves.
Features from FEN (python-chess): phase/material/king-zone pressure/passed pawns/quiet vs capture/check/sac/ply bucket. Output: markdown with odds ratios + Wilson CI. Diagnostic only."""
import json, re, sys, math, collections
from pathlib import Path
import chess
A = Path(sys.argv[1]); OUT = Path(sys.argv[2])
VAL = {1: 1, 2: 3, 3: 3, 4: 5, 5: 9}
def feats(fen, uci):
    b = chess.Board(fen); us = b.turn; mv = chess.Move.from_uci(uci); f = {}
    ksq = b.king(us); osq = b.king(not us)
    zone = chess.SquareSet(chess.BB_KING_ATTACKS[ksq]) | chess.SquareSet.from_square(ksq)
    att = sum(1 for s in zone if b.is_attacked_by(not us, s)); f['own_king_zone_attacked'] = att >= 3
    ozone = chess.SquareSet(chess.BB_KING_ATTACKS[osq]) | chess.SquareSet.from_square(osq)
    f['we_attack_enemy_king_zone'] = sum(1 for s in ozone if b.is_attacked_by(us, s)) >= 3
    f['own_king_in_check'] = b.is_check()
    def passed(color):
        n = 0
        for s in b.pieces(chess.PAWN, color):
            fl = chess.square_file(s); r = chess.square_rank(s); blocked = False
            for t in b.pieces(chess.PAWN, not color):
                if abs(chess.square_file(t) - fl) <= 1 and ((chess.square_rank(t) > r) if color else (chess.square_rank(t) < r)): blocked = True; break
            if not blocked: n += 1
        return n
    f['enemy_passed_pawn'] = passed(not us) > 0; f['own_passed_pawn'] = passed(us) > 0
    cap = b.is_capture(mv); f['capture'] = cap; f['check_given'] = b.gives_check(mv); f['quiet'] = not cap and not f['check_given'] and mv.promotion is None
    mat = lambda c: sum(VAL.get(p.piece_type, 0) for p in b.piece_map().values() if p.color == c)
    f['material_down'] = mat(us) < mat(not us) - 0; f['material_up'] = mat(us) > mat(not us)
    f['queens_on'] = len(b.pieces(chess.QUEEN, chess.WHITE)) + len(b.pieces(chess.QUEEN, chess.BLACK)) > 0
    f['pawn_count_le6'] = len(b.pieces(chess.PAWN, chess.WHITE)) + len(b.pieces(chess.PAWN, chess.BLACK)) <= 6
    f['king_moved_or_castle'] = b.piece_type_at(mv.from_square) == chess.KING
    f['pawn_move'] = b.piece_type_at(mv.from_square) == chess.PAWN
    f['piece_hung_after'] = False
    b.push(mv)
    f['piece_hung_after'] = any(b.piece_at(s) and b.piece_at(s).color == us and b.piece_type_at(s) != chess.PAWN and b.is_attacked_by(not us, s) and not b.is_attacked_by(us, s) for s in chess.SQUARES)
    return f
crit = []
for line in (A / 'analysis.md').read_text(encoding='utf-8').splitlines():
    if line.startswith('| ') and '`' in line and ' R' in line.split('|')[1]:
        c = [x.strip() for x in line.strip().strip('|').split('|')]
        try:
            rl = int(c[6]); fen = c[-1].strip('`')
        except Exception: continue
        if rl >= 100: crit.append({'game': c[0], 'move': int(c[1]), 'played': re.search(r'\((\w+)\)', c[3]).group(1), 'fen': fen, 'loss': rl})
print('critical parsed', len(crit))
allm = []
for line in open(A / 'moves.jsonl', encoding='utf-8'):
    m = json.loads(line)
    if m.get('bt') and not m.get('already_lost') and not m.get('already_won'): allm.append(m)
import random; random.seed(1); base = random.sample(allm, min(6000, len(allm)))
def agg(rows):
    c = collections.Counter(); 
    for r in rows:
        for k, v in feats(r['fen'], r['played']).items(): c[k] += bool(v)
    return c
cc = agg(crit); cb = agg([{'fen': m['fen'], 'played': m['played']} for m in base]); nc, nb = len(crit), len(base)
def wil(k, n):
    p = k / n; z = 1.96; d = 1 + z * z / n; ce = (p + z * z / (2 * n)) / d; h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d; return ce - h, ce + h
out = ['# Critical-move pattern analysis (n_crit=%d, base sample=%d BT moves not decided)\n' % (nc, nb), '| feature | critical % [95 % CI] | base % | odds ratio | note |', '|---|---|---|---|---|']
for k in sorted(cc, key=lambda k: -abs(math.log(((cc[k] + .5) / (nc + 1)) / ((cb[k] + .5) / (nb + 1))))):
    pc, pb = cc[k] / nc, cb[k] / nb; lo, hi = wil(cc[k], nc)
    orr = ((cc[k] + .5) / (nc - cc[k] + .5)) / ((cb[k] + .5) / (nb - cb[k] + .5)); sig = 'CI excludes base' if (pb < lo or pb > hi) else ''
    out.append(f'| {k} | {100*pc:.1f} [{100*lo:.1f},{100*hi:.1f}] | {100*pb:.1f} | {orr:.2f} | {sig} |')
# by game group
grp = collections.Counter(c['game'].split(' R')[0] for c in crit); gb = collections.Counter(m['engine'] for m in allm)
out += ['', '## Critical per 1000 comparable BT moves by game group', '| group | critical | BT moves | per 1000 |', '|---|---|---|---|']
for g in sorted(gb): out.append(f'| {g} | {grp.get(g,0)} | {gb[g]} | {1000*grp.get(g,0)/gb[g]:.1f} |')
colour = collections.Counter(); 
for c in crit:
    colour['w' if ' w' in c['game'] else 'x'] += 0
OUT.write_text('\n'.join(out), encoding='utf-8'); print('\n'.join(out[:25]))
