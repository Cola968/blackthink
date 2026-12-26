import random,unittest,copy
import verify_gen17_first_prefix as q
class Tests(unittest.TestCase):
 def fixture(self):
  seed=q.LO;job=q.opening(seed);b=q.chess.Board()
  for x in job:b.push_uci(x)
  moves=list(job);samples=[];r=random.Random(44)
  while len(moves)<300 and not b.is_game_over(claim_draw=False):
   j=len(moves);m=r.choice(sorted(b.legal_moves,key=q.chess.Move.uci))
   if (j-12)%5==0:samples.append(dict(ply=j,cp=0,mate=None,bestmove=m.uci(),actual_nodes=20000,depth=2))
   moves.append(m.uci());b.push(m)
  result=b.result(claim_draw=True);n=len(moves)-12-len(samples)
  return seed,job,dict(engine='Blackthink synthetic',index=seed,moves=moves,over='ply-limit'if result=='*'else'stalemate',samples=samples,stats=dict(nodes_sampled=20000*len(samples),nodes_fast=2500*n,searches_sampled=len(samples),searches_fast=n,seconds_sampled=0.1,seconds_fast=.1,game_seconds=.2,nodes_are_real=True))
 def test_game_and_duplicate_replay(self):
  i,job,g=self.fixture();z,cs,counts=q.game(g,i,job,lambda:None)
  self.assertEqual((z['result'],z['ordered_25B_paths_sha256'],z['post_ply9_paths']),q.replay(g['moves'],lambda:None))
  for bad in (dict(g,index=i+1),dict(g,moves=['a1a8']+g['moves'][1:]),dict(g,stats=dict(g['stats'],seconds_sampled=-1)),dict(g,samples=[dict(g['samples'][0],bestmove='a1a8')]+g['samples'][1:])):
   with self.assertRaises((ValueError,KeyError)):q.game(bad,i,job,lambda:None)
 def test_openings(self):
  self.assertEqual(q.opening(q.LO),q.opening(q.LO));self.assertEqual(len(q.opening(q.LO)),12);self.assertNotEqual(q.opening(q.LO),q.opening(q.LO+1))
 def test_link(self):
  a=dict(game_id='g',ply=15,network_symmetry_sha256='a'*64,cp=1);b=dict(game_id='h',ply=20,network_symmetry_sha256='b'*64,cp=2);x={k:b[k]for k in ('game_id','ply','network_symmetry_sha256')};x['reason']='historical_AB'
  self.assertEqual(dict(q.link([a,b],[a],[x])),{'excluded_historical_AB':1})
  with self.assertRaises(ValueError):q.link([a,b],[dict(a,cp=7)],[x])
  with self.assertRaises(ValueError):q.link([a,b],[a],[])
if __name__=='__main__':unittest.main()
