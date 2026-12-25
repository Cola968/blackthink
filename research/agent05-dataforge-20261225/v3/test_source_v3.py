import importlib.util,collections,pathlib,unittest
P=pathlib.Path(__file__).with_name('source_v3.py');s=importlib.util.spec_from_file_location('v3',P);v=importlib.util.module_from_spec(s);s.loader.exec_module(v)
class Tests(unittest.TestCase):
 def test_config_disjoint(self):
  a,b=v.CFG.values();self.assertLess(a[0]+a[1],b[0]-10000);self.assertEqual(a[2:],(12000,3000,48*1024**2))
 def test_ordinary_diversity_not_rare_gate(self):
  m=v.load(pathlib.Path.cwd());v.configure(m,'normal');m.TRAIN=m.DEV=8
  pool=collections.defaultdict(list);i=0
  for sp in ('train','validation'):
   for ph in ('opening','middlegame','endgame'):
    for stm in ('white','black'):
     for _ in range(2 if ph=='middlegame' else 1):
      i+=1;pool[sp,ph,stm].append(dict(id=str(i),canonical_sha256=str(i),index=i,ply=24,split=sp,phase=ph,stm=stm,**{k:False for k in m.MINIMA}))
  a,c,r=m.select(pool);self.assertEqual(len(a),16);self.assertEqual(m.quality(a)['status'],'SOURCE_GATE_REVIEW_PENDING');self.assertTrue(m.quality(a)['rare_observations_only']);self.assertEqual(r['train']['targeted'],0);self.assertEqual(a,m.select(pool)[0])
  pool['train','opening','white'][0]['canonical_sha256']=pool['validation','opening','white'][0]['canonical_sha256'];a,c,r=m.select(pool);self.assertEqual(len(a),15);self.assertEqual(m.quality(a)['status'],'SOURCE_GATE_BLOCK')
 def test_special_still_rare_block(self):
  m=v.load(pathlib.Path.cwd());v.configure(m,'special');m.TRAIN=m.DEV=8
  rows=[dict(split=sp,**{k:False for k in m.MINIMA})for sp in ('train','validation')for _ in range(8)]
  q=m.quality(rows);self.assertEqual(q['status'],'SOURCE_GATE_BLOCK');self.assertEqual(len(q['failed_quotas']),16)
if __name__=='__main__':unittest.main()
