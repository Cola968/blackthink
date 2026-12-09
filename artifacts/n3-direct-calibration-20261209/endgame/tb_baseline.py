import chess,chess.engine,chess.pgn,chess.syzygy,json,pathlib
from tb_prototype import select
root=pathlib.Path('.').resolve(); out=[]
with chess.syzygy.open_tablebase('tb') as tb:
 for nodes in (4000,20000,100000):
  b=chess.Board('5Q2/4k1K1/8/8/3n4/8/8/8 b - - 0 70');g=chess.pgn.Game();g.setup(b);g.headers.update({'Event':f'Blackthink endgame regression {nodes} nodes','White':'V11+N3','Black':'DTZ policy'});node=g
  with chess.engine.SimpleEngine.popen_uci(str(root/'v11/blackthink'),timeout=20) as e:
   e.configure({'Threads':1,'Hash':16,'EvalFile':str(root/'v11/artifacts/n3-verified/n3-best-verified.bnn')})
   for _ in range(100):
    if b.is_game_over(claim_draw=True):break
    m=e.play(b,chess.engine.Limit(nodes=nodes),game=g).move if b.turn==chess.WHITE else select(b,tb)
    assert m in b.legal_moves;node=node.add_variation(m);b.push(m)
  outcome=b.outcome(claim_draw=True);result=outcome.result() if outcome else '*';g.headers['Result']=result
  pathlib.Path(f'n3-endgame-baseline-{nodes}.pgn').write_text(str(g)+'\n');r=dict(nodes=nodes,plies=b.ply()-139,result=result,termination=outcome.termination.name if outcome else 'limit',final_fen=b.fen());out.append(r);print(r,flush=True)
pathlib.Path('n3-endgame-baseline.json').write_text(json.dumps(out,indent=2)+'\n')
