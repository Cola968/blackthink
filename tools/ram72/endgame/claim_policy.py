"""Optional prototype legal claim policy; not part of active production.
Natural automatic result precedes any claim. Policy OFF by default.
No external labels, no mutation of outcome or existing data.
"""
import chess
def legal_witness(b):
 if b.outcome(claim_draw=False) is not None:return None
 if b.is_fifty_moves():return {'reason':'FIFTY_CURRENT','move':None}
 if b.is_repetition(3):return {'reason':'THREEFOLD_CURRENT','move':None}
 # Explicit prospective legal move check. In particular castling is irreversible
 # for repetition but does NOT reset the halfmove clock; do not skip it.
 f=b.can_claim_fifty_moves();t=b.can_claim_threefold_repetition()
 if not f and not t:return None
 for m in sorted(b.legal_moves,key=lambda x:x.uci()):
  b.push(m)
  fifty=f and b.is_fifty_moves()
  third=t and b.is_repetition(3)
  b.pop()
  if fifty:return {'reason':'FIFTY_PROSPECTIVE','move':m.uci()}
  if third:return {'reason':'THREEFOLD_PROSPECTIVE','move':m.uci()}
 raise AssertionError('claim availability without legal witness')
def decide(b,completed_score,completed_depth,aligned,mode='NO_CLAIM'):
 if mode not in ('NO_CLAIM','RATIONAL'):raise ValueError('unknown claim policy')
 if mode=='NO_CLAIM' or b.outcome(claim_draw=False) is not None:return None
 if type(completed_score) is not int or type(completed_depth) is not int or completed_depth<=0 or aligned is not True or completed_score>0:return None
 return legal_witness(b)
def hold_decisive_loser_claim(actual_result,events,enabled=False):
 if not enabled or actual_result not in ('1-0','0-1'):return False
 winner='W' if actual_result=='1-0' else 'B'
 return any(e['side']!=winner for e in events)
