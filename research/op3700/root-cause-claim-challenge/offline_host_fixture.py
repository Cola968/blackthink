"""Offline-only protocol adapter semantics, not Lichess code or live API calls."""
import json
from pathlib import Path
import chess
D=Path(__file__).parent
def terminal(b,mode):
 o=b.outcome(claim_draw=False)
 if o:return o.result(),o.termination.name
 if mode=='LICHESS_BOT_SOURCE_MODEL':
  if b.is_fifty_moves():return '1/2-1/2','SOURCE_MODEL_AUTO50'
  if b.is_repetition(3):return '1/2-1/2','SOURCE_MODEL_AUTO3'
 return None
def legal_fide_claim(b,kind,move=None):
 if terminal(b,'FIDE') is not None:return False
 if kind=='CURRENT':
  return move is None and (b.is_repetition(3) or b.is_fifty_moves())
 if kind!='PROSPECTIVE' or move is None:return False
 try:m=b.parse_uci(move)
 except ValueError:return False
 if m not in b.legal_moves:return False
 q=b.copy();q.push(m)
 # Checkmate cannot be displaced by prospective 50.
 return q.is_repetition(3) or q.is_fifty_moves()
m=json.loads((D/'challenge-manifest.json').read_text());count=0
for c in m['cases']:
 b=chess.Board(c['start_fen'])
 for u in c['moves']:
  assert terminal(b,'FIDE') is None;b.push_uci(u)
 if c['claim_type']=='CURRENT':
  assert terminal(b,'FIDE') is None and legal_fide_claim(b,'CURRENT')
  assert terminal(b,'LICHESS_BOT_SOURCE_MODEL')==('1/2-1/2','SOURCE_MODEL_AUTO3')
  assert not legal_fide_claim(chess.Board(b.fen()),'CURRENT')
 else:
  assert terminal(b,'FIDE') is None and terminal(b,'LICHESS_BOT_SOURCE_MODEL') is None
  assert legal_fide_claim(b,'PROSPECTIVE',c['witness'])
  assert not legal_fide_claim(b,'PROSPECTIVE','a1a1')
  q=b.copy();q.push_uci(c['witness'])
  assert terminal(q,'FIDE') is None and terminal(q,'LICHESS_BOT_SOURCE_MODEL')==('1/2-1/2','SOURCE_MODEL_AUTO3')
 count+=1
# Distinct host rule at 50 moves, and mandatory mate precedence.
b=chess.Board('8/8/8/8/8/8/4k3/R5K1 w - - 99 50');assert legal_fide_claim(b,'PROSPECTIVE','a1a2') and terminal(b,'LICHESS_BOT_SOURCE_MODEL') is None
b.push_uci('a1a2');assert terminal(b,'FIDE') is None and terminal(b,'LICHESS_BOT_SOURCE_MODEL')==('1/2-1/2','SOURCE_MODEL_AUTO50')
count+=1
b=chess.Board('7k/5Q2/6K1/8/8/8/8/8 w - - 149 50');b.push_uci('f7g7');assert terminal(b,'FIDE')==terminal(b,'LICHESS_BOT_SOURCE_MODEL')==('1-0','CHECKMATE');count+=1
b=chess.Board('7k/5Q2/6K1/8/8/8/8/8 w - - 99 50');assert not legal_fide_claim(b,'PROSPECTIVE','f7g7');count+=1
print(json.dumps(dict(status='PASS',cases=count,scope='OFFLINE_ONLY_SOURCE_MODEL',live_api_calls=0)))
