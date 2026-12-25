"""Frozen synthetic technical activation paths only, no game/strength claims."""
import chess, pathlib, random, json
out=pathlib.Path(__file__).parent
old={x[2:] for x in (out.parent/'fixtures.tsv').read_text().splitlines() if x.startswith('1\t')}
rng=random.Random(92182509);seen=set();rows=[]
def region(b,strong):
    p=list(b.pieces(chess.PAWN,strong)); bishop=list(b.pieces(chess.BISHOP,strong))
    if len(b.piece_map())!=4 or len(p)!=1 or len(bishop)!=1 or b.castling_rights or b.ep_square is not None:return False
    f,r=chess.square_file(p[0]),chess.square_rank(p[0]);c=chess.square(f,7 if strong else 0)
    parity=lambda q:(chess.square_file(q)+chess.square_rank(q))%2
    return f in(0,7) and r in range(1,7) and parity(bishop[0])!=parity(c) and chess.square_distance(b.king(not strong),c)<=1
for strong in(True,False):
 for f in(0,7):
  corner=chess.square(f,7 if strong else 0);zone=[s for s in chess.SQUARES if chess.square_distance(s,corner)<=1]
  for mover_strong in(True,False):
   mover=strong if mover_strong else not strong
   for rep in range(3):
    for _ in range(10000):
     p=chess.square(f,rng.randint(1,6));b,k,x=rng.sample(list(chess.SQUARES),3);d=rng.choice(zone)
     if len({p,b,k,d,x})<5:continue
     z=chess.Board.empty()
     for sq,pt,c in [(p,chess.PAWN,strong),(b,chess.BISHOP,strong),(k,chess.KING,strong),(d,chess.KING,not strong),(x,rng.choice((chess.KNIGHT,chess.ROOK)),not mover)]:z.set_piece_at(sq,chess.Piece(pt,c))
     z.turn=mover
     if not z.is_valid() or z.fen() in seen:continue
     cand=[]
     for m in sorted(z.legal_moves,key=lambda m:m.uci()):
      if not z.is_capture(m):continue
      a=z.copy(stack=False);a.push(m)
      if region(a,strong) and a.fen() not in old and a.fen() not in seen:cand.append((m.uci(),a.fen()))
     if not cand:continue
     u,a=cand[0];assert chess.Move.from_uci(u) in z.legal_moves
     rows.append(dict(start_fen=z.fen(),capture_uci=u,child_fen=a,strong='white' if strong else 'black',mover='strong' if mover_strong else 'defender',rook_file='a' if f==0 else 'h',index=len(rows)))
     seen.update((z.fen(),a));break
    else:raise RuntimeError('No technical path')
assert len(rows)==24 and len(seen)==48
(out/'technical_activation.jsonl').write_text(''.join(json.dumps(r,sort_keys=True)+'\n' for r in rows))
print('PASS 24 independent five-man legal capture paths; eight strata x3; no searches')
