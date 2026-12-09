import chess,chess.engine,chess.syzygy,chess.pgn,json,pathlib,collections,statistics,random
from tb_prototype_corrected import select,adjudicate
ROOT=pathlib.Path('.').resolve(); rng=random.Random(20261211); fixtures=[]; previous=set(json.load(open('n3-endgame-holdout-fens.json')))
with chess.syzygy.open_tablebase('tb') as tb:
 for typ,n in [('KQKN-win',24),('KQKN-draw',12),('KQK-win',8)]:
  for i in range(n):
   strong=(i%2==0);turn=(i//2%2==0)
   while True:
    b=chess.Board(None);b.turn=turn
    symbols=['K','Q','k'] if typ=='KQK-win' else ['K','Q','k','n'];symbols=[s if strong else s.swapcase() for s in symbols]
    for sq,sym in zip(rng.sample(list(chess.SQUARES),len(symbols)),symbols):b.set_piece_at(sq,chess.Piece.from_symbol(sym))
    if not b.is_valid() or b.is_game_over() or b.fen() in previous:continue
    w=tb.probe_wdl(b);d=tb.probe_dtz(b)
    if typ.endswith('win') and (w!=(2 if turn==strong else -2) or not 11<=abs(d)<=40):continue
    if typ.endswith('draw') and w!=0:continue
    previous.add(b.fen());fixtures.append(dict(fen=b.fen(),strong=strong,typ=typ,dtz=d));break
 pathlib.Path('rule50/independent-fens.json').write_text(json.dumps(fixtures,indent=2)+'\n')
 reports=[];pg=[]
 for mode,path in [('baseline','v11/blackthink'),('geometry','rule50/geometry')]:
  for i,f in enumerate(fixtures):
   b=chess.Board(f['fen']);strong=f['strong'];g=chess.pgn.Game();g.setup(b);g.headers.update({'Event':f'Independent {f["typ"]} {i+1}','White':mode if strong else 'DTZ policy','Black':'DTZ policy' if strong else mode});node=g
   with chess.engine.SimpleEngine.popen_uci(str(ROOT/path),timeout=20) as e:
    e.configure({'Threads':1,'Hash':16,'EvalFile':str(ROOT/'v11/artifacts/n3-verified/n3-best-verified.bnn')});start=b.ply()
    for _ in range(200):
     if adjudicate(b):break
     mv=e.play(b,chess.engine.Limit(nodes=20000),game=g).move if b.turn==strong else select(b,tb)
     assert mv in b.legal_moves;node=node.add_variation(mv);b.push(mv)
   o=adjudicate(b);result=o.result() if o else '*';g.headers['Result']=result;pg.append(str(g));points=None if not o else .5 if o.winner is None else float(o.winner==strong);rr=dict(index=i+1,**f,mode=mode,plies=b.ply()-start,result=result,points=points,termination=o.termination.name if o else 'limit');reports.append(rr);print(rr,flush=True)
 pathlib.Path('rule50/independent-results.json').write_text(json.dumps(reports,indent=2)+'\n');pathlib.Path('rule50/independent-games.pgn').write_text('\n\n'.join(pg)+'\n')
for m in ('baseline','geometry'):
 for k in ('KQKN-win','KQKN-draw','KQK-win'):
  a=[r for r in reports if r['mode']==m and r['typ']==k];print(m,k,collections.Counter(r['points'] for r in a),statistics.median(r['plies'] for r in a),flush=True)
