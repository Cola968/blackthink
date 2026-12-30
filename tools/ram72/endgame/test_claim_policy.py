import chess
from claim_policy import legal_witness,decide,hold_decisive_loser_claim
b=chess.Board('8/8/8/8/8/8/4k3/R5K1 w - - 99 50')
assert legal_witness(b)['reason']=='FIFTY_PROSPECTIVE'
assert decide(b,0,10,True) is None
assert decide(b,1,10,True,'RATIONAL') is None
assert decide(b,0,0,True,'RATIONAL') is None
assert decide(b,0,10,False,'RATIONAL') is None
assert decide(b,0,10,True,'RATIONAL')['reason']=='FIFTY_PROSPECTIVE'
b.halfmove_clock=100;assert legal_witness(b)['reason']=='FIFTY_CURRENT'
b=chess.Board()
for m in ['g1f3','g8f6','f3g1','f6g8','g1f3','g8f6','f3g1']:b.push_uci(m)
assert legal_witness(b)=={'reason':'THREEFOLD_PROSPECTIVE','move':'f6g8'}
b.push_uci('f6g8');assert legal_witness(b)['reason']=='THREEFOLD_CURRENT'
b=chess.Board('7k/6Q1/6K1/8/8/8/8/8 b - - 100 50')
assert b.is_checkmate() and decide(b,-500,10,True,'RATIONAL') is None
assert hold_decisive_loser_claim('1-0',[{'side':'B'}]) is False
assert hold_decisive_loser_claim('1-0',[{'side':'B'}],True) is True
assert hold_decisive_loser_claim('1-0',[{'side':'W'}],True) is False
assert hold_decisive_loser_claim('1/2-1/2',[{'side':'B'}],True) is False
# Non-zeroing castling remains legal fifty-rule witness even though castling is irreversible.
b=chess.Board('r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 99 50')
c=b.parse_uci('e1g1');assert c in b.legal_moves and b.is_irreversible(c) and not b.is_zeroing(c);b.push(c);assert b.is_fifty_moves()
print('PASS: 15 assertions + terminal and castling edge case')
