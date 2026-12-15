#!/usr/bin/env python3
"""Select 512 new human positions (256 tactical-flagged, 256 quiet) from a PGN disjoint from all
previous suites and the human training selection. One position per game, deterministic seed."""
import sys,csv,json,random
from pathlib import Path
import chess,chess.pgn
from n6_human_pack import canonical_key,game_hash
pgn,out,seed=Path(sys.argv[1]),Path(sys.argv[2]),20261215
excl=[Path(p) for p in sys.argv[3:-1]];sel_rows=Path(sys.argv[-1])
keys=set()
for p in excl:
    for r in csv.DictReader(p.open(encoding='utf-8-sig')):keys.add(canonical_key(r['fen']))
for l in sel_rows.read_text().splitlines():keys.add(canonical_key(json.loads(l)['fen']))
VAL={chess.PAWN:1,chess.KNIGHT:3,chess.BISHOP:3,chess.ROOK:5,chess.QUEEN:9,chess.KING:100}
def tactical(b,last_cap):
    if last_cap or b.is_check():return True
    for sq,pc in b.piece_map().items():
        if pc.color!=b.turn or pc.piece_type==chess.KING:continue
        for a in b.attackers(not b.turn,sq):
            if VAL[b.piece_type_at(a)]<VAL[pc.piece_type]:return True
        if b.attackers(not b.turn,sq) and not b.attackers(b.turn,sq):return True
    return False
rnd=random.Random(seed);tac=[];qui=[];f=pgn.open(encoding='utf-8')
while True:
    g=chess.pgn.read_game(f)
    if g is None:break
    mv=list(g.mainline_moves())
    if len(mv)<40:continue
    ply=rnd.randrange(14,min(len(mv)-2,100));b=g.board();last_cap=False
    for m in mv[:ply]:
        last_cap=b.is_capture(m);b.push(m)
    if b.is_game_over() or b.legal_moves.count()<6:continue
    k=canonical_key(b.fen())
    if k in keys:continue
    keys.add(k)
    row={'fen':b.fen(),'ply':ply,'game_sha256':game_hash([m.uci() for m in mv]),'category':'tactical' if tactical(b,last_cap) else 'quiet'}
    (tac if row['category']=='tactical' else qui).append(row)
print('candidates tactical',len(tac),'quiet',len(qui))
rnd.shuffle(tac);rnd.shuffle(qui);rows=tac[:256]+qui[:256]
assert len(rows)==512
with out.open('w',newline='') as o:
    w=csv.DictWriter(o,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
