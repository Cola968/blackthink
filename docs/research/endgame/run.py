import chess,chess.engine,chess.syzygy,chess.pgn,json,pathlib,collections,statistics,sys
from tb_prototype_corrected import select,adjudicate
ROOT=pathlib.Path('.').resolve();fens=json.load(open('n3-endgame-holdout-fens.json'));reports=[];pg=[]
with chess.syzygy.open_tablebase('tb') as tb:
 for mode,path in [('baseline','v11/blackthink'),('clock-only','rule50/clock-only'),('rule50','rule50/rule50')]:
  for i,(fen,nodes) in enumerate([(f,20000) for f in fens]+[('5Q2/4k1K1/8/8/3n4/8/8/8 b - - 0 70',100000)]):
   b=chess.Board(fen);g=chess.pgn.Game();g.setup(b);g.headers.update({'Event':f'Rule50 experiment {i+1}','White':mode,'Black':'DTZ policy'});node=g
   with chess.engine.SimpleEngine.popen_uci(str(ROOT/path),timeout=20) as e:
    e.configure({'Threads':1,'Hash':16,'EvalFile':str(ROOT/'v11/artifacts/n3-verified/n3-best-verified.bnn')});start=b.ply()
    for _ in range(200):
     if adjudicate(b):break
     mv=e.play(b,chess.engine.Limit(nodes=nodes),game=g).move if b.turn else select(b,tb)
     assert mv in b.legal_moves;node=node.add_variation(mv);b.push(mv)
   outcome=adjudicate(b);result=outcome.result() if outcome else '*';g.headers['Result']=result;pg.append(str(g));rr=dict(index=i+1,fen=fen,mode=mode,nodes=nodes,plies=b.ply()-start,result=result,termination=outcome.termination.name if outcome else 'limit');reports.append(rr);print(rr,flush=True)
 pathlib.Path('rule50/results.json').write_text(json.dumps(reports,indent=2)+'\n');pathlib.Path('rule50/games.pgn').write_text('\n\n'.join(pg)+'\n')
for m in ('baseline','clock-only','rule50'):
 a=[r for r in reports if r['mode']==m and r['index']<=12]; print(m,collections.Counter(r['result'] for r in a),collections.Counter(r['termination'] for r in a),statistics.median(r['plies'] for r in a),flush=True)
