import json
import math
import sys
import tempfile
import unittest
from argparse import Namespace
from pathlib import Path
from unittest.mock import patch
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
from n6_wdl_policy import resolve_wdl_lambda
from n6_teacher_guard import metrics
import n6_wdl_pilot as pilot

class WDLPolicyTests(unittest.TestCase):
    def test_guarded_default_and_legacy_compatibility(self):
        self.assertEqual(resolve_wdl_lambda(None,True),0.)
        self.assertEqual(resolve_wdl_lambda(None,False),.25)
        self.assertEqual(resolve_wdl_lambda(.25,True),.25)
        self.assertEqual(resolve_wdl_lambda(0,False),0.)
        for invalid in (-.001,1.001,float("inf"),float("nan")):
            with self.assertRaises(ValueError):resolve_wdl_lambda(invalid,True)

    def test_common_metrics_expose_objective_tradeoff(self):
        # Stored search-score +150 cp, game lost. Pure-score candidate fits,
        # counterfactual WDL candidate fits the mixed target instead.
        teacher=[0.,0.]
        labels=[150.,-150.]
        wdl=[0,2]
        p=lambda cp:1/(1+math.exp(-cp/400))
        q=.75*p(150)
        flipped=400*math.log(q/(1-q))
        self.assertLess(flipped,0)
        pure=metrics(labels,teacher,labels,0.,wdl)
        mixed=metrics(labels,teacher,[flipped,-flipped],.25,wdl)
        self.assertAlmostEqual(pure["common_objectives"]["0.0"]["candidate_mse"],0)
        self.assertAlmostEqual(mixed["common_objectives"]["0.25"]["candidate_mse"],0)
        self.assertGreater(mixed["common_objectives"]["0.0"]["candidate_mse"],pure["common_objectives"]["0.0"]["candidate_mse"])
        # common metrics do not depend on selected training objective
        self.assertEqual(pure["common_objectives"],metrics(labels,teacher,labels,.25,wdl)["common_objectives"])
        # Unknown outcome always retains score-only supervision
        unknown=metrics([150],[0],[150],.25,[255])
        self.assertEqual(unknown["common_objectives"]["0.0"],unknown["common_objectives"]["0.25"])

    def test_safe_dry_run_and_same_recipe(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); pack=root/"pack";pack.mkdir()
            files=[]
            for split,rows in [("train",8192),("validation",20)]:
                f=pack/(split+".btd");f.write_bytes(bytes(rows*32))
                files.append(dict(file=f.name,rows=rows,split=split,sha256=pilot.digest(f)))
            manifest=pack/"manifest.json"
            manifest.write_text(json.dumps(dict(format="BTDATA1",record_bytes=32,files=files,rows={"train":8192,"validation":20})))
            teacher=root/"teacher";teacher.write_bytes(b"fixture teacher")
            engine=root/"engine";engine.write_bytes(b"fixture engine")
            receipt=root/"review.json"
            qc=root/"qc.json";qc.write_text('{"synthetic_fixture":true}')
            receipt.write_text(json.dumps(dict(pack_manifest_sha256=pilot.digest(manifest),source_kind="independent_human_games",
                     game_split_verified=True,holdout_exact_and_mirror_excluded=True,source_game_independence_verified=True,
                     label_qc_passed=True,source="synthetic test only",license="synthetic test",reviewer="test",qc_report_sha256=pilot.digest(qc))))
            args=Namespace(teacher=teacher,pack=pack,engine=engine,out=root/"new",human_receipt=receipt,human_qc_report=qc,historical_selfplay_diagnostic=False)
            with patch.object(pilot,"TEACHER_SHA",pilot.digest(teacher)):
                p=pilot.plan(args)
                self.assertEqual(p["steps_per_arm"],1)
                self.assertFalse(args.out.exists())
                a,b=(r["train"] for r in p["arms"])
                def norm(cmd):
                    out=list(cmd);out[out.index("--out")+1]="RUN";out[out.index("--wdl-lambda")+1]="LAMBDA";return out
                self.assertEqual(norm(a),norm(b))
                self.assertEqual(a[a.index("--wdl-lambda")+1],"0.0")
                self.assertEqual(b[b.index("--wdl-lambda")+1],"0.25")
                args.batch=2048
                short=pilot.plan(args)
                self.assertEqual(short["steps_per_arm"],4)
                self.assertEqual(short["batch"],2048)
                for arm in short["arms"]:
                    cmd=arm["train"]
                    self.assertEqual(cmd[cmd.index("--batch")+1],"2048")
                args.human_receipt=None
                with self.assertRaises(ValueError):pilot.plan(args)
                args.human_receipt=receipt
                qc.write_text("changed")
                with self.assertRaises(ValueError):pilot.plan(args)
                qc.write_text('{"synthetic_fixture":true}')
                (pack/"train.btd").write_bytes(b"corrupt")
                with self.assertRaises(ValueError):pilot.plan(args)

    def test_explicit_historical_exception_and_config_match(self):
        with self.assertRaises(ValueError):pilot.check_source(pilot.HISTORICAL_PACK_SHA,None,False)
        self.assertEqual(pilot.check_source(pilot.HISTORICAL_PACK_SHA,None,True)["source_kind"],"historical_selfplay_diagnostic")
        with self.assertRaises(ValueError):pilot.check_source("other",None,True)
        a={"lambda":0.0,"teacher_bnn_sha256":"a","pack_manifest_sha256":"b","batch":8192}
        b={**a,"lambda":.25}
        p={"teacher_sha256":"a","pack_manifest_sha256":"b"}
        pilot.assert_equal_recipe(a,b,p)
        with self.assertRaises(RuntimeError):pilot.assert_equal_recipe(a,{**b,"batch":4096},p)

if __name__=="__main__":unittest.main()
