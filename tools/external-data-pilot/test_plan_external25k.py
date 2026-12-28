import unittest
from plan_external25k import allocate,tier,cpband
class Test(unittest.TestCase):
 def test_quota(self):
  self.assertEqual(allocate({'a':3,'b':7},5),{'a':2,'b':3})
  self.assertEqual(allocate({'a':1,'b':1,'c':1},2),{'a':1,'b':1,'c':0})
 def test_excess(self):
  with self.assertRaises(AssertionError):allocate({'a':1},2)
 def test_tier(self):
  self.assertEqual(tier('overnight_deep_without_comparable_second'),'deep_only')
  self.assertEqual(tier('conservative_continuation'),'conservative')
  self.assertEqual(tier('overnight_stable_score_different_quiet_moves'),'alternate_quiet')
  self.assertIsNone(tier('unknown'))
 def test_cp(self):
  self.assertEqual([cpband(x) for x in (0,-1,50,100,-200,400)],['0','1-49','50-99','100-199','200-399','400+'])
if __name__=='__main__':unittest.main()
