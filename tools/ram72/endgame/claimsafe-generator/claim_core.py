"""Standard chess claim audit core, full legal history; no teacher labels.
Automatic outcome has precedence; optional claims never assert actual outcomes.
"""
import collections
import chess
def new_state(b=None):
 b=chess.Board() if b is None else b.copy()
 return b,collections.Counter({b._transposition_key():1}),False
def advance(b,m,rep,dup):
 assert m in b.legal_moves
 irre=b.is_irreversible(m);b.push(m)
 if irre:rep=collections.Counter();dup=False
 k=b._transposition_key();rep[k]+=1
 return rep,dup or rep[k]>=2
def automatic_from_history(b,rep,has_actual_legal_next=False):
 # An actual legal next move proves not mate/stalemate. Other automatic
 # termination checks must still apply. Final outcome checked separately.
 if has_actual_legal_next:
  assert b.is_valid()
  if b.is_insufficient_material():return 'INSUFFICIENT_MATERIAL'
  if b.halfmove_clock>=150:return 'SEVENTYFIVE_MOVES'
  if rep[b._transposition_key()]>=5:return 'FIVEFOLD_REPETITION'
  return None
 o=b.outcome(claim_draw=False)
 return None if o is None else o.termination.name
def claim_flags(b,rep,dup,has_actual_legal_next=False):
 if automatic_from_history(b,rep,has_actual_legal_next) is not None:return {}
 now3=rep[b._transposition_key()]>=3;now50=b.halfmove_clock>=100 if has_actual_legal_next else b.is_fifty_moves()
 # Current claim suffices; prospective examined only for rule not already current.
 by3=None;by50=None
 if (dup and not now3) or (b.halfmove_clock>=99 and not now50):
  for m in sorted(b.legal_moves,key=lambda m:m.uci()):
   irr=b.is_irreversible(m);zero=b.is_zeroing(m)
   t=(dup and not now3 and by3 is None and not irr)
   f=(b.halfmove_clock>=99 and not now50 and by50 is None and not zero)
   if not (t or f):continue
   b.push(m)
   if t and rep[b._transposition_key()]>=2:by3=m.uci()
   if f and b.is_fifty_moves():by50=m.uci()
   b.pop()
   if (now3 or by3 is not None or not dup) and (now50 or by50 is not None or b.halfmove_clock<99):break
 out={}
 if now3:out['THREEFOLD_CURRENT']=None
 elif by3:out['THREEFOLD_PROSPECTIVE']=by3
 if now50:out['FIFTY_CURRENT']=None
 elif by50:out['FIFTY_PROSPECTIVE']=by50
 return out
def crosscheck(b,flags):
 # No auto terminal is a precondition. Python chess allows claims even when
 # automatic termination already present, so compare only nonterminal.
 if b.outcome(claim_draw=False) is not None:assert not flags;return
 assert bool({'THREEFOLD_CURRENT','THREEFOLD_PROSPECTIVE'}&flags.keys())==b.can_claim_threefold_repetition()
 assert bool({'FIFTY_CURRENT','FIFTY_PROSPECTIVE'}&flags.keys())==b.can_claim_fifty_moves()
 for reason,uci in flags.items():
  if uci is None:
   assert b.is_repetition(3) if reason.startswith('THREE') else b.is_fifty_moves()
  else:
   m=b.parse_uci(uci);assert m in b.legal_moves;b.push(m)
   assert b.is_repetition(3) if reason.startswith('THREE') else b.is_fifty_moves()
   b.pop()
