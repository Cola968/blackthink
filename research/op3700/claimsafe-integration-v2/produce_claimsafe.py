"""Isolated claimsafe generator V2, no active producer edits.
Policy fixed: NATURAL_TERMINAL_HOLD_DECISIVE_LOSER_CLAIM_V1.
All optional legal claims logged and deferred; preserve actual natural result.
Held/unresolved traces never supply labels. No automatic claim or relabel.
"""
import hashlib,json,random,time
import chess,chess.engine
from claim_core import new_state,advance,claim_flags,crosscheck
from produce_night_selfplay import prefix_moves,telemetry,digest_hit
from verify_night_selfplay import phase,require
POLICY='NATURAL_TERMINAL_HOLD_DECISIVE_LOSER_CLAIM_V1'
def history_sha(root_fen,moves):
 return hashlib.sha256((root_fen+'\n'+' '.join(moves)).encode()).hexdigest()
def run_trajectory(engine,seed,gid,budget,deadline,digests,prefix,initial_fen=chess.STARTING_FEN,fixture=False,max_plies=400,scope='EVAL_ONLY_PROTOTYPE'):
 require(fixture or initial_fen==chess.STARTING_FEN,'production full history must start standard')
 require(fixture or 8<=len(prefix)<=20,'invalid production prefix')
 b,rep,dup=new_state(chess.Board(initial_fen));require(b.is_valid(),'invalid root')
 root=b.fen();history=[];events=[];moves=[];actual=0;rng=random.Random(seed^0x9E3779B97F4A7C15)
 def event(flags,stage,score=None,depth=None,aligned=None,nodes=None):
  if not flags:return
  crosscheck(b,flags)
  events.append({'ply':len(history),'side':'W' if b.turn else 'B','fen':b.fen(),'history_sha':history_sha(root,history),'stage':stage,'witnesses':flags,'decision':'DEFER_TO_NATURAL','completed_score':score,'completed_depth':depth,'aligned':aligned,'nodes':nodes})
 def finish(reason=None):
  o=b.outcome(claim_draw=False)
  if o is None:result=None;status='UNRESOLVED_REJECT';term=reason or 'PLY_CAP'
  else:
   result=o.result();term=o.termination.name
   winner=None if o.winner is None else ('W' if o.winner else 'B')
   status='HELD_AMBIGUOUS' if winner is not None and any(e['side']!=winner for e in events) else 'NATURAL_ELIGIBLE'
  return {'schema':'RAM72_CLAIMSAFE_LEDGER_V2','scope':scope,'policy':POLICY,'fixture':fixture,'initial_fen':root,'seed':seed,'game_id':gid,'budget':budget,'prefix':history[:len(prefix)] if len(history)<len(prefix) else list(prefix),'search':moves,'claims':events,'result':result,'termination':term,'eligibility':status,'native_nodes':actual,'raw_candidate_count':sum(x['sel'] for x in moves),'admitted_candidate_count':sum(x['sel'] for x in moves) if status=='NATURAL_ELIGIBLE' else 0,'final_fen':b.fen(),'final_history_sha':history_sha(root,history)}
 for u in prefix:
  if b.outcome(claim_draw=False) is not None:return finish('PREFIX_TERMINAL')
  m=b.parse_uci(u);require(m in b.legal_moves,'illegal prefix');flags=claim_flags(b,rep,dup);event(flags,'PREFIX')
  rep,dup=advance(b,m,rep,dup);history.append(u)
 for _ in range(max_plies):
  if b.outcome(claim_draw=False) is not None:break
  if time.monotonic()>=deadline:return finish('DEADLINE')
  q=engine.play(b,chess.engine.Limit(nodes=budget),game=gid,info=chess.engine.INFO_ALL)
  m=q.move;require(m is not None and m in b.legal_moves,'invalid bestmove')
  n,cp,dep,aligned=telemetry(q.info,m,budget);actual+=n
  flags=claim_flags(b,rep,dup);event(flags,'SEARCH',cp,dep,aligned,n)
  quiet=not b.is_check() and not b.is_capture(m) and m.promotion is None and b.halfmove_clock<80
  ph=phase(b);sel=(quiet and aligned and dep>0 and abs(cp)<4000 and n>=budget and ph in ('mid','end') and (ph=='end' or rng.random()<.55) and (abs(cp)<=1000 or rng.random()<.3))
  blocked=bool(sel and digest_hit(b,digests))
  moves.append({'uci':m.uci(),'cp':cp if abs(cp)<31999 else None,'nodes':n,'sel':bool(sel and not blocked),'protected_rejected':blocked,'completed_depth':dep,'aligned':aligned})
  rep,dup=advance(b,m,rep,dup);history.append(m.uci())
 return finish()
def generate(engine,seed,gid,budget,deadline,digests):
 prefix=prefix_moves(seed)
 if prefix is None:return None # invalid/terminal randomized prefix rejected, no rows
 return run_trajectory(engine,seed,gid,budget,deadline,digests,prefix)
