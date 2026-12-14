"""Cross-check Fathom against independently implemented python-chess Syzygy."""
import chess,chess.syzygy,random,subprocess,sys,json
from pathlib import Path
assert len(sys.argv)==3,"usage: test_wdl_oracle.py probe_cli tabledir"
rng=random.Random(926170)
mats=['KQk','KRk','KPk','KBk','KNk','KQkr','KPPk','KRPk','KNPk','KBPk','KQkp']
fens=[];expected=[];by_material={}
with chess.syzygy.open_tablebase(sys.argv[2]) as tb:
 for mat in mats:
  tested=0; tries=0
  while tested<100 and tries<10000:
   tries+=1
   b=chess.Board.empty()
   for sq,sym in zip(rng.sample(range(64),len(mat)),mat):
    b.set_piece_at(sq,chess.Piece.from_symbol(sym))
   b.turn=rng.choice([True,False])
   if not b.is_valid() or b.is_game_over(): continue
   if rng.randrange(2): b=b.mirror()
   try: v=tb.probe_wdl(b)
   except KeyError: continue
   fens.append(b.fen());expected.append(str(1 if v==2 else -1 if v==-2 else 0));tested+=1
  by_material[mat]=tested
 # Invalid-clock and unavailable material require unknown rather than invented WDL.
 for fen in ['7k/8/8/8/8/8/Q7/K7 w - - 1 1','7k/7r/8/8/8/8/R7/K7 w - - 0 1']:
  fens.append(fen);expected.append('unknown')
p=subprocess.run([sys.argv[1],sys.argv[2]],input='\n'.join(fens)+'\n',text=True,capture_output=True,check=True)
actual=[x for x in p.stdout.splitlines() if x in ('-1','0','1','unknown','invalid')]
if len(actual)!=len(expected): raise AssertionError((len(actual),len(expected),p.stdout[:200],p.stderr))
bad=[(f,a,b) for f,a,b in zip(fens,actual,expected) if a!=b]
print(json.dumps(dict(total=len(expected),mismatch=len(bad),by_material=by_material,examples=bad[:10])))
assert not bad
