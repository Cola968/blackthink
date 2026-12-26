import unittest,copy
import verify_hardware_prefix as q
class Tests(unittest.TestCase):
 def setUp(self):
  self.x={}
  for w in (1,2,4,8):
   for r in (0,1):
    for i in range(48):
     n=q.directory(w,r)+f'/games/{i:09d}.json'
     self.x[n]=dict(path=n,sha256=q.sha(f'{r}:{i}'.encode()),bytes=8448+(2 if (r,i)==(0,0)else 0))
  # 96*8448 =811008, +2 =811010 per four copies.
 def test_exact_groups(self):
  self.assertEqual(len(q.groups(self.x)),96)
 def test_path_missing_and_alias_drift(self):
  for mode in ('missing','alias','size'):
   x=copy.deepcopy(self.x);n=next(iter(x))
   if mode=='missing':x.pop(n)
   elif mode=='alias':x[n]['sha256']='0'*64
   else:x[n]['bytes']+=1
   with self.assertRaises(ValueError):q.groups(x)
 def test_cross_seed_alias(self):
  x=copy.deepcopy(self.x)
  # Maintain group count and multiplicity but exchange one worker path across two seeds.
  a=q.directory(1,0)+'/games/000000001.json';b=q.directory(1,1)+'/games/000000001.json'
  x[a]['sha256'],x[b]['sha256']=x[b]['sha256'],x[a]['sha256']
  with self.assertRaises(ValueError):q.groups(x)
if __name__=='__main__':unittest.main()
