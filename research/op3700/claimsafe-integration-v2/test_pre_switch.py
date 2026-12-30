"""Focused generator-level rule tests against pinned production V2 modules."""
import collections,json,time
import chess,numpy as np
from produce_claimsafe import run_trajectory
from verify_claimsafe import verify
class Reply:
 def __init__(self,m,score):self.move=m;self.info={'string':f'ram72 nodes 10000 score {score} depth 8 completed {m.uci()} played {m.uci()} hidden 768'}
class Script:
 def __init__(self,moves,score):self.moves=list(moves);self.score=score
 def play(self,b,*a,**kw):return Reply(b.parse_uci(self.moves.pop(0)),self.score(b))
def fixture(name,fen,moves,expected,score=lambda b:0):
 g=run_trajectory(Script(moves,score),17,1,10000,time.monotonic()+10,np.array([],dtype='<u8'),[],fen,True,len(moves),scope='EVAL_ONLY')
 r=verify(g,allow_fixture=True,scope='EVAL_ONLY');assert (r['status'],r['result'],g['termination'])==expected
 return dict(name=name,claims=g['claims'],final_fen=g['final_fen'],result=g['result'],eligibility=g['eligibility'],termination=g['termination'],raw=g['raw_candidate_count'],admitted=g['admitted_candidate_count'])
cyc=['g1f3','g8f6','f3g1','f6g8'];kc=['e1f1','e8f8','f1e1','f8e8']
res=[]
g=fixture('losing_claimant_threefold',chess.STARTING_FEN,cyc*2+['f2f3','e7e5','g2g4','d8h4'],('HELD_AMBIGUOUS','0-1','CHECKMATE'),lambda b:-200 if b.turn else 200)
assert any(x['side']=='W' and x['completed_score']==-200 and 'THREEFOLD_CURRENT' in x['witnesses'] for x in g['claims']);res.append(g)
g=fixture('winner_claimant_mate_at_150','7k/5Q2/6K1/8/8/8/8/8 w - - 149 50',['f7g7'],('NATURAL_ELIGIBLE','1-0','CHECKMATE'),lambda _:800)
assert g['claims'][0]['witnesses']=={'FIFTY_CURRENT':None};res.append(g)
g=fixture('mandatory_75_versus_optional_fifty','8/8/8/8/8/8/4k3/R5K1 w - - 149 76',['a1a2'],('NATURAL_ELIGIBLE','1/2-1/2','SEVENTYFIVE_MOVES'));res.append(g)
g=fixture('castling_rights_repetition','r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1',kc*3,('UNRESOLVED_REJECT',None,'PLY_CAP'))
assert not any(x['ply']<=8 and x['side']=='W' and 'THREEFOLD_CURRENT' in x['witnesses'] for x in g['claims']);assert any(x['ply']==9 and 'THREEFOLD_PROSPECTIVE' in x['witnesses'] for x in g['claims']);res.append(g)
g=fixture('legal_ep_distinct','4k3/8/8/3pP3/8/8/8/4K3 w - d6 0 1',kc*3,('UNRESOLVED_REJECT',None,'PLY_CAP'))
assert not any(x['ply']==8 and 'THREEFOLD_CURRENT' in x['witnesses'] for x in g['claims']);res.append(g)
# Use black king a8, e-file rook pins e5 pawn; black king shuffle a8b8.
pc=['e1f1','a8b8','f1e1','b8a8']
g=fixture('pinned_illegal_ep_equivalent','k3r3/8/8/3pP3/8/8/8/4K3 w - d6 0 1',pc*3,('UNRESOLVED_REJECT',None,'PLY_CAP'))
assert any(x['ply']==8 and 'THREEFOLD_CURRENT' in x['witnesses'] for x in g['claims']);res.append(g)
print(json.dumps({'status':'PASS','case_count':len(res),'fixtures':res},indent=2))
