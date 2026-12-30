"""Synthetic PIN Torch parity and zero-init gradient gate, no optimizer or real training."""
import chess, torch, importlib.util, sys
from pathlib import Path
from train_pin import decode, Net, loss_of
FENS=[chess.STARTING_FEN,"k7/8/8/8/8/2b5/3P4/4K3 w - - 0 1",
      "k3r3/8/8/8/8/8/4N3/4K3 w - - 0 1",
      "k3r3/8/8/8/8/4P3/4N3/4K3 w - - 0 1",
      "k3r3/8/8/8/8/8/4R3/4K3 w - - 0 1",
      "4k3/3p4/2B5/8/8/8/8/K7 b - - 0 1",
      "r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1",
      "4k3/8/8/3pP3/8/8/8/4K3 w - d6 0 1",
      "4k3/P7/8/8/8/8/8/4K3 w - - 0 1"]
def pack(b):
    r=bytearray(32);occ=int(b.occupied);r[:8]=occ.to_bytes(8,'little')
    for i,sq in enumerate(chess.scan_forward(occ)):
        p=b.piece_at(sq);code=p.piece_type-1+(0 if p.color else 6)
        r[8+i//2] |= code << (4*(i%2))
    r[27]=0 if b.turn else 1
    return list(r)
def expected(b):
    out=[]
    for c in (b.turn,not b.turn):
        for ts in ((chess.PAWN,),(chess.KNIGHT,chess.BISHOP),(chess.ROOK,chess.QUEEN)):
            n=sum(b.is_pinned(c,sq) for t in ts for sq in b.pieces(t,c))
            out.append(9*len(out)+n)
    return out
def main():
    boards=[chess.Board(f) for f in FENS]
    for i,m in [(6,"e1g1"),(7,"e5d6"),(8,"a7a8n")]:
        p=chess.Board(FENS[i]);p.push_uci(m);boards.append(p);p=p.copy();p.pop();boards.append(p)
    boards += [b.mirror() for b in list(boards)]
    for b in list(boards):
        n=b.copy();n.push(chess.Move.null());boards.append(n)
    raw=torch.tensor([pack(b) for b in boards],dtype=torch.uint8)
    new=decode(raw)
    assert new[-1].tolist()==[expected(b) for b in boards]
    spec=importlib.util.spec_from_file_location('a4_control',sys.argv[1]);A=importlib.util.module_from_spec(spec);spec.loader.exec_module(A)
    base=A.Net(768,7);candidate=Net(768,7)
    miss=candidate.load_state_dict(base.state_dict(),strict=False);assert miss.missing_keys==['pin'] and not miss.unexpected_keys
    assert torch.count_nonzero(candidate.pin)==0
    ctl=A.decode(raw);assert all(torch.equal(x,y) for x,y in zip(ctl,new[:6]))
    with torch.no_grad(): assert torch.equal(base(*ctl[:4]),candidate(*new[:4],new[-1]))
    loss_of(candidate,raw,0.).backward();assert candidate.pin.grad is not None and torch.isfinite(candidate.pin.grad).all()
    print('PASS PIN oracle',len(boards),'positions; exact zero output and finite gradient, no optimizer step')
if __name__=='__main__':main()
