import chess, unittest
from source_gate import reserve,seed_for,generate_source,orbit
# Construct legal seeded independent trajectory then artificial engine query fixture.
class GateTests(unittest.TestCase):
 def test_reserve(self):
  r=set();self.assertEqual(len(reserve(0xd0000000,{1},r)),17)
  with self.assertRaises(ValueError):reserve(0xd0000000,{1},r)
  with self.assertRaises(ValueError):reserve(0xc0000000,set(),set())
  self.assertNotEqual(seed_for('a',1),seed_for('a',2))
 def test_protected_and_deadline(self):
  def q(b,m,n):
   u=(m or sorted(x.uci() for x in b.legal_moves))[0];return dict(uci=u,nodes=n,cp=0,aligned=True,pv_paths=[[u]])
  events=[]; paths=set()
  result=generate_source(dict(gid=1,seed=4,phase='mid',target_ply=32),q,lambda k:False,events.append,lambda:sum(x['event']=='MOVE'for x in events)>=15,paths)
  self.assertEqual(result['reason'],'DEADLINE_OR_STORAGE');self.assertIsNone(result['root']);self.assertGreaterEqual(len(paths),15)
  events=[]; paths=set()
  result=generate_source(dict(gid=2,seed=4,phase='mid',target_ply=32),q,lambda k:True,events.append,lambda:False,paths)
  self.assertEqual(result['reason'],'PROTECTED_PREFIX');self.assertEqual(len(result['full_moves']),12);self.assertIsNone(result['root'])
if __name__=='__main__':unittest.main()
