"""Synthetic standard rule fixtures independent of engine, no training."""
import chess
from claim_core import new_state,advance,automatic_from_history,claim_flags,crosscheck
passed=[]
def check(name,fen=None,moves=(),expected_auto=None,expected_claim=None):
 b,rep,dup=new_state(chess.Board(fen) if fen else None)
 for u in moves:
  rep,dup=advance(b,b.parse_uci(u),rep,dup)
 assert automatic_from_history(b,rep)==expected_auto,(name,b.fen(),automatic_from_history(b,rep),expected_auto)
 flags=claim_flags(b,rep,dup);crosscheck(b,flags)
 if expected_claim is not None:assert set(flags)==set(expected_claim),(name,flags,expected_claim)
 passed.append(name);return b,rep,dup
cyc=['g1f3','g8f6','f3g1','f6g8']
check('initial_no_claim',expected_claim=[])
check('twofold_not_threefold',moves=cyc,expected_claim=[])
check('third_occurrence_prospective',moves=cyc+cyc[:3],expected_claim=['THREEFOLD_PROSPECTIVE'])
check('threefold_current',moves=cyc*2,expected_claim=['THREEFOLD_CURRENT'])
check('fourfold_still_optional',moves=cyc*3,expected_claim=['THREEFOLD_CURRENT'])
check('fivefold_automatic_precedence',moves=cyc*4,expected_auto='FIVEFOLD_REPETITION',expected_claim=[])
check('same_fen_without_history_no_threefold',expected_claim=[])
check('fifty_prospective',fen='8/8/8/8/8/8/4k3/R5K1 w - - 99 50',expected_claim=['FIFTY_PROSPECTIVE'])
check('fifty_current',fen='8/8/8/8/8/8/4k3/R5K1 w - - 100 50',expected_claim=['FIFTY_CURRENT'])
check('seventyfive_automatic',fen='8/8/8/8/8/8/4k3/R5K1 w - - 150 76',expected_auto='SEVENTYFIVE_MOVES',expected_claim=[])
check('mate_precedence_halfmove150',fen='7k/6Q1/6K1/8/8/8/8/8 b - - 150 76',expected_auto='CHECKMATE',expected_claim=[])
check('stalemate_precedence_halfmove150',fen='7k/5Q2/6K1/8/8/8/8/8 b - - 150 76',expected_auto='STALEMATE',expected_claim=[])
check('dead_material_precedence',fen='8/8/8/8/8/8/4k3/6K1 w - - 100 50',expected_auto='INSUFFICIENT_MATERIAL',expected_claim=[])
check('same_color_bishop_dead_material',fen='7k/8/8/8/8/4b3/8/K1B5 w - - 100 50',expected_auto='INSUFFICIENT_MATERIAL',expected_claim=[])
b,rep,dup=check('castling_prospective_fifty',fen='r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 99 50',expected_claim=['FIFTY_PROSPECTIVE']);m=b.parse_uci('e1g1');assert m in b.legal_moves and b.is_irreversible(m) and not b.is_zeroing(m);b.push(m);assert b.is_fifty_moves();passed.append('castling_increments_halfmove')
b,rep,dup=new_state(chess.Board('r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1'));initial=b._transposition_key()
for u in ['e1f1','e8f8','f1e1','f8e8']:rep,dup=advance(b,b.parse_uci(u),rep,dup)
assert b._transposition_key()!=initial and rep[b._transposition_key()]==1;crosscheck(b,claim_flags(b,rep,dup));passed.append('castling_rights_distinguish_repetition')
a=chess.Board('4k3/8/8/3pP3/8/8/8/4K3 w - d6 0 1');c=chess.Board('4k3/8/8/3pP3/8/8/8/4K3 w - - 0 1');assert a.has_legal_en_passant() and a._transposition_key()!=c._transposition_key();passed.append('legal_ep_distinguishes_repetition')
a=chess.Board('k3r3/8/8/3pP3/8/8/8/4K3 w - d6 0 1');c=chess.Board('k3r3/8/8/3pP3/8/8/8/4K3 w - - 0 1');assert not a.has_legal_en_passant() and a._transposition_key()==c._transposition_key();passed.append('pinned_illegal_ep_does_not_distinguish')
b,rep,dup=new_state();k=b._transposition_key()
for u in cyc+['e2e4']:rep,dup=advance(b,b.parse_uci(u),rep,dup)
assert k not in rep and b.halfmove_clock==0 and not dup;passed.append('pawn_reset_irreversible_history')
print('PASS',len(passed),passed)
