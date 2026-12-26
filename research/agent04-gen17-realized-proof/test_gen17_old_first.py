"""Small synthetic older source policy and metadata preflight; no raw historical body read."""
import copy,pathlib,unittest
import gen17_old_first as c
from test_gen17_realized import Test as RealizedFixture
P=pathlib.Path
class T(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.plan=c.parse(P(c.PLAN_REL).read_bytes());cls.classes=c.parse(P(c.g.CLASS_REL).read_bytes())
 def test_all_seven_metadata_only(self):
  class MetaOnly(c.h.Files):
   def read(self,name,*args):
    if name.startswith('gen17-night/shard-')and not name.endswith(('REPORT.json','.stderr')):raise AssertionError('raw history opened')
    return super().read(name,*args)
  for i in range(1,8):
   s,x=c.select(self.plan,self.classes,i);f=MetaOnly(P.cwd(),lambda:None);rr,r=c.preflight(f,self.plan,s,x);f.close();self.assertEqual(len(rr),x['workers']+5)
 def test_invalid_scope(self):
  for i in (0,8,True,-1):
   with self.assertRaises(ValueError):c.select(self.plan,self.classes,i)
  for k,v in [('terminal_policy','REALIZED_ONLY'),('sample_is_played_move',False),('worker_order','SHUFFLED'),('split','GAME_HASH_SPLIT')]:
   bad=copy.deepcopy(self.plan);bad['ordered_distinct_scopes'][0]['semantics'][k]=v;bad['ordered_distinct_scopes_sha256']=c.sha(c.canon(bad['ordered_distinct_scopes']))
   with self.assertRaises(ValueError):c.select(bad,self.classes,1)
 def fixture(self,i,accept=True,prospective=True):
  s,_=c.select(self.plan,self.classes,i);pol=s['semantics'];seed=244752080
  job,g=RealizedFixture().fixture_game(seed,accept)
  n=len(job);ms=g['moves'];st=g['stats']
  if accept and prospective:
   ms.pop();g['over']='threefold-next'
  g['samples']=[z for z in g['samples']if z['ply']<len(ms)]
  for z in g['samples']:
   z['actual_nodes']=pol['teacher_nodes']
   if pol['sample_is_played_move']:z['bestmove']=ms[z['ply']]
  ns=len(g['samples']);nf=len(ms)-n-(ns if pol['sample_is_played_move']else 0)
  st.update(nodes_sampled=ns*pol['teacher_nodes'],nodes_fast=nf*2500,searches_sampled=ns,searches_fast=nf)
  if not pol['scout']:
   for k in ('nodes_scout','scout_cp','scout_depth','scout_accepted'):st.pop(k)
  return pol,seed,job,g
 def test_distinct_semantics(self):
  for i in range(1,8):
   pol,seed,j,g=self.fixture(i);z,rows,cc=c.verify_game(g,seed,j,pol,lambda:None)
   self.assertEqual(z['result'],'1/2-1/2');self.assertEqual(z['realized_result'],'*');self.assertTrue(z['prospective_claim_endpoint']);self.assertFalse(z['native_python_result_mismatch'])
   self.assertEqual(z['teacher_game_move_disagreements']==0,i<=2);self.assertEqual(rows[0]['split'],('devval'if seed%8==0 else'train_candidate')if i==1 else ('devval'if c.hashlib.sha256(f'GEN17-DEV-SPLIT-V1:{seed}'.encode()).digest()[0]<32 else'train_candidate'))
 def test_realized_and_reject(self):
  pol,seed,j,g=self.fixture(5,True,False);z,_,_=c.verify_game(g,seed,j,pol,lambda:None);self.assertEqual(z['realized_result'],'1/2-1/2');self.assertFalse(z['prospective_claim_endpoint'])
  pol,seed,j,g=self.fixture(7,False);z,rows,cc=c.verify_game(g,seed,j,pol,lambda:None);self.assertEqual((z['result'],z['gameplay_plies'],rows,dict(cc)),('OPENING_ONLY',0,[],{'opening_rejected':1}))
  g['moves'].append('a2a3')
  with self.assertRaises(ValueError):c.verify_game(g,seed,j,pol,lambda:None)
 def test_mismatch_and_wrong_coupling(self):
  pol,seed,j,g=self.fixture(1);g['over']='checkmate';z,_,_=c.verify_game(g,seed,j,pol,lambda:None);self.assertTrue(z['native_python_result_mismatch']);self.assertEqual(z['result'],'1/2-1/2')
  pol,seed,j,g=self.fixture(3);g['stats']['searches_fast']-=1
  with self.assertRaises(ValueError):c.verify_game(g,seed,j,pol,lambda:None)
  pol,seed,j,g=self.fixture(1);b=c.chess.Board()
  for m in j:b.push_uci(m)
  g['samples'][0]['bestmove']=next(m.uci()for m in b.legal_moves if m.uci()!=g['moves'][len(j)])
  with self.assertRaises(ValueError):c.verify_game(g,seed,j,pol,lambda:None)
if __name__=='__main__':unittest.main()
