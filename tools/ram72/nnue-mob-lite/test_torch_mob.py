"""Tiny synthetic MOB Torch oracle/zero-init gradient only."""
import chess, torch, importlib.util, sys
from train_mob import decode, Net, loss_of
FENS=[chess.STARTING_FEN,"k7/8/8/8/3B4/8/8/4K3 w - - 0 1",
      "k7/8/8/2p5/3B4/4P3/8/4K3 w - - 0 1",
      "3k4/8/3p4/8/8/2b5/3B4/4K3 w - - 0 1",
      "4k3/8/3b4/8/8/8/8/7K b - - 0 1",
      "r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1",
      "4k3/8/8/3pP3/8/8/2B5/4K3 w - d6 0 1",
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
        danger=0
        for sq in b.pieces(chess.PAWN,not c):danger |= int(b.attacks(sq))
        safe=~(int(b.occupied)|danger)
        n=sum((int(b.attacks(sq))&safe).bit_count() for sq in b.pieces(chess.BISHOP,c))
        out.append(27*len(out)+min(n,26))
    return out
def main():
    boards=[chess.Board(f) for f in FENS]
    for i,m in [(5,"e1g1"),(6,"e5d6"),(7,"a7a8b")]:
        p=chess.Board(FENS[i]);p.push_uci(m);boards.append(p);p=p.copy();p.pop();boards.append(p)
    boards += [b.mirror() for b in list(boards)]
    for b in list(boards):
        n=b.copy();n.push(chess.Move.null());boards.append(n)
    raw=torch.tensor([pack(b) for b in boards],dtype=torch.uint8)
    new=decode(raw);assert new[-1].tolist()==[expected(b) for b in boards]
    spec=importlib.util.spec_from_file_location('a4_control',sys.argv[1]);A=importlib.util.module_from_spec(spec);spec.loader.exec_module(A)
    base=A.Net(768,7);candidate=Net(768,7)
    miss=candidate.load_state_dict(base.state_dict(),strict=False);assert miss.missing_keys==['mob'] and not miss.unexpected_keys
    assert torch.count_nonzero(candidate.mob)==0
    ctl=A.decode(raw);assert all(torch.equal(x,y) for x,y in zip(ctl,new[:6]))
    with torch.no_grad(): assert torch.equal(base(*ctl[:4]),candidate(*new[:4],new[-1]))
    loss_of(candidate,raw,0.).backward();assert candidate.mob.grad is not None and torch.isfinite(candidate.mob.grad).all()
    print('PASS MOB oracle',len(boards),'positions; exact zero output and finite gradient, no optimizer step')
if __name__=='__main__':main()
