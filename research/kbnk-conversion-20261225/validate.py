import csv,json,hashlib,collections,statistics,chess,chess.pgn
from pathlib import Path
P=Path('.')
games=list(csv.DictReader(open('GAMES.tsv'),delimiter='\t'));raw=list(csv.DictReader(open('MOVES.tsv'),delimiter='\t'));assert len(games)==24
keys=collections.defaultdict(list)
for r in raw:keys[(r['id'],r['budget'])].append(r)
rec=[];pgns=[]
for g in games:
 k=(g['id'],g['budget']);a=keys.pop(k);b=chess.Board(g['opening_fen']);game=chess.pgn.Game();game.setup(b);nd=game;assert len(a)==int(g['plies']);prev=int(g['initial_dtm'])
 total=0;best_delay=0
 for i,r in enumerate(a):
  assert int(r['ply'])==i and b.fen(en_passant='fen')==r['fen'] and int(r['stm'])==int(not b.turn) and int(r['current_dtm'])==prev
  m=chess.Move.from_uci(r['move']);assert m in b.legal_moves;v=int(r['child_dtm']);nodes=int(r['nodes'])
  if b.turn:assert 0<nodes<=int(g['budget']);total+=nodes
  else:assert nodes==0 and v==prev-1
  if b.turn and v>=0:best_delay=max(best_delay,v-(prev-1))
  b.push(m);nd=nd.add_variation(m);prev=v
 assert total==int(g['actual_nodes']);term=g['termination']
 if term=='mate':assert b.is_checkmate() and prev==0;res='1-0'
 elif term=='rule50':assert b.is_fifty_moves();res='1/2-1/2'
 elif term=='threefold':assert b.is_repetition(3);res='1/2-1/2'
 elif term=='stalemate':assert b.is_stalemate();res='1/2-1/2'
 elif term=='minor_capture':assert b.is_insufficient_material();res='1/2-1/2'
 elif term=='theoretical_draw':assert prev==-1;res='*'
 else:raise AssertionError(term)
 game.headers.update({'Result':res,'Round':f'{g["id"]}.{g["budget"]}','Termination':term});pgns.append(str(game));rec.append(dict(g,actual_nodes=total,plies=int(g['plies']),initial_dtm=int(g['initial_dtm']),max_single_move_delay=best_delay))
assert not keys
P.joinpath('GAMES.pgn').write_text('\n\n'.join(pgns)+'\n')
summary={}
for budget in ('10000','100000'):
 a=[r for r in rec if r['budget']==budget];m=[r['plies']-r['initial_dtm'] for r in a if r['termination']=='mate'];summary[budget]=dict(games=len(a),terminations=dict(collections.Counter(r['termination'] for r in a)),mean_mate_excess_plies=statistics.mean(m)if m else None,max_mate_excess_plies=max(m)if m else None,actual_nodes=sum(r['actual_nodes']for r in a),legal_played_plies=sum(r['plies']for r in a))
P.joinpath('REPORT.json').write_text(json.dumps(dict(scope='technical actual Gen13 KBNK conversion vs deterministic exact max-DTM defense, root panel highest DTM bin of previous E031, no Elo/training',summary=summary,games=rec,table_sha256=hashlib.file_digest(P.joinpath('TABLE.i16').open('rb'),'sha256').hexdigest()),indent=2)+'\n');print(summary)
