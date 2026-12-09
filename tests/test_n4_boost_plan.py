import ast,hashlib,json,pathlib,sys,tempfile,unittest
import numpy as np
ROOT=pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"tools"))
from n4_boost_plan import gate,recipes,write_frozen,opening_keys
class PlanTests(unittest.TestCase):
 def fixture(self,root):
    p=root/"pack";p.mkdir()
    files=[]
    for split in ("train","validation"):
        x=bytearray(64);x[26]=0;x[58]=2
        f=p/(split+".btd");f.write_bytes(x)
        files.append(dict(file=f.name,split=split,sha256=hashlib.sha256(x).hexdigest(),rows=2))
    m=dict(schema=1,format="BTDATA1",record_bytes=32,label_source="own",teacher_manifest_sha256=None,rows={"train":2,"validation":2},files=files)
    mf=p/"manifest.json";mf.write_text(json.dumps(m))
    marker=root/"campaign-complete.json";marker.write_text("{}")
    (root/"dataqc.md").write_text("all gates pass: **True**")
    q=root/"quality.json";q.write_text(json.dumps(dict(qc_passed=True,d1_d6="reused from passing production report",campaign_complete_sha256=hashlib.sha256(marker.read_bytes()).hexdigest(),threshold_positions=4,actual_packed_positions=4,pack_manifest_sha256=hashlib.sha256(mf.read_bytes()).hexdigest())))
    return p,q
 def test_count_gate(self):
    with tempfile.TemporaryDirectory() as d:
      p,q=self.fixture(pathlib.Path(d))
      with self.assertRaises(ValueError):gate(p,q)
      self.assertEqual(gate(p,q,4)["splits"]["train"]["known_fraction"],1)
      obj=json.loads(q.read_text());obj["qc_passed"]=False;q.write_text(json.dumps(obj))
      with self.assertRaises(ValueError):gate(p,q,4)
 def test_tampered_shard(self):
    with tempfile.TemporaryDirectory() as d:
      p,q=self.fixture(pathlib.Path(d));f=p/"train.btd";f.write_bytes(bytes(64))
      with self.assertRaises(ValueError):gate(p,q,4)
 def test_one_factor(self):
    for stage,keys in (("features",{"factorize","activation"}),("wdl",{"wdl_lambda"}),("seeds",{"seed"})):
      r=recipes(stage,40,16384);control=r["A2-mat-h256-scratch"]
      for name,other in r.items():
        self.assertLessEqual({k for k in control if control[k]!=other[k]},keys)
    self.assertEqual(recipes("core",40,16384)["A2-widen"]["wdl_lambda"],0)
    with self.assertRaises(ValueError):recipes("wdl",40,16384,known=False)
 def test_frozen_plan(self):
    with tempfile.TemporaryDirectory() as d:
      p=pathlib.Path(d)/"plan.json";write_frozen(p,{"a":1});write_frozen(p,{"a":1})
      with self.assertRaises(ValueError):write_frozen(p,{"a":2})
 def test_opening_transpositions(self):
    with tempfile.TemporaryDirectory() as d:
      p=pathlib.Path(d)/"o";p.write_text("g1f3 g8f6 b1c3 b8c6\nb1c3 b8c6 g1f3 g8f6\n")
      with self.assertRaises(ValueError):opening_keys(p)
 def test_actual_loader(self):
    # Execute just actual load_split AST; this environment has NumPy but no PyTorch.
    # This proves loader semantics, not CUDA/NNUE training parity.
    tree=ast.parse((ROOT/"tools/nnue_train.py").read_text())
    fn=next(x for x in tree.body if isinstance(x,ast.FunctionDef) and x.name=="load_split")
    ns=dict(np=np,Path=pathlib.Path,json=json,hashlib=hashlib)
    exec(compile(ast.Module(body=[fn],type_ignores=[]),"<loader>","exec"),ns)
    with tempfile.TemporaryDirectory() as d:
      p,_=self.fixture(pathlib.Path(d));data=ns["load_split"](p,"train")
      self.assertEqual(data.shape,(2,32));self.assertEqual(data.tobytes(),(p/"train.btd").read_bytes())
      (p/"train.btd").write_bytes(bytes(64))
      with self.assertRaises(ValueError):ns["load_split"](p,"train")
if __name__=="__main__":unittest.main()
