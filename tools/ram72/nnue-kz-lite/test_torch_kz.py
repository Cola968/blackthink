"""Synthetic tiny CPU test for KZ torch features; run only in authorized test slot."""
import chess, torch
from train_kz import decode

FENS=[chess.STARTING_FEN,"k7/8/8/8/8/3p1n2/8/4K3 w - - 0 1",
      "4k3/8/3P1N2/8/8/8/8/K7 b - - 0 1",
      "7k/8/8/8/8/2n1p3/8/3K4 w - - 0 1",
      "r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1",
      "4k3/8/8/3pP3/8/8/8/4K3 w - d6 0 1",
      "4k3/P7/8/8/8/8/8/4K3 w - - 0 1"]
def pack(b):
    r=bytearray(32)
    occ=int(b.occupied)
    r[:8]=occ.to_bytes(8,'little')
    for i,sq in enumerate(chess.scan_forward(occ)):
        p=b.piece_at(sq)
        code=p.piece_type-1+(0 if p.color else 6)
        r[8+i//2] |= code << (4*(i%2))
    r[27]=0 if b.turn else 1
    return list(r)
def expected(b):
    ids=[]
    for c in (b.turn, not b.turn):
        zone=int(chess.BB_KING_ATTACKS[b.king(c)]) & ~int(b.occupied)
        for t in (chess.PAWN,chess.KNIGHT):
            a=0
            for s in b.pieces(t,not c): a |= int(b.attacks(s))
            ids.append(9*len(ids)+(a&zone).bit_count())
    return ids

boards=[chess.Board(f) for f in FENS]
for f,m in [(FENS[4],"e1g1"),(FENS[5],"e5d6"),(FENS[6],"a7a8n")]:
    p=chess.Board(f); p.push_uci(m); boards.append(p); p=p.copy(); p.pop(); boards.append(p)
boards += [b.mirror() for b in list(boards)]
for b in list(boards):
    n=b.copy(); n.push(chess.Move.null()); boards.append(n)
a=torch.tensor([pack(b) for b in boards],dtype=torch.uint8)
ids=decode(a)[-1].tolist()
assert ids == [expected(b) for b in boards]
assert ids[1]==ids[2]==ids[3]
print('torch KZ oracle parity',len(boards),'positions')
