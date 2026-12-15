import chess,random,subprocess,json,sys
if len(sys.argv)!=3: raise SystemExit("usage: python n6_promotion_see_differential.py RED_DRIVER GREEN_DRIVER")
rng=random.Random(20261215);v={chess.PAWN:100,chess.KNIGHT:310,chess.BISHOP:330,chess.ROOK:500,chess.QUEEN:950,chess.KING:20000}
def gain(b,m):
 return (100 if b.is_en_passant(m) else v.get(b.piece_type_at(m.to_square),0))+(v[m.promotion]-100 if m.promotion else 0)
def exchange(b,to):
 best=0
 for m in list(b.generate_legal_captures()):
  if m.to_square!=to: continue
  g=gain(b,m); b.push(m); s=g-exchange(b,to); b.pop();best=max(best,s)
 return best
rows={}
while len(rows)<1000:
 b=chess.Board(None);b.turn=rng.choice([True,False]);f=rng.randrange(1,7);to=chess.square(f,0); pawn=chess.square(f+rng.choice([-1,1]),1);b.set_piece_at(pawn,chess.Piece(chess.PAWN,chess.BLACK))
 if rng.random()<.75:b.set_piece_at(to,chess.Piece(rng.choice([2,3,4,5]),not b.turn))
 for c in [True,False]:
  for pt in [6]+[rng.choice([2,3,4,5]) for _ in range(rng.randrange(2,5))]:
   sq=rng.choice([i for i in chess.SQUARES if b.piece_at(i) is None]);b.set_piece_at(sq,chess.Piece(pt,c))
 if not b.is_valid():continue
 if rng.random()<.5:b=b.mirror();to=chess.square_mirror(to);pawn=chess.square_mirror(pawn)
 for m in list(b.legal_moves):
  if m.to_square!=to or m.from_square==pawn:continue
  g=gain(b,m);fen=b.fen();b.push(m);score=g-exchange(b,to);b.pop();rows[(fen,m.uci())]=score
  if len(rows)>=1000:break
payload=''.join(f'{f}\t{m}\n' for f,m in rows)
result={}
for arm in ['red','green']:
 p=subprocess.run([sys.argv[1 if arm=='red' else 2]],input=payload,text=True,capture_output=True,check=True)
 scores=list(map(int,p.stdout.split()));assert len(scores)==len(rows)
 errors=[{'fen':f,'move':m,'expected':val,'got':got} for ((f,m),val),got in zip(rows.items(),scores) if got!=val]
 result[arm]={'tested':len(rows),'mismatches':len(errors),'examples':errors[:10]}
print(json.dumps(result,indent=2))
raise SystemExit(result['green']['mismatches'] != 0)
