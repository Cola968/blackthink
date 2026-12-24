"""Synthetic fixture only: legal paths and variations, invalid move/count fail."""
import pathlib,tempfile,sys,json
from types import SimpleNamespace
import chess
import external_paths_receipt as e
P=pathlib.Path(__file__).resolve().parent
sys.path.insert(0,str(P.parent/'kaggle-partial-holdout'));import holdout_manifest as hm
with tempfile.TemporaryDirectory() as t:
 p=pathlib.Path(t)/'fixture.pgn';p.write_text('[Event "fixture"]\n[Result "*"]\n\n1. e4 (1. d4 d5) e5 2. Nf3 *\n')
 keys=set();assert e.parse(p,{'format':'pgn','games':1},hm,keys)==1 and len(keys)==6
 q=pathlib.Path(t)/'fixture.jsonl';q.write_text(json.dumps({'moves':['e2e4','e7e5','g1f3'],'pvs':[{'fen':chess.STARTING_FEN,'moves':['d2d4','d7d5']}]})+'\n')
 k=set();meta={'format':'jsonl-uci','games':1,'fields':{'moves':'moves','from_startpos':True,'pvs':'pvs'}};assert e.parse(q,meta,hm,k)==1 and k==keys
 for m in [dict(meta,games=2),dict(meta,fields={'moves':'missing','from_startpos':True})]:
  try:e.parse(q,m,hm,set())
  except (ValueError,KeyError):pass
  else:raise AssertionError('bad input accepted')
 q.write_text('{"moves":["e2e5"],"pvs":[]}\n')
 try:e.parse(q,meta,hm,set())
 except ValueError:pass
 else:raise AssertionError('illegal move accepted')
print('PASS: PGN variation and JSONL legal-path parity; invalid count, missing or illegal moves reject')
