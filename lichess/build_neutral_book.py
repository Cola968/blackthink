"""Generate a small original, equal-weight Polyglot book for the Lichess bot only."""
import argparse
import pathlib
import struct
import chess
import chess.polyglot

# Six full moves, selected manually; no ratings, engine labels or benchmark input.
LINES = (
 "e4 e5 Nf3 Nc6 Bb5 a6 Ba4 Nf6 O-O Be7 Re1 b5",
 "e4 e5 Nf3 Nc6 Bc4 Bc5 c3 Nf6 d3 d6 O-O O-O",
 "e4 c5 Nf3 d6 d4 cxd4 Nxd4 Nf6 Nc3 a6 Be3 e6",
 "e4 c5 Nf3 Nc6 d4 cxd4 Nxd4 g6 Nc3 Bg7 Be3 Nf6",
 "e4 e6 d4 d5 Nc3 Nf6 e5 Nfd7 f4 c5 Nf3 Nc6",
 "e4 c6 d4 d5 Nc3 dxe4 Nxe4 Bf5 Ng3 Bg6 h4 h6",
 "d4 d5 c4 e6 Nc3 Nf6 Bg5 Be7 e3 O-O Nf3 Nbd7",
 "d4 d5 c4 c6 Nf3 Nf6 Nc3 dxc4 a4 Bf5 e3 e6",
 "d4 Nf6 c4 g6 Nc3 Bg7 e4 d6 Nf3 O-O Be2 e5",
 "d4 Nf6 c4 e6 Nc3 Bb4 e3 O-O Bd3 d5 Nf3 c5",
 "c4 e5 Nc3 Nf6 g3 d5 cxd5 Nxd5 Bg2 Nb6 Nf3 Nc6",
 "Nf3 d5 g3 Nf6 Bg2 g6 O-O Bg7 d3 O-O Nbd2 c5",
)

def entries():
    pairs=set()
    for line in LINES:
        b=chess.Board()
        for san in line.split():
            m=b.parse_san(san)
            assert not b.is_castling(m) or m.from_square in (chess.E1,chess.E8)
            to=m.to_square
            if b.is_kingside_castling(m): to=chess.H1 if b.turn else chess.H8
            if b.is_queenside_castling(m): to=chess.A1 if b.turn else chess.A8
            raw=(m.from_square<<6)|to|(((m.promotion-1) if m.promotion else 0)<<12)
            pairs.add((chess.polyglot.zobrist_hash(b),raw))
            b.push(m)
        assert b.ply()==12
    return sorted(pairs)

def build(out):
    data=b"".join(struct.pack(">QHHI", key, move, 1, 0) for key,move in entries())
    out=pathlib.Path(out)
    out.parent.mkdir(parents=True,exist_ok=True)
    with out.open("xb") as f: f.write(data)
    return len(data)//16

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out",required=True)
    a=p.parse_args()
    print(f"{build(a.out)} unique entries")
