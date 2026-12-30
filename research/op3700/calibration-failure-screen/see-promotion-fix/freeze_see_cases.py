"""Independent python-chess legal target-only optional-stop SEE reference."""
import chess,random,json,hashlib
from pathlib import Path
D=Path(__file__).parent
VAL={1:100,2:310,3:330,4:500,5:950,6:20000}
def immediate(b,m):
 return (100 if b.is_en_passant(m) else VAL[b.piece_type_at(m.to_square)] if b.is_capture(m) else 0)+(VAL[m.promotion]-100 if m.promotion else 0)
def reply(b,target):
 # All legal recaptures (including all underpromotions), optional stop by
 # convention even if side in check; only target-square material, no mate.
 best=0
 for m in list(b.generate_legal_captures(to_mask=chess.BB_SQUARES[target])):
  gain=immediate(b,m);b.push(m);score=gain-reply(b,target);b.pop()
  best=max(best,score)
 return best
def oracle(b,m):
 assert m in b.legal_moves;gain=immediate(b,m);q=b.copy();q.push(m);return gain-reply(q,m.to_square)
def trigger(b,m):
 rank=chess.square_rank(m.to_square)
 if rank not in (0,7) or b.is_castling(m):return False
 color=(rank==7)
 return bool((b.attackers_mask(color,m.to_square)&b.pieces_mask(chess.PAWN,color))&~chess.BB_SQUARES[m.from_square])
rng=random.Random(3700325);cases=[];keys=set();special=['EXACT325','MIRROR325']
def add(b,m,kind):
 assert b.is_valid() and m in b.legal_moves
 k=(b.fen(),m.uci())
 if k in keys:return False
 keys.add(k);cases.append(dict(fen=k[0],move=k[1],expected=oracle(b,m),kind=kind,trigger=trigger(b,m)));return True
b=chess.Board('2r3Q1/7P/8/2p5/1kPp4/8/p4PK1/8 b - - 0 67');m=b.parse_uci('c8g8');assert add(b,m,'EXACT325') and oracle(b,m)==-400
bm=b.mirror();mm=chess.Move(chess.square_mirror(m.from_square),chess.square_mirror(m.to_square));assert add(bm,mm,'MIRROR325') and oracle(bm,mm)==-400
# Curated target-square EP (nonpromotion control), pinned and king recapture controls.
for fen,u,k in [('4k3/8/8/3pP3/8/8/8/4K3 w - d6 0 1','e5d6','EP_CONTROL'),
 ('1r6/p2pq3/2b3k1/8/2P2pPR/P4N2/3PP3/RNB1KB2 b Q - 1 23','c6f3','PIN_CONTROL'),
 ('4k3/8/8/8/8/8/4r3/4K3 w - - 0 1','e1e2','KING_CAPTURE_CONTROL')]:
 q=chess.Board(fen);z=q.parse_uci(u);add(q,z,k)
# 200 targeted synthetic legal roots: target back rank + adjacent promoting
# pawn, varying side/attacker/victim and extra x-ray/pinned/king captures.
for i in range(50000):
 if sum(x['kind']=='PROMO_RANDOM' for x in cases)>=240:break
 target=chess.square(rng.randrange(1,7),7);adj=target+rng.choice([-9,-7]);q=chess.Board(None);q.turn=rng.choice([True,False])
 q.set_piece_at(adj,chess.Piece(chess.PAWN,True));q.set_piece_at(target,chess.Piece(rng.choice([2,3,4,5]),not q.turn))
 occ={target,adj}
 # kings and 2–6 random extra pieces, some sliders aligned with target.
 for color in (True,False):
  sq=rng.choice([x for x in range(64) if x not in occ]);occ.add(sq);q.set_piece_at(sq,chess.Piece(6,color))
 for _ in range(rng.randrange(2,7)):
  sq=rng.choice([x for x in range(64) if x not in occ]);occ.add(sq);q.set_piece_at(sq,chess.Piece(rng.choice([2,3,4,5]),rng.choice([True,False])))
 if not q.is_valid():continue
 for z in q.legal_moves:
  if z.to_square==target and trigger(q,z):
   add(q,z,'PROMO_RANDOM')
   if rng.random()<.5:
    qm=q.mirror();zm=chess.Move(chess.square_mirror(z.from_square),chess.square_mirror(z.to_square),promotion=z.promotion);add(qm,zm,'PROMO_RANDOM')
   break
assert sum(x['kind']=='PROMO_RANDOM' for x in cases)>=240
# Nonpromotion comparison on deterministic real legal positions, excludes trigger.
for i in range(150):
 q=chess.Board()
 for _ in range(rng.randint(10,100)):
  if q.is_game_over():break
  q.push(rng.choice(list(q.legal_moves)))
 for z in list(q.legal_moves):
  if q.is_capture(z) and not trigger(q,z):add(q,z,'NONPROMO_CONTROL')
(D/'cases.json').write_text(json.dumps(cases,indent=2,sort_keys=True)+'\n')
(D/'cases.tsv').write_text(''.join(f"{c['fen']}|{c['move']}|{c['expected']}|{c['kind']}\n" for c in cases))
print(len(cases),sum(c['trigger'] for c in cases),sum(c['kind']=='NONPROMO_CONTROL' for c in cases))
