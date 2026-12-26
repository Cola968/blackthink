import copy,pathlib,unittest
import gen17_class10_first4 as c
P=pathlib.Path
class ScopeTest(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.plan=c.parse(P(c.PLAN_REL).read_bytes());cls.classes=c.parse(P(c.g.CLASS_REL).read_bytes());cls.previous=c.parse(P(c.PREVIOUS_REL).read_bytes())
 def test_new_fixed_first4(self):
  q,r,d=c.select(self.plan,self.classes,self.previous,0)
  self.assertEqual(len(r),4);self.assertEqual(q['index'],0);self.assertEqual(r,self.plan['ordered_shards'][:4]);self.assertEqual(d['producer_sha256'],c.SRC[c.NEW_SOURCE]);self.assertEqual([x['seed_start']for x in r],[245100000,245101200,245102400,245103600])
 def test_negative_partitions(self):
  for j in (1,-1,41,True,False):
   with self.assertRaises(ValueError):c.select(self.plan,self.classes,self.previous,j)
  for change in ('order','gap','scope','bytes','source'):
   p=copy.deepcopy(self.plan)
   if change=='order':p['ordered_shards'][5],p['ordered_shards'][6]=p['ordered_shards'][6],p['ordered_shards'][5]
   if change=='gap':p['chunks'][2]['start_ordinal']+=1
   if change=='scope':p['no_training']=False
   if change=='bytes':p['ordered_shards'][9]['files'][0]['bytes']+=1
   if change=='source':p['producer_only_diff_seed_namespace']=False
   with self.assertRaises(ValueError):c.select(p,self.classes,self.previous,0)
 def test_preflight_selected_metadata_only(self):
  q,r,d=c.select(self.plan,self.classes,self.previous,0)
  class MetaOnly(c.h.Files):
   def read(self,name,*args):
    if name.startswith('gen17-night/shard-')and not name.endswith(('REPORT.json','.stderr')):raise AssertionError('raw history opened')
    return super().read(name,*args)
  f=MetaOnly(P.cwd(),lambda:None)
  x=c.preflight(f,self.plan,r,d,q);f.close();self.assertEqual(len(x),4)
if __name__=='__main__':unittest.main()
