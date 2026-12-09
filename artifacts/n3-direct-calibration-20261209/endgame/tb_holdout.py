"""Deterministic independent KQKN holdout; no training data and no code tuning."""
import chess,chess.engine,chess.syzygy,chess.pgn,random,json,pathlib
from tb_prototype_corrected import select,adjudicate
ROOT=pathlib.Path('.').resolve(); rng=random.Random(20261209); fens=[]
with chess.syzygy.open_tablebase('tb') as tb:
 while len(fens)<12:
  b=chess.Board(None);b.turn=len(fens)%2==0
  for sq,p in zip(rng.sample(list(chess.SQUARES),4),['K','Q','k','n']):b.set_piece_at(sq,chess.Piece.from_symbol(p))
  if not b.is_valid() or b.is_game_over():continue
  wdl=tb.probe_wdl(b);dtz=tb.probe_dtz(b)
  if wdl!=(2 if b.turn else -2) or not 11<=abs(dtz)<=40:continue
  if b.fen() not in fens:fens.append(b.fen())
 pathlib.Path('n3-endgame-holdout-fens.json').write_text(json.dumps(fens,indent=2)+'\n')
 reports=[];pg=[]
 for i,fen in enumerate(fens):
  for mode in ('N3-20k','offline-DTZ'):
   b=chess.Board(fen);g=chess.pgn.Game();g.setup(b);g.headers.update({'Event':f'Unseen KQKN test {i+1}','White':mode,'Black':'DTZ policy'});node=g
   with chess.engine.SimpleEngine.popen_uci(str(ROOT/'v11/blackthink'),timeout=20) as e:
    e.configure({'Threads':1,'Hash':16,'EvalFile':str(ROOT/'v11/artifacts/n3-verified/n3-best-verified.bnn')})
    start=b.ply()
    for _ in range(200):
     if adjudicate(b):break
     mv=e.play(b,chess.engine.Limit(nodes=20000),game=g).move if mode=='N3-20k' and b.turn else select(b,tb)
     assert mv in b.legal_moves;node=node.add_variation(mv);b.push(mv)
   outcome=adjudicate(b);result=outcome.result() if outcome else '*';g.headers['Result']=result;pg.append(str(g))
   rr=dict(index=i+1,fen=fen,mode=mode,plies=b.ply()-start,result=result,termination=outcome.termination.name if outcome else 'limit');reports.append(rr);print(rr,flush=True)
 pathlib.Path('n3-endgame-holdout.json').write_text(json.dumps(reports,indent=2)+'\n');pathlib.Path('n3-endgame-holdout.pgn').write_text('\n\n'.join(pg)+'\n')
