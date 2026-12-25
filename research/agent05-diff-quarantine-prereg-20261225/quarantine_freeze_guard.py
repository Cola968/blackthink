"""Pure post-join score-blind freeze guard, NOT an actual stage-C replay runner.
Future root/AG07 driver must bind and independently replay all immutable raw games,
project eligible rows only AFTER verified full join. No label/training side effects.
"""
from collections import Counter
import quarantine_common as q
p=q.p
QUOTAS={(phase,stm):192 if phase=='middlegame'else 96 for phase in ('opening','middlegame','endgame')for stm in ('white','black')}
FIELDS={'id','index','ply','phase','stm','canonical_sha256','history_sha256','game_sha256','game_moves_sha256'}
HASHES=FIELDS-{'index','ply','phase','stm'}
def validate_join(doc,bind):
 p.need(doc.get('schema')=='AG07_QUARANTINE_FULLPATH_JOIN_TERMINAL_V1' and doc.get('agent')=='AG07'and doc.get('source_run')==q.RUN and doc.get('status')=='QUARANTINE_JOIN_REVIEW_PENDING','independent complete join required')
 for k in ('raw_terminal_manifest_sha256','raw_terminal_receipt_sha256','historical_scope_manifest_sha256','producer_join_receipt_sha256'):p.need(p.hexdigest(bind.get(k))and doc.get(k)==bind[k],'actual join binding '+k)
 for k in ('independent_replay','all_available_prior_raw_paths_covered','all_scoped_historical_paths_replayed','exact_collision_set_equality','whole_game_filter_before_first_freeze'):p.need(doc.get(k)is True,'incomplete old full history join: '+k)
 for k in ('source_gate_approved','training_authorized','global_historical_clearance'):p.need(doc.get(k)is False,'join scope '+k)
 p.need(doc.get('candidate_count')==q.ATTEMPTS and doc.get('seed_start')==q.SEED and doc.get('seed_end_exclusive')==q.SEED+q.ATTEMPTS and p.hexdigest(doc.get('independent_verifier_sha256'))and isinstance(doc.get('exclusive_verification_lease'),str)and doc['exclusive_verification_lease'],'join fixed namespace/count/receipt')
 blocked=doc.get('blocked_game_ordinals');p.need(isinstance(blocked,list)and all(type(x)is int and 0<=x<q.ATTEMPTS for x in blocked)and blocked==sorted(set(blocked))and p.digest(p.canon(blocked)+b'\n')==doc.get('collision_set_sha256'),'exact collision ordinal set binding')
 return set(blocked)
def freeze(rows,join,bind,quotas=QUOTAS):
 """Use only independently replayed valid complete-game candidate rows; no scores.
 Caller must verify actual all 6k raw receipts and exact complete candidate projection.
 A colliding game is excluded before rank even if its collision happened later.
 Synthetic tests may supply small quotas; production freeze MUST pin exact QUOTAS.
 """
 blocked=validate_join(join,bind);p.need(all(k in QUOTAS and type(v)is int and v>0 for k,v in quotas.items()),'fixed representative quotas')
 candidates=[];ids=set();plies=set();raw_to_index={};game_binding={}
 for r in rows:
  p.need(set(r)==FIELDS and all(p.hexdigest(r[k])for k in HASHES) and type(r['index'])is int and q.SEED<=r['index']<q.SEED+q.ATTEMPTS and type(r['ply'])is int and 16<=r['ply']<300 and (r['ply']-16)%3==0 and (r['phase'],r['stm'])in QUOTAS,'exact score-blind projected row/schema')
  p.need(r['id']not in ids and (r['index'],r['ply'])not in plies,'duplicate projection');ids.add(r['id']);plies.add((r['index'],r['ply']))
  p.need(raw_to_index.setdefault(r['game_sha256'],r['index'])==r['index']and game_binding.setdefault(r['index'],(r['game_sha256'],r['game_moves_sha256']))==(r['game_sha256'],r['game_moves_sha256']),'raw consistency integrity only')
  if r['index']-q.SEED in blocked:continue
  rank=p.digest(p.canon([q.RUN,r['game_moves_sha256'],r['history_sha256'],r['canonical_sha256'],r['index'],r['ply']]))
  candidates.append((rank,r['index'],r['ply'],r))
 out=[];cells=Counter();games=set();paths=set();canonical=set()
 for _,_,_,r in sorted(candidates,key=lambda x:x[:3]):
  cell=r['phase'],r['stm'];idx=r['index'];moves=r['game_moves_sha256'];can=r['canonical_sha256']
  if cells[cell]>=quotas.get(cell,0)or idx in games or moves in paths or can in canonical:continue
  cells[cell]+=1;games.add(idx);paths.add(moves);canonical.add(can);out.append(r)
 p.need(dict(cells)==quotas and len(out)==sum(quotas.values()),'fixed representative quota shortage: BLOCK, no replacement')
 return out
