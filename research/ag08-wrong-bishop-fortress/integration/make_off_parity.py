"""Frozen 24 disjoint technically legal FENs for baseline versus OFF parity."""
import chess, pathlib, random, json
out=pathlib.Path(__file__).parent
old={x[2:] for x in (out.parent/'fixtures.tsv').read_text().splitlines()}
for r in (out/'technical_activation.jsonl').read_text().splitlines():
 q=json.loads(r);old.update((q['start_fen'],q['child_fen']))
rng=random.Random(92182510);rows=[]
for strong in(True,False):
 for f in(0,7):
  corner=chess.square(f,7 if strong else 0);zone=[s for s in chess.SQUARES if chess.square_distance(s,corner)<=1]
  parity=lambda q:(chess.square_file(q)+chess.square_rank(q))%2
  for kind in ('positive','positive','positive','right-bishop','remote-king','non-rook-pawn'):
   for _ in range(10000):
    p=chess.square(1 if f==0 else 6,rng.randint(1,6)) if kind=='non-rook-pawn' else chess.square(f,rng.randint(1,6));b,k=rng.sample(list(chess.SQUARES),2)
    d=rng.choice([s for s in chess.SQUARES if chess.square_distance(s,corner)==2]) if kind=='remote-king' else rng.choice(zone)
    if len({p,b,k,d})!=4 or ((parity(b)==parity(corner))!=(kind=='right-bishop')):continue
    z=chess.Board.empty()
    for sq,pt,c in [(p,chess.PAWN,strong),(b,chess.BISHOP,strong),(k,chess.KING,strong),(d,chess.KING,not strong)]:z.set_piece_at(sq,chess.Piece(pt,c))
    z.turn=rng.choice((True,False));
    if not z.is_valid() or z.fen() in old:continue
    old.add(z.fen());rows.append(dict(fen=z.fen(),kind=kind,index=len(rows)));break
   else:raise RuntimeError('No legal candidate')
assert len(rows)==24 and sum(x['kind']=='positive' for x in rows)==12
(out/'off_parity.jsonl').write_text(''.join(json.dumps(r,sort_keys=True)+'\n'for r in rows))
print('PASS 12 positive + 12 near-miss legal FENs, nonoverlap by exact FEN; no searches')
