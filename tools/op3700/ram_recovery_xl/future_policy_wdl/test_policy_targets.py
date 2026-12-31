import chess, math, numpy as np
from policy_targets import *
def reject(fn):
 try:fn()
 except (ValueError,KeyError):return
 raise AssertionError('accepted invalid input')
fixtures=[chess.Board(),chess.Board('r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1'),chess.Board('r3k2r/8/8/8/8/8/8/R3K2R b KQkq - 0 1'),chess.Board('4k3/P7/8/8/8/8/7p/4K3 w - - 0 1'),chess.Board('4k3/P7/8/8/8/8/7p/4K3 b - - 0 1'),chess.Board('4k3/8/8/3pP3/8/8/8/4K3 w - d6 0 1')]
for b in fixtures:
 d=legal_map(b);assert all(0<=i<ACTIONS for i in d);assert sorted(d)==sorted(legal_map(b.mirror()))
assert set(m.uci() for m in fixtures[1].legal_moves if fixtures[1].is_castling(m))=={'e1g1','e1c1'}
assert set(m.uci() for m in fixtures[-1].legal_moves if fixtures[-1].is_en_passant(m))=={'e5d6'}
for b in fixtures[3:5]:assert len({encode(b,m) for m in b.legal_moves if m.promotion})==4
moves=['f2f3','e7e5','g2g4','d8h4'];r,_=replay(moves,1);p=dict(kind='OWN_ROOT_VISITS_V1',root_history_sha256=root_hash(r),counts={'e7e5':3,'d7d5':1});w=dict(kind='OWN_AUTOMATIC_TERMINAL_V1',result='0-1',termination='CHECKMATE')
t=targets(moves,1,p,w);assert t['wdl_available']==2 and not t['training_wdl_mask'] and not t['training_policy_mask'];assert abs(nll([0]*len(t['legal']),t['policy'],t['legal'])-math.log(len(t['legal'])))<1e-10
assert targets(moves,0,natural=w)['wdl_available']==0
assert targets([],0)['policy'] is None and targets([],0)['wdl_available'] is None
reject(lambda:targets([],0,natural=dict(w,result='1/2-1/2',termination='THREEFOLD_REPETITION')))
reject(lambda:targets(moves,1,dict(p,counts={'e2e4':1})))
reject(lambda:targets(moves,1,dict(p,root_history_sha256='0'*64)))
reject(lambda:targets(moves,1,dict(p,counts={'e7e5':0})))
reject(lambda:targets(moves,1,dict(p,counts={'e7e5':True})))
reject(lambda:targets(moves+['e2e4'],0))
claim=['g1f3','g8f6','f3g1','f6g8']*2
reject(lambda:targets(claim,0,natural=dict(kind='OWN_AUTOMATIC_TERMINAL_V1',result='1/2-1/2',termination='THREEFOLD_REPETITION')))
counts={'e2e4':3};r={k:'a'*64 for k in FIELDS};r.update(kind='OWN_ROOT_VISITS_V1',status='COMPLETE_VERIFIED_AUDIT_ONLY',gid=1,budget=10,counts_sha256=h(counts));e=dict(r)
assert validate_receipt(r,e,counts)['training_policy_mask'] is False
for rr,ee,cc in [(dict(r,budget=9),e,counts),(r,e,{'e2e4':4}),(dict(r,status='PARTIAL'),dict(e,status='PARTIAL'),counts),(dict(r,engine_sha256='a'),dict(e,engine_sha256='a'),counts)]:reject(lambda:validate_receipt(rr,ee,cc))
print('PASS action legal/canonical parity, 7 rejected labels, 4 receipt rejects, STM WDL and locked masks, legal-only CE')
