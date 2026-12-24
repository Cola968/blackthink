import ast,hashlib,json,pathlib,sys,tempfile,unittest
import numpy as np
from unittest.mock import patch
ROOT=pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"tools"))
from n4_boost_plan import gate,recipes,write_frozen,opening_keys,main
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
 def test_pilot_separation(self):
    with tempfile.TemporaryDirectory() as d:
      root=pathlib.Path(d);p,q=self.fixture(root)
      gates={f"D{i}_fixture":True for i in range(1,7)}
      qc=root/"dataqc.json";qc.write_text(json.dumps(dict(gates=gates,all_gates_pass=True)))
      sanity=root/"sanity.json";sanity.write_text("{}")
      obj=json.loads(q.read_text());obj.update(d1_d6=gates,dataqc_sha256=hashlib.sha256(qc.read_bytes()).hexdigest(),sanity_sha256=hashlib.sha256(sanity.read_bytes()).hexdigest())
      q.write_text(json.dumps(obj))
      with patch("n4_boost_plan.PILOT",4):
        self.assertEqual(gate(p,q,4,purpose="pilot")["splits"]["train"]["rows"],2)
        with self.assertRaises(ValueError):gate(p,q,4)
        sanity.write_text("changed")
        with self.assertRaises(ValueError):gate(p,q,4,purpose="pilot")
 def test_planner_node_and_clock_same_engine(self):
    with tempfile.TemporaryDirectory() as d:
      root=pathlib.Path(d);p,q=self.fixture(root)
      names=("engine","v11-engine","n3-net","n3-checkpoint","screen-openings","confirm-openings")
      args=["plan","--pack",str(p),"--quality-report",str(q),"--out",str(root/"out"),"--max-pairs","40"]
      for name in names:
        f=root/name;f.write_text(name);args+=["--"+name,str(f)]
      with patch("n4_boost_plan.TARGET",4),patch("n4_boost_plan.opening_keys",side_effect=[set(range(40)),set(range(40,80))]),patch("n4_boost_plan.engine_preflight",return_value=True),patch.object(sys,"argv",args):
        main()
      plan=json.loads((root/"out/core/plan.json").read_text())
      for match in plan["strength_steps"]:
        c=match["argv"];self.assertEqual(c[c.index("--candidate")+1],c[c.index("--baseline")+1])
      self.assertEqual(len(plan["strength_steps"]),2*len(plan["nps_steps"]))
      c=plan["bridge"]["match"];self.assertNotEqual(c[c.index("--candidate")+1],c[c.index("--baseline")+1])
 def test_pilot_wdl_fallback(self):
    self.assertEqual(len(recipes("pilot",3,16384,known=False)),3)
    self.assertEqual(len(recipes("pilot",3,16384,known=True)),5)
    self.assertEqual(recipes("pilot",3,16384)["A2-h256-mat-wdl25"]["wdl_lambda"],.25)
    chosen=recipes("selected",40,16384,winner="A2-h256-mat-wdl25")
    self.assertEqual(list(chosen),["A2-h256-mat-wdl25"])
    self.assertEqual(chosen["A2-h256-mat-wdl25"]["epochs"],40)
    with self.assertRaises(ValueError):recipes("selected",40,16384,known=False,winner="A2-h256-mat-wdl25")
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
