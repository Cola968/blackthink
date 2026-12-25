import sys,unittest,tempfile,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent));import e094_paired_panels as e
class T(unittest.TestCase):
 def inputs(self):
  c=[];s=[]
  for panel in e.PANELS:
   for i in range(e.CANDIDATES):
    n=len(c);c.append(dict(id=n,panel=panel,suffix_keys=[str(n*3+j)for j in range(3)]));s.append(dict(id=n,actual_nodes=e.SCOUT,depth=5,score=0))
  return c,s
 def test_order_and_disjoint(self):
  c,s=self.inputs();z,r=e.choose(c,s);self.assertEqual(len(z),256);self.assertEqual(len({k for q in z for k in q['suffix_keys']}),768);self.assertEqual([q['pair']for q in z[:64]],list(range(64)))
 def test_no_fallback(self):
  c,s=self.inputs()
  for q in s[:e.CANDIDATES]:q['score']=101
  with self.assertRaises(ValueError):e.choose(c,s)
 def test_nonexact_no_selection(self):
  c,s=self.inputs();s[0]['actual_nodes']=e.SCOUT-1;z,_=e.choose(c,s);self.assertEqual(z[0]['id'],1)
 def test_gate_requires_both(self):
  with tempfile.TemporaryDirectory()as d:
   p=Path(d)/'gate';r=dict(overall_pass=True,dev_rows=716,dev_games=716,plan_sha256='x',contrasts={k:dict(gate=True,pooled_game_cluster_95ci=[-3,-1],seed_results=[dict(seed=j,gate=True)for j in (79,83)])for k in ('matched20k','original_Gen13')});p.write_text(json.dumps(r));e.check_dev(p,e.l.sha(p),'x');r['contrasts']['original_Gen13']['seed_results'][1]['gate']=False;p.write_text(json.dumps(r))
   with self.assertRaises(ValueError):e.check_dev(p,e.l.sha(p),'x')
if __name__=='__main__':unittest.main()
