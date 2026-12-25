import sys,unittest,copy
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent));import full40k_v3 as t
class T(unittest.TestCase):
 def plan(self):return dict(full={'ordered_ids':['t'+str(i)for i in range(11520)]},common_dev={'ordered_ids':['d'+str(i)for i in range(2893)]},full_epochs=8,seeds=[79,83])
 def test_exact_prior(self):
  p=self.plan();v=set(p['full']['ordered_ids']+p['common_dev']['ordered_ids']);q=t.matched_plan(p,v);self.assertEqual(q['train_count'],11520);self.assertEqual(q['steps'],720);self.assertTrue(q['original_order_and_membership_unchanged'])
 def test_intersection_order_floor(self):
  p=self.plan();v=set(p['full']['ordered_ids']+p['common_dev']['ordered_ids'])-{'t1','d2'};q=t.matched_plan(p,v);self.assertEqual(q['train_count'],11392);self.assertEqual(q['train'][:3],['t0','t2','t3']);self.assertEqual(q['dev_count'],2892);self.assertFalse(q['original_order_and_membership_unchanged']);self.assertEqual(q['exposures'],11392*8)
 def test_insufficient_blocks(self):
  p=self.plan();v={'t'+str(i)for i in range(10000)}|{'d'+str(i)for i in range(2893)};self.assertFalse(t.matched_plan(p,v)['comparison_gate_count_pass'])
if __name__=='__main__':unittest.main()
