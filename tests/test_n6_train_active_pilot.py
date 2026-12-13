import argparse,json,sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
import n6_train_active_pilot as tr

class ActiveLauncher(unittest.TestCase):
    def test_pins_and_recipe(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);ready=p/"ready.json";teacher=p/"teacher.bnn";engine=p/"engine.exe"
            teacher.write_bytes(b"teacher");engine.write_bytes(b"engine")
            rows=dict(train=5000000,validation=500000)
            ready.write_text(json.dumps(dict(status="data-ready",release_approved=False,mixed_pack=str(p/"pack"),mixed_manifest_sha256="pin",rows=rows)))
            m=dict(rows=rows,train_source_rows=dict(broad=4250000,targeted=750000),confirmed_same_teacher_configuration=True,teacher_net_sha256=tr.sha(teacher))
            a=argparse.Namespace(ready=ready,teacher=teacher,engine=engine,teacher_sha=tr.sha(teacher),engine_sha=tr.sha(engine),
                out=p/"out",hidden=512,epochs=3,lr=3e-5,wdl=0.,seed=6,resident=True,fresh_wdl_confirmed=False)
            with patch.object(tr,"load_pack",return_value=(m,"pin")),patch.object(tr,"read_bnn",return_value=(None,(2,2,6144,256,1))):
                pack,scheme,pin=tr.validate(a)
                cmd=tr.commands(a,pack,scheme)
                self.assertIn("--resident-chunk-shuffle",cmd[0]);self.assertEqual(cmd[0][cmd[0].index("--hidden")+1],"512")
                self.assertFalse(a.out.exists())
                a.wdl=.15
                with self.assertRaises(ValueError):tr.validate(a)
                a.fresh_wdl_confirmed=True
                tr.validate(a)
                a.teacher_sha="wrong"
                with self.assertRaises(ValueError):tr.validate(a)
if __name__=="__main__":unittest.main()
