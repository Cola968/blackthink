import os,tempfile,unittest
from pathlib import Path
from switch_verified_release import sha,validate_manifest,proposed_config,read_config,commit_config,preflight

class Switch(unittest.TestCase):
    def test_hash_and_config_guards(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);e=root/"engine.exe";n=root/"n4.bnn";r=root/"report.json"
            for p in (e,n,r):p.write_text(p.name)
            evidence=dict(engine_sha256=sha(e),net_sha256=sha(n),report_file=str(r),report_sha256=sha(r))
            row={**evidence,"verdict":"H1 accepted (PASS)","forfeits":0}
            m=dict(schema=1,generation="N4",engine_sha256=sha(e),net_sha256=sha(n),
                relative_acceptance={"fixed_nodes":row,"time_control":dict(row)},
                export_gates_pass=True,external_calibration={**evidence,"complete":True},export_report=evidence)
            validate_manifest(m,e,n)
            # Technical N4 admission is independent of the still-running
            # external Elo campaign; an incomplete record cannot claim Elo.
            m["external_calibration"]["complete"]=False
            validate_manifest(m,e,n)
            m["external_calibration"]["rating_elo"]=1800
            with self.assertRaises(ValueError):validate_manifest(m,e,n)
            del m["external_calibration"]["rating_elo"]
            m["external_calibration"]["complete"]=True
            r.write_text("changed")
            with self.assertRaises(ValueError):validate_manifest(m,e,n)
            p=root/"config.yml"
            p.write_text("token: fake-test-value\nengine:\n  dir: old\n  name: old.exe\n  uci_options:\n    evalfile: old.bnn\n    Threads: 1\nchallenge:\n  concurrency: 4\n")
            raw,cfg=read_config(p)
            new=proposed_config(cfg,e,n)
            self.assertEqual(cfg["engine"]["dir"],"old")
            self.assertEqual(new["challenge"],cfg["challenge"])
            self.assertEqual(new["token"],cfg["token"])
            self.assertEqual(new["engine"]["uci_options"],{"Threads":1,"EvalFile":str(n),"EvalMode":"nnue"})
            commit_config(p,raw,new)
            self.assertEqual(read_config(p)[1],new)
            with self.assertRaises(ValueError):commit_config(p,raw,cfg)
    @unittest.skipUnless(os.environ.get("BT_TEST_ENGINE") and os.environ.get("BT_TEST_NET"),"own preflight fixtures required")
    def test_real_uci_smoke_not_n4_admission(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            e=Path(os.environ["BT_TEST_ENGINE"]).resolve();n=Path(os.environ["BT_TEST_NET"]).resolve()
            cfg={"engine":{"dir":str(e.parent),"name":e.name,"uci_options":{"EvalFile":str(n),"EvalMode":"nnue","Threads":1}}}
            preflight(root,cfg,e,n)
            self.assertNotIn("Threads",cfg["engine"]["uci_options"])
            bad={"engine":{"dir":str(e.parent),"name":e.name,"uci_options":{**cfg["engine"]["uci_options"],"UnknownOption":1}}}
            with self.assertRaisesRegex(ValueError,"does not support configured UCI option"):
                preflight(root,bad,e,n)
            with self.assertRaises(ValueError):preflight(root,cfg,e,root/"not-found.bnn")
if __name__=="__main__":unittest.main()
