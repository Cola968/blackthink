import json,pathlib,chess,chess.pgn,hashlib
p=pathlib.Path(__file__).resolve().parent;rows=[l.split('\t')for l in (p/'openings.tsv').read_text().splitlines()];assert len(rows)==len(set(fen for fen,_ in rows))==64
out={}
for comp in ('BA',):
 state=[json.loads(l)for l in (p/(comp+'.jsonl')).open()];g=[];f=(p/(comp+'.pgn')).open()
 while (game:=chess.pgn.read_game(f))is not None:g.append(game)
 assert len(g)==len(state)==128;seen=set();paths=set();plies=0
 for rec,game in zip(state,g):
  assert not game.errors and (rec['pair'],rec['candidate_white'])not in seen;seen.add((rec['pair'],rec['candidate_white']));fen,hist=rows[rec['pair']];moves=list(game.mainline_moves());assert ' '.join(x.uci()for x in moves[:8])==hist
  b=game.board()
  for i,m in enumerate(moves):
   assert m in b.legal_moves;b.push(m)
   if i==7:assert b.fen(en_passant='fen')==fen
  result=b.outcome(claim_draw=True);score=None if result is None else .5 if result.winner is None else float(result.winner==rec['candidate_white']);assert score==rec['score'];assert game.headers['Result']==rec['result'];assert game.headers['White']==(comp[0]if rec['candidate_white']else comp[1]);assert len(moves)==rec['plies'];assert rec['overruns']==0;assert sum(rec['actual_nodes'])>0;assert rec['actual_nodes'][0]<=10000*((len(moves)-8+1)//2) and rec['actual_nodes'][1]<=10000*((len(moves)-8+1)//2)
  if score is None:assert len(moves)==308 and rec['reason']=='PLY_CAP'
  else:assert result.result()==rec['result'] and result.termination.name==rec['reason']
  plies+=len(moves);paths.add(tuple(m.uci()for m in moves))
 out[comp]={'games':len(g),'pairs':len(seen)//2,'legal_plies':plies,'unique_full_paths':len(paths),'state_sha256':hashlib.file_digest((p/(comp+'.jsonl')).open('rb'),'sha256').hexdigest()}
(p/'VALIDATE.json').write_text(json.dumps(out,indent=2)+'\n');print(out)
