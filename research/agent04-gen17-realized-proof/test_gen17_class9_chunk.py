import copy,pathlib,unittest
import gen17_class9_chunk as c
P=pathlib.Path
class ScopeTest(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.plan=c.parse(P(c.PLAN_REL).read_bytes());cls.classes=c.parse(P(c.g.CLASS_REL).read_bytes());cls.first=c.parse(P(c.g.PLAN_REL).read_bytes())
 def test_all_ordered_chunks(self):
  rows=[]
  for j in range(1,52):
   q,r,d=c.select(self.plan,self.classes,self.first,j);self.assertEqual(q['index'],j);rows.extend(r)
  self.assertEqual(rows,self.plan['ordered_shards'][4:]);self.assertEqual(len(rows),203)
 def test_negative_partitions(self):
  for j in (0,-1,52,True):
   with self.assertRaises(ValueError):c.select(self.plan,self.classes,self.first,j)
  for change in ('order','gap','first4','scope','bytes'):
   p=copy.deepcopy(self.plan)
   if change=='order':p['ordered_shards'][5],p['ordered_shards'][6]=p['ordered_shards'][6],p['ordered_shards'][5]
   if change=='gap':p['chunks'][2]['start_ordinal']+=1
   if change=='first4':p['ordered_shards'][0]['attempts']+=1
   if change=='scope':p['no_training']=False
   if change=='bytes':p['ordered_shards'][9]['files'][0]['bytes']+=1
   with self.assertRaises(ValueError):c.select(p,self.classes,self.first,1)
 def test_preflight_selected_metadata_only(self):
  q,r,d=c.select(self.plan,self.classes,self.first,1)
  class MetaOnly(c.h.Files):
   def read(self,name,*args):
    if name.startswith('gen17-night/shard-')and not name.endswith(('REPORT.json','.stderr')):raise AssertionError('raw history opened')
    return super().read(name,*args)
  f=MetaOnly(P.cwd(),lambda:None)
  x=c.preflight(f,self.plan,r,d,q);f.close();self.assertEqual(len(x),4)
if __name__=='__main__':unittest.main()
