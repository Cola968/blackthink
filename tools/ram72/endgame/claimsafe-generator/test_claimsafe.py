import copy,time,collections
import chess,numpy as np
from produce_claimsafe import run_trajectory
from verify_claimsafe import verify
class Reply:
 def __init__(self,m,aligned=True,score=0):
  self.move=m;self.info={'string':f'ram72 nodes 10000 score {score} depth 8 completed {m.uci() if aligned else "-"} played {m.uci()} hidden 768'}
class Script:
 def __init__(self,moves,aligned=True):self.moves=list(moves);self.aligned=aligned
 def play(self,b,*a,**kw):
  assert self.moves,'script exhausted before natural ending'
  return Reply(b.parse_uci(self.moves.pop(0)),self.aligned)
def fixture(fen,moves,status,result,term=None,aligned=True,max_plies=400):
 g=run_trajectory(Script(moves,aligned),17,1,10000,time.monotonic()+10,np.array([],dtype='<u8'),[],fen,True,max_plies)
 v=verify(g,allow_fixture=True);assert v['status']==status and v['result']==result,(g,v,status,result)
 if term:assert g['termination']==term,(g['termination'],term)
 return g
cyc=['g1f3','g8f6','f3g1','f6g8']
a=fixture(chess.STARTING_FEN,cyc*2+['f2f3','e7e5','g2g4','d8h4'],'HELD_AMBIGUOUS','0-1','CHECKMATE');assert any(e['side']=='W' and 'THREEFOLD_CURRENT' in e['witnesses'] for e in a['claims']);assert a['admitted_candidate_count']==0
b=fixture(chess.STARTING_FEN,cyc*4,'NATURAL_ELIGIBLE','1/2-1/2','FIVEFOLD_REPETITION');assert len(b['search'])==16
c=fixture('7k/5Q2/6K1/8/8/8/8/8 w - - 149 50',['f7g7'],'NATURAL_ELIGIBLE','1-0','CHECKMATE');assert any(e['side']=='W' and 'FIFTY_CURRENT' in e['witnesses'] for e in c['claims'])
d=fixture('8/8/8/8/8/8/4k3/R5K1 w - - 149 76',['a1a2'],'NATURAL_ELIGIBLE','1/2-1/2','SEVENTYFIVE_MOVES')
e=fixture('7k/5Q2/6K1/8/8/8/8/8 b - - 150 76',[],'NATURAL_ELIGIBLE','1/2-1/2','STALEMATE')
f=fixture('8/8/8/8/8/8/4k3/6K1 w - - 100 50',[],'NATURAL_ELIGIBLE','1/2-1/2','INSUFFICIENT_MATERIAL')
g=fixture('8/8/8/8/8/8/4k3/R5K1 w - - 0 50',['a1a2'],'UNRESOLVED_REJECT',None,'PLY_CAP',max_plies=1);assert g['raw_candidate_count']==1 and g['admitted_candidate_count']==0
h=fixture('8/8/8/8/8/8/4k3/R5K1 w - - 0 50',['a1a2'],'UNRESOLVED_REJECT',None,'PLY_CAP',aligned=False,max_plies=1);assert h['raw_candidate_count']==0
i=fixture('8/8/8/8/8/8/4k3/R5K1 w - - 99 50',['a1a2'],'UNRESOLVED_REJECT',None,'PLY_CAP',max_plies=1);assert i['claims'][0]['witnesses']['FIFTY_PROSPECTIVE'] is not None
# Tampering must fail closed: lost claim, forged terminal, unsupported held label, bad history, wrong witness, wrong policy.
for target,edit in [(a,lambda x:x['claims'].pop(0)),(a,lambda x:x.update(result='1/2-1/2')),(a,lambda x:x.update(admitted_candidate_count=1)),(a,lambda x:x['claims'][0].update(history_sha='0'*64)),(i,lambda x:x['claims'][0]['witnesses'].update(FIFTY_PROSPECTIVE='a1a1')),(g,lambda x:x.update(policy='AUTO_CLAIM'))]:
 bad=copy.deepcopy(target);edit(bad)
 try:verify(bad,allow_fixture=True)
 except (ValueError,AssertionError):pass
 else:raise AssertionError('tamper accepted')
print('PASS 9 generator trajectories +6 fail-closed tamper cases')
