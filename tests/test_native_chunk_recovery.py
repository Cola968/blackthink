import pathlib,sys,tempfile,unittest
from unittest.mock import patch
from types import SimpleNamespace
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/"tools"))
import nnue_datagen_native as n
class NativeRecovery(unittest.TestCase):
 def test_failed_chunk_per_index_once(self):
    with tempfile.TemporaryDirectory() as d:
      cfg=dict(nodes=100,hash_mb=1,random_plies=1,max_plies=5,sample_every=1,seed=1)
      def sim(engine,config,i,stats,eval_file=None):
        return {"index":i,"moves":[],"samples":[],"result":"*"}
      with patch.object(n.nd,"verify_teacher_file"),patch.object(n,"opening",return_value=["e2e4"]),patch.object(n.subprocess,"run",return_value=SimpleNamespace(returncode=1,stdout="")),patch.object(n.nd,"simulate",side_effect=sim) as replay,patch.object(n.nd,"validate_game",side_effect=lambda r,c:r):
        done=n._chunk(("engine","native",cfg,[1,2,3],d,None))
      self.assertEqual(replay.call_count,3)
      self.assertEqual([x[0] for x in done],[1,2,3])
 def test_duplicate_native_output_replayed_once(self):
    with tempfile.TemporaryDirectory() as d:
      cfg=dict(nodes=100,hash_mb=1,random_plies=1,max_plies=5,sample_every=1,seed=1)
      def sim(engine,config,i,stats,eval_file=None):
        return {"index":i,"moves":[],"samples":[],"result":"*"}
      with patch.object(n.nd,"verify_teacher_file"),patch.object(n,"opening",return_value=["e2e4"]),patch.object(n.subprocess,"run",return_value=SimpleNamespace(returncode=0,stdout='{"index":1}\n{"index":1}\n')),patch.object(n.nd,"simulate",side_effect=sim) as replay,patch.object(n.nd,"validate_game",side_effect=lambda r,c:r):
        done=n._chunk(("engine","native",cfg,[1,2],d,None))
      self.assertEqual(replay.call_count,2);self.assertEqual(len(done),2)
if __name__=="__main__":unittest.main()
