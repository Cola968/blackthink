"""Predeclare targeted diagnostic roots from prior protected calibration only, no search."""
import hashlib,json
from pathlib import Path
import chess,chess.pgn,re
from verify_night_selfplay import sha,orbit
D=Path(__file__).parent.resolve();P=D/'games.jsonl';G=D.parent/'calibration-20261230.pgn'
rows=[json.loads(l) for l in P.open()];old=set((D.parent/'calibration-eval-only.hex').read_text().splitlines())
def rank(x):return hashlib.sha256(f'RAM72_CALIB_FAILURE_20261230:{x["idx"]}'.encode()).hexdigest()
def pick(rows,n,forced=None):
 seen_open=set();seen_opp=set();out=[]
 if forced:
  out.append(forced);seen_open.add(tuple(forced['event']['history_through_prev'][:16]));seen_opp.add(forced['opponent'])
 # First breadth across opponents; then unique-opening fill.
 for distinct in (True,False):
  for x in sorted(rows,key=rank):
   e=x['event'];opening=tuple(e['history_through_prev'][:16])
   if x in out or opening in seen_open or (distinct and x['opponent'] in seen_opp):continue
   out.append(x);seen_open.add(opening);seen_opp.add(x['opponent'])
   if len(out)==n:return out
 return out
def freeze(x):
 e=x['event'];b=chess.Board()
 for u in e['history_through_prev']:b.push_uci(u)
 assert b.fen()==e['prev']['fen'] and orbit(b).hex() in old and b.turn==(e['g3_color']=='W')
 assert b.parse_uci(e['prev']['move']) in b.legal_moves
 a=b.copy();a.push_uci(e['prev']['move']);a.push_uci(e['reply']);assert a.fen()==e['onset']['fen'] and orbit(a).hex() in old
 return dict(idx=e['idx'],opp=e['opponent'],round=e['round'],g3_color=e['g3_color'],reported_result=e['result'],termination=e['termination'],root_fen=b.fen(),root_orbit=orbit(b).hex(),history=e['history_through_prev'],actual_g3_move=e['prev']['move'],actual_opponent_reply=e['reply'],onset_fen=a.fen(),onset_orbit=orbit(a).hex(),prev_cp=e['prev']['score']['cp'],onset_cp=e['onset']['score']['cp'],opponent_prior_cp=e['opponent_before_cp'],delta=e['delta'],tags=e['tags'],regime=e['onset']['regime'],passers=e['onset']['opp_advanced_passers'])
loss=[x for x in rows if x['result']=='loss' and x['event']]
passer=[x for x in loss if 'advanced_enemy_passer' in x['event']['tags']]
promotion=next(x for x in passer if x['idx']==325)
a=pick(passer,8,promotion)
quiet=[x for x in loss if 'sharp_quiet_no_material_loss' in x['event']['tags'] and x['event']['onset']['stage']=='queen_present' and x not in a]
b=pick(quiet,8)
passer_controls=pick([x for x in rows if x['result']=='draw' and x['event'] and 'advanced_enemy_passer' in x['event']['tags']],4)
controls=[x for x in rows if x['result']=='draw' and x['event'] and 'sharp_quiet_no_material_loss' in x['event']['tags'] and x['event']['onset']['stage']=='queen_present']
c=pick(controls,5)
# Read exact source comments and all prefix keys for preselected cases;
# no new evaluation or engine run. Winning controls with matched sustained
# negative threshold do not exist; preserve that limitation rather than fake it.
all_cases=[freeze(x) for x in a+b+c+passer_controls]
by_id={x['idx']:x for x in all_cases}
with G.open() as f:
 i=0
 while (game:=chess.pgn.read_game(f)):
  i+=1
  if i not in by_id:continue
  x=by_id[i];nodes=list(game.mainline());rootply=len(x['history']);b0=game.board();keys=set();same=0;target=chess.Board(x['root_fen'])._transposition_key()
  for j,u in enumerate(x['history']):
   assert b0._transposition_key()!=target or j<rootply
   same+=b0._transposition_key()==target
   k=orbit(b0).hex();assert k in old;keys.add(k);assert nodes[j].move.uci()==u;b0.push_uci(u)
  assert b0.fen()==x['root_fen'];keys.add(orbit(b0).hex())
  assert nodes[rootply].move.uci()==x['actual_g3_move'] and nodes[rootply+1].move.uci()==x['actual_opponent_reply']
  def comment(j):
   if j<0:return None
   raw=nodes[j].comment;m=re.match(r'^([+-]?(?:\d+(?:\.\d+)?|M\d+))/(\d+)',raw)
   assert m,raw
   return {'raw':raw,'kind':'mate' if 'M' in m[1] else 'cp','raw_score':m[1],'perspective':'side_to_move_as_engine_reported','depth':int(m[2])}
  x.update(root_ply=rootply,previous_occurrences=same,current_threefold=b0.is_repetition(3),current_or_prospective_claim=b0.can_claim_draw(),root_comment=comment(rootply),prior_opponent_comment=comment(rootply-1),reply_comment=comment(rootply+1),onset_comment=comment(rootply+2),path_key_count=len(keys),path_key_sha256=hashlib.sha256(''.join(k+'\n' for k in sorted(keys)).encode()).hexdigest())
  for j in (rootply,rootply+1):
   b0.push(nodes[j].move);assert orbit(b0).hex() in old
  assert b0.fen()==x['onset_fen']
m=dict(schema='RAM72_CALIB_FAILURE_DIAGNOSTICS_V1',scope='EVAL_ONLY',status='FROZEN_READ_ONLY_NO_SEARCH',pgn_sha=sha(G),screen_games_sha=sha(P),selection='promotion #325 predeclared exceptional; rank sha256 deterministic across all eligible cases, prioritize distinct opponents then unique 16ply opening, no own new query results; coherent diagnostic not prevalence sample',passer_loss=[by_id[x['idx']] for x in a],passer_draw_control=[by_id[x['idx']] for x in passer_controls],queen_quiet_loss=[by_id[x['idx']] for x in b],queen_quiet_draw_control=[by_id[x['idx']] for x in c],control_limitation='No winning games crossed sustained -150 threshold; only four draw passer controls and two queen-present quiet-threat draw controls available in frozen data. No fabricated win controls.',proposed_queries='After root coordination: one cold engine with complete hash pin and full history, 20k/100k/500k unrestricted+forced actual (separate root trees), compare alternate legal moves and tactical forcing lines, no target training; prioritize promotion case and first cohort; run two independent toggles only after supported pattern and fixed budget.',limitations='All decisive original games adjudicated; own/opponent comments different evaluation scales, not reference labels. Diagnostic cases outcome-conditioned, not objective losses and not independent Elo.')
(D/'diagnostic-manifest.json').write_text(json.dumps(m,indent=2,sort_keys=True)+'\n');print(sha(D/'diagnostic-manifest.json'),len(a),len(passer_controls),len(b),len(c))
