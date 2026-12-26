import copy,pathlib,unittest
import verify_gen17_cohort as q
class Tests(unittest.TestCase):
 def setUp(self):
  p=pathlib.Path('day25-expansion/agent04-gen17-cohort-proof/GEN17-HOMOGENEOUS-COHORT-PLAN.json');b=p.read_bytes();self.assertEqual(q.sha(b),q.PLAN);self.p=q.e.decode(b)
 def test_exact_metadata_plan(self):
  todo,desc=q.plan_check(self.p);self.assertEqual(len(todo),2);self.assertEqual(sum(x['workers']for x in todo),14)
 def test_plan_negative(self):
  for key,val in [('selected_shards_sha256','0'*64),('raw_body_reads',1),('all_prior_coverage_complete',True)]:
   with self.assertRaises(ValueError):q.plan_check(dict(self.p,**{key:val}))
  p=copy.deepcopy(self.p);p['selected_shards'][0]['seed_start']+=1;p['selected_shards_sha256']=q.sha(q.canon(p['selected_shards']))
  with self.assertRaises(ValueError):q.plan_check(p)
 def test_worker_ref_sorted(self):
  for x in self.p['selected_shards']:
   rr={z['path']:z for z in x['files']};self.assertEqual(q.sha(q.canon([rr[k]for k in sorted(rr)])),x['file_refs_sha256'])
if __name__=='__main__':unittest.main()
