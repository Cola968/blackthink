"""Independent python-chess legal transition fixtures for a closed draw strategy; no oracle or training."""
import chess, random, json
from pathlib import Path
rng=random.Random(26012508)

def geometry(b, side, allow_missing_bishop=False):
    p = tuple(b.pieces(chess.PAWN,side)); s = tuple(b.pieces(chess.BISHOP,side))
    if len(p)!=1 or len(s) not in ((0,1) if allow_missing_bishop else (1,)) or len(b.piece_map())!=3+len(s):return False
    f,r = chess.square_file(p[0]), chess.square_rank(p[0])
    if f not in (0,7) or r in (0,7):return False
    c=chess.square(f,7 if side else 0)
    parity=lambda a:(chess.square_rank(a)+chess.square_file(a))%2
    return (not s or parity(c)!=parity(s[0])) and chess.square_distance(b.king(not side),c)<=1

def strategy(b, side):
    # Defender can select a legal successor whose material is insufficient or geometry is preserved.
    if b.is_stalemate(): return True
    if b.turn==side: return False
    for m in b.legal_moves:
        a=b.copy(stack=False);a.push(m)
        if a.is_insufficient_material() or geometry(a,side,allow_missing_bishop=True): return True
    return False

def audit(b, side):
    if b.turn != side:
        assert strategy(b,side),b.fen()
        return 0,1
    n=0
    for m in b.legal_moves:
        a=b.copy(stack=False);a.push(m);n+=1
        assert not a.is_checkmate(), (b.fen(),m.uci())
        assert strategy(a,side), (b.fen(),m.uci(),a.fen())
    return n,0

def mk(side, p, s, k, d, turn):
    if len({p,s,k,d})<4:return None
    a=chess.Board.empty()
    for sq,pt,c in [(p,chess.PAWN,side),(s,chess.BISHOP,side),(k,chess.KING,side),(d,chess.KING,not side)]:
        a.set_piece_at(sq,chess.Piece(pt,c))
    a.turn=turn
    return a if a.is_valid() else None

def main():
    rows=[]; seen=set(); audit_attack=0; audit_defend=0; promotion_branches=0; coverage=set()
    for side in (True,False):
      for f in (0,7):
        c=chess.square(f,7 if side else 0)
        for d in [x for x in chess.SQUARES if chess.square_distance(c,x)<=1]:
          for r in range(1,7):
            p=chess.square(f,r)
            if p==d: continue
            for turn in (True,False):
              n=0
              for attempt in range(300):
                b=mk(side,p,rng.randrange(64),rng.randrange(64),d,turn)
                if b is None or b.fen() in seen or not geometry(b,side): continue
                a, z = audit(b,side);audit_attack+=a;audit_defend+=z
                promotion_branches += sum(m.promotion is not None for m in b.legal_moves) if turn==side else 0
                rows.append((1,b.fen()));seen.add(b.fen());coverage.add((side,f,r,d,turn));n+=1
                if n==2:break
    for i in range(20000):
        side=rng.choice((True,False)); p=rng.randrange(8,56);s,k,d=(rng.randrange(64) for _ in range(3));turn=rng.choice((True,False)); b=mk(side,p,s,k,d,turn)
        if b is None or b.fen() in seen or geometry(b,side):continue
        rows.append((0,b.fen()));seen.add(b.fen())
        if sum(x[0]==0 for x in rows)>=192:break
    # Explicit nonmatching material and structurally conservative rejects, all legal geometries.
    for fen in [chess.STARTING_FEN,'7k/8/8/8/8/8/8/K7 w - - 0 1','7k/8/8/8/8/8/P7/K7 w - - 0 1','7k/8/8/8/8/8/NN5P/K7 w - - 0 1']:
        b=chess.Board(fen);assert b.is_valid(); rows.append((0,fen))
    out=Path(__file__).parent
    (out/'fixtures.tsv').write_text(''.join(f'{v}\t{fen}\n' for v,fen in rows))
    stats={'positive':sum(v for v,_ in rows),'negative':sum(not v for v,_ in rows),'geometric_cells':len(coverage),'all_legal_attacker_transitions_checked':audit_attack,'defender_turn_positions_checked':audit_defend,'promotion_transitions_checked':promotion_branches,'seed':26012508}
    print(json.dumps(stats,sort_keys=True));(out/'fixture_stats.json').write_text(json.dumps(stats,sort_keys=True)+'\n')
if __name__=='__main__':main()
