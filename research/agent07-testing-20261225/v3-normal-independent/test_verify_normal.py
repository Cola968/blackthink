import collections,importlib.util,pathlib,random,unittest,chess,copy
import verify_normal as v
class V3Tests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  p=pathlib.Path('day25-expansion/agent05-v3/source_v3_parallel.py');spec=importlib.util.spec_from_file_location('producer_test_only',p);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);cls.base=m.load(pathlib.Path.cwd());m.configure(cls.base,'normal');cls.base.TRAIN=cls.base.DEV=8
 def test_state_independent(self):
  r=random.Random(7731);b=chess.Board()
  import sys;sys.path.insert(0,str(pathlib.Path.cwd()/'bt-feature-audit/h512-ab-match'));from opening_keys import digest
  for _ in range(500):
   self.assertEqual(v.key(b),digest(b));self.assertEqual(v.state(b,v.key(b)),self.base.state(b,digest))
   b=chess.Board()if b.is_game_over()else b.copy();
   if not b.is_game_over():b.push(r.choice(list(b.legal_moves)))
 def test_selection_and_supply(self):
  seeds={sp:iter([i for i in range(v.SEED,v.SEED+1000)if v.split(i)==sp])for sp in v.GOAL};pool=[];n=0
  for sp in v.GOAL:
   for ph in v.PHASES:
    for stm in v.COLORS:
     for _ in range(6):
      i=next(seeds[sp]);n+=1;pool.append(dict(id=str(n),canonical_sha256=str(n),index=i,ply=24,split=sp,phase=ph,stm=stm,**{k:n%2==0 for k in v.MIN},fen='',history_sha256='',game_sha256=''))
  # synthetic cross-split duplicate and same-game near spacing, ownership/cap tests.
  pool[-1]['canonical_sha256']=pool[0]['canonical_sha256'];pool[1]['index']=pool[0]['index'];pool[1]['ply']=25
  by=collections.defaultdict(list)
  for z in pool:by[z['split'],z['phase'],z['stm']].append(z)
  owned,supply=self.base.source_supply(by);rows,cells,details=self.base.select(owned);self.assertEqual(v.summarize_select(pool,{'train':8,'validation':8}),(rows,supply,cells,details));self.assertEqual(len(rows),16)
 def test_suffix_reject_illegal(self):
  with self.assertRaises((ValueError,chess.IllegalMoveError)):v.legal_path(['e2e5'])
 def test_duplicate_candidate_block(self):
  z=dict(id='x',canonical_sha256='a',index=v.SEED,split=v.split(v.SEED),phase='opening',stm='white',ply=20,**{k:False for k in v.MIN})
  with self.assertRaises(ValueError):v.summarize_select([z,z],{'train':8,'validation':8})
if __name__=='__main__':unittest.main()
