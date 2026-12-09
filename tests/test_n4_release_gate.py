import copy
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

p=Path(__file__).with_name("n4_release_gate.py")
if not p.exists():
    p=Path(__file__).resolve().parents[1]/"tools"/"n4_release_gate.py"
spec=importlib.util.spec_from_file_location("gate",p)
gate=importlib.util.module_from_spec(spec)
spec.loader.exec_module(gate)

class ReleaseGateTests(unittest.TestCase):
    def manifest(self):
        return {"source_config":{"seed":123},"games":[{"index":0,"sha256":"abc"}],
                "export":{"exporter_sha256":"a","seed":0},"filters":{"duplicate":5},
                "files":[{"file":"train-000.jsonl","rows":20,"sha256":"foo"}]}

    def test_only_exporter_provenance_may_differ(self):
        a=self.manifest()
        b=copy.deepcopy(a)
        b["export"]["exporter_sha256"]="b"
        self.assertEqual(gate.compare_manifests(a,b),20)

    def test_filters_shards_source_split_must_match(self):
        a=self.manifest()
        for key in ("source_config","games","filters","files","export"):
            with self.subTest(key=key):
                b=copy.deepcopy(a)
                if key=="export":
                    b[key]["seed"]=1
                else:
                    b[key]=None
                with self.assertRaises(ValueError):
                    gate.compare_manifests(a,b)

    def test_bind_prevents_mixing_runs(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            gate.bind(root,{"hash":"old"})
            gate.bind(root,{"hash":"old"})
            with self.assertRaises(ValueError):
                gate.bind(root,{"hash":"new"})
            self.assertEqual(gate.read(root/"inputs.json"),{"hash":"old"})

    def test_exclusive_lock_auto_release(self):
        with tempfile.TemporaryDirectory() as d:
            lock=Path(d)/"lock"
            with gate.exclusive_lock(lock):
                with self.assertRaises(OSError):
                    with gate.exclusive_lock(lock):
                        self.fail("double owner")
            with gate.exclusive_lock(lock):
                self.assertTrue(lock.exists())

    def test_atomic_report_replace(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"result.json"
            gate.write(p,{"gate":"RUNNING"})
            gate.write(p,{"gate":"PASS"})
            self.assertEqual(json.loads(p.read_text()),{"gate":"PASS"})
            self.assertFalse((Path(d)/"result.json.tmp").exists())

if __name__=="__main__":
    unittest.main()
