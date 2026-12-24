import json,pathlib,sys,tempfile,unittest
from unittest.mock import patch
ROOT=pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"tools"))
from n4_night_train import freeze,verify_inputs,main
class NightTests(unittest.TestCase):
 def test_frozen_recipe(self):
    with tempfile.TemporaryDirectory() as d:
      root=pathlib.Path(d);pack=root/"pack";pack.mkdir();(pack/"manifest.json").write_text("{}")
      for path in ("quality","engine","n3","campaign-complete.json","dataqc.md"):
        (root/path).write_text(path)
      out=root/"output";coverage={"manifest_sha256":"test","splits":{"train":{"rows":22500000},"validation":{"rows":2500000}}}
      with patch("n4_night_train.gate",return_value=coverage):
        plan=freeze(pack,root/"quality",root/"engine",root/"n3",out,40,16384)
        verify_inputs(plan)
        self.assertEqual(plan["verified_rows"],25000000)
        self.assertEqual(plan["recipe"]["hidden"],256)
        self.assertEqual(plan["recipe"]["bucket_scheme"],1)
        self.assertEqual(plan["recipe"]["wdl_lambda"],0)
        self.assertTrue(plan["recipe"]["qat"])
        with self.assertRaises(ValueError):freeze(pack,root/"quality",root/"engine",root/"n3",out,5,16384)
        (root/"engine").write_text("changed")
        with self.assertRaises(ValueError):verify_inputs(plan)
 def test_gpu_requires_exclusive_window(self):
    with patch.object(sys,"argv",["night","--pack","p","--quality-report","q","--engine","e","--n3-net","n","--out","o","--execute"]):
      with self.assertRaises(SystemExit):main()
if __name__=="__main__":unittest.main()
