"""Own OP3700 compact schema reference, EVAL_ONLY code. No network/training/data inputs.
Python-chess used only as a board representation. Exact feature IDs and multisets.
"""
import chess
P,N,B,R,Q,K = chess.PAWN,chess.KNIGHT,chess.BISHOP,chess.ROOK,chess.QUEEN,chess.KING
def rel_rank(sq,color): return chess.square_rank(sq) if color else 7-chess.square_rank(sq)
def is_passed(board,sq,color):
    f=chess.square_file(sq); r=rel_rank(sq,color)
    return not any(abs(chess.square_file(t)-f)<=1 and rel_rank(t,color)>r for t in board.pieces(P,not color))
def p0(board,perspective):
    ids=[]
    for color in (perspective,not perspective):
        rel=int(color!=perspective); pawns=list(board.pieces(P,color))
        for sq in pawns:
            f=chess.square_file(sq); r=rel_rank(sq,color)
            assert 1<=r<=6
            adjacent=[t for t in pawns if abs(chess.square_file(t)-f)==1]
            flags=(is_passed(board,sq,color),not adjacent,
                   sum(chess.square_file(t)==f for t in pawns)>=2,
                   any(rel_rank(t,color) in (r,r-1) for t in adjacent))
            for flag,yes in enumerate(flags):
                if yes: ids.append(rel*24+flag*6+r-1)
    assert len(ids)<=64 and all(0<=i<48 for i in ids)
    return sorted(ids)
def npm(board):
    return sum(len(board.pieces(t,c))*w for c in (True,False) for t,w in ((N,3),(B,3),(R,5),(Q,9)))
def dist(a,b): return max(abs(chess.square_file(a)-chess.square_file(b)),abs(chess.square_rank(a)-chess.square_rank(b)))
def e0(board,perspective):
    if npm(board)>12: return []
    a,b=board.king(perspective),board.king(not perspective)
    assert a is not None and b is not None
    df=abs(chess.square_file(a)-chess.square_file(b)); dr=abs(chess.square_rank(a)-chess.square_rank(b))
    klass=0 if df==0 and dr==2 else 1 if dr==0 and df==2 else 2 if df==dr==2 else 3
    ids=[dist(a,b),8+klass]
    for owner in (perspective,not perspective):
        goals=[chess.square(chess.square_file(sq),7 if owner else 0)
               for sq in board.pieces(P,owner) if is_passed(board,sq,owner)]
        if goals:
            for j,king in enumerate((a,b)):
                ids.append(12+(2*int(owner!=perspective)+j)*8+min(dist(king,x) for x in goals))
    assert len(ids)<=6 and all(0<=i<44 for i in ids)
    return sorted(ids)
def m0(board,perspective):
    ids=[]; values=[]
    for rel,color in enumerate((perspective,not perspective)):
        counts=[len(board.pieces(t,color)) for t in (P,N,B,R,Q)]
        ids += [rel*50+i*10+min(n,9) for i,n in enumerate(counts)]
        colors={(chess.square_file(sq)+chess.square_rank(sq))%2 for sq in board.pieces(B,color)}
        ids.append(100+rel*3+len(colors))
        values.append(sum(n*w for n,w in zip(counts,(1,3,3,5,9))))
    ids.append(106+max(-8,min(8,values[0]-values[1]))+8)
    assert len(ids)==13 and all(0<=i<123 for i in ids)
    return sorted(ids)

def selftest():
    # Synthetic positions, no evaluation or training data.
    fens=[chess.STARTING_FEN,"8/5k2/8/8/PP6/P7/8/K7 w - - 0 1",
          "8/8/4k3/3p4/3P4/4K3/8/8 w - - 0 1",
          "8/5p2/4k3/3P4/8/8/8/K7 w - - 0 1",
          "8/8/4k3/8/3B4/8/5B2/K7 w - - 0 1",
          "1Q6/8/4k3/8/8/8/8/K7 w - - 0 1"]
    for fen in fens:
        b=chess.Board(fen)
        for f in (p0,e0,m0):
            for side in (True,False):
                assert f(b,side)==f(b.transform(chess.flip_horizontal),side)
                assert f(b,side)==f(b.mirror(),not side)
                c=b.copy(); c.push(chess.Move.null()); assert f(c,side)==f(b,side)
    b=chess.Board("8/5k2/8/8/PP6/P7/8/K7 w - - 0 1")
    assert p0(b,True)==[1,2,2,13,14,20,20] # three passed, a-file doubled, same-rank pair connected
if __name__=="__main__": selftest();print("compact feature synthetic checks passed")
