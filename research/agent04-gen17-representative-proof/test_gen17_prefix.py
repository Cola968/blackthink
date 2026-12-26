import collections,copy,random,unittest
import gen17_prefix as p
h=p.h
class Test(unittest.TestCase):
 def fixture(self):
  seed=244501000;job=p.opening(seed);b=p.chess.Board();ms=list(job)
  for u in job:b.push_uci(u)
  rng=random.Random(274);samples=[];nfast=nsamp=0
  while len(ms)<300 and not b.is_game_over(claim_draw=True):
   i=len(ms);m=rng.choice(sorted(b.legal_moves,key=lambda m:m.uci()));u=m.uci()
   if (i-12)%5==0:samples.append(dict(ply=i,cp=10,mate=None,bestmove=u,actual_nodes=20000,depth=3));nsamp+=1
   else:nfast+=1
   ms.append(u);b.push(m)
  result=b.result(claim_draw=True);over='ply-limit'if result=='*'else 'checkmate'if b.is_checkmate()else 'threefold'
  stats=dict(nodes_sampled=nsamp*20000,nodes_fast=nfast*2500,searches_sampled=nsamp,searches_fast=nfast,seconds_sampled=0.1,seconds_fast=0.1,game_seconds=0.2,nodes_are_real=True)
  return seed,job,dict(engine='Blackthink synthetic',index=seed,moves=ms,samples=samples,over=over,stats=stats)
 def test_seeded_full_replay(self):
  i,j,g=self.fixture();z,c,counts=p.verify_game(g,i,j,lambda:None);self.assertEqual(z['plies'],len(g['moves']));self.assertEqual(z['samples'],len(g['samples']));self.assertEqual(z['post_ply9_paths'],len(g['moves'])-9);self.assertTrue(h.issha(z['ordered_25B_paths_sha256']));self.assertEqual(counts['games_'+z['result']],1)
 def test_bad_history_sample_identity(self):
  i,j,g=self.fixture()
  for mut in (lambda g:g['moves'].__setitem__(12,'a1a8'),lambda g:g['moves'].__setitem__(0,'a2a3'),lambda g:g['samples'][0].__setitem__('bestmove','a1a8'),lambda g:g['samples'].pop(),lambda g:g['stats'].__setitem__('nodes_sampled',0),lambda g:g['stats'].__setitem__('seconds_fast',-1),lambda g:g.__setitem__('index',True)):
   bad=copy.deepcopy(g);mut(bad)
   with self.assertRaises((ValueError,p.chess.IllegalMoveError)):p.verify_game(bad,i,j,lambda:None)
 def test_exact_disposition_link(self):
  x={'game_id':'synthetic','ply':20,'network_symmetry_sha256':'a'*64,'teacher_cp_stm':10};y={'game_id':'synthetic','ply':25,'network_symmetry_sha256':'b'*64,'teacher_cp_stm':20};z={k:y[k]for k in ('game_id','ply','network_symmetry_sha256')};z['reason']='historical_AB';self.assertEqual(p.linked_rows([x,y],[x],[z]),{'excluded_historical_AB':1})
  for r,e in (([],[z]),([dict(x,teacher_cp_stm=11)],[z]),([x],[dict(z,network_symmetry_sha256='0'*64)]),([x],[dict(z,reason='unknown')])):
   with self.assertRaises(ValueError):p.linked_rows([x,y],r,e)
 def test_earliest_scope_helper_key(self):
  seed,j,g=self.fixture();b=p.chess.Board()
  for u in j:b.push_uci(u)
  self.assertEqual(len(h.canonical(b)),25);self.assertEqual(j,p.opening(seed));self.assertNotEqual(j,p.opening(seed+1))
if __name__=='__main__':unittest.main(verbosity=2)
