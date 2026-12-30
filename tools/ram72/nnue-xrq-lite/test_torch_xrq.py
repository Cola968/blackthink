"""Tiny synthetic XRQ Torch oracle and zero-init gradient gate, no optimizer or real data."""
import chess, torch, importlib.util, sys
from train_xrq import decode, Net, loss_of
FENS=[chess.STARTING_FEN,"k2r4/8/8/3P4/3Q4/8/8/4K3 w - - 0 1",
      "k2r4/8/8/3p4/3Q4/8/8/4K3 w - - 0 1",
      "k2r4/8/3N4/3P4/3Q4/8/8/4K3 w - - 0 1",
      "k2r4/8/8/8/3Q4/8/8/4K3 w - - 0 1",
      "k7/6b1/8/4P3/3Q4/8/8/4K3 w - - 0 1",
      "r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1",
      "q3k3/8/8/3pP3/8/8/8/4K3 w - d6 0 1",
      "4k3/P7/8/8/8/8/8/4K3 w - - 0 1"]
def pack(b):
    r=bytearray(32);occ=int(b.occupied);r[:8]=occ.to_bytes(8,'little')
    for i,sq in enumerate(chess.scan_forward(occ)):
        p=b.piece_at(sq);code=p.piece_type-1+(0 if p.color else 6)
        r[8+i//2] |= code << (4*(i%2))
    r[27]=0 if b.turn else 1
    return list(r)
def expected(b):
    ids=[]
    for c in (b.turn,not b.turn):
        de=at=0
        for q in b.pieces(chess.QUEEN,c):
            for df in (-1,0,1):
                for dr in (-1,0,1):
                    if not (df or dr):continue
                    f,r=chess.square_file(q)+df,chess.square_rank(q)+dr
                    occupied=[]
                    while 0<=f<8 and 0<=r<8 and len(occupied)<2:
                        p=b.piece_at(chess.square(f,r))
                        if p: occupied.append(p)
                        f+=df;r+=dr
                    if len(occupied)==2:
                        first,second=occupied
                        if second.color!=c and second.piece_type in (chess.QUEEN,chess.BISHOP if df and dr else chess.ROOK):
                            if first.color==c:de+=1
                            else:at+=1
        ids.extend([9*len(ids)+min(de,8),9*(len(ids)+1)+min(at,8)])
    return ids
def main():
    boards=[chess.Board(f) for f in FENS]
    for i,m in [(6,"e1g1"),(7,"e5d6"),(8,"a7a8q")]:
        p=chess.Board(FENS[i]);p.push_uci(m);boards.append(p);p=p.copy();p.pop();boards.append(p)
    boards += [b.mirror() for b in list(boards)]
    for b in list(boards):
        n=b.copy();n.push(chess.Move.null());boards.append(n)
    raw=torch.tensor([pack(b) for b in boards],dtype=torch.uint8)
    new=decode(raw);assert new[-1].tolist()==[expected(b) for b in boards]
    spec=importlib.util.spec_from_file_location('a4_control',sys.argv[1]);A=importlib.util.module_from_spec(spec);spec.loader.exec_module(A)
    base=A.Net(768,7);candidate=Net(768,7)
    miss=candidate.load_state_dict(base.state_dict(),strict=False);assert miss.missing_keys==['xrq'] and not miss.unexpected_keys
    assert torch.count_nonzero(candidate.xrq)==0
    ctl=A.decode(raw);assert all(torch.equal(x,y) for x,y in zip(ctl,new[:6]))
    with torch.no_grad(): assert torch.equal(base(*ctl[:4]),candidate(*new[:4],new[-1]))
    loss_of(candidate,raw,0.).backward();assert candidate.xrq.grad is not None and torch.isfinite(candidate.xrq.grad).all()
    print('PASS XRQ oracle',len(boards),'positions; exact zero output and finite gradient, no optimizer step')
if __name__=='__main__':main()
