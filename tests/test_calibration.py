#!/usr/bin/env python3
import copy
import pathlib
import sys
import tempfile
import unittest
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/"tools"))
import calibrate
from gauntlet import atomic

class Calibration(unittest.TestCase):
    def setUp(self):
        self.refs = [dict(id=f"r{i}",rating=2000,error=20,games=1000,list="Blitz",
            list_date="2026-12-05",source_url="https://computerchess.org.uk/404/",
            engine_version="test",commit="test",licence="MIT",binary_sha256=f"sha{i}",
            rating_source_verified=True) for i in range(5)]
        self.manifest=dict(versions={"v":{}},pairs=10,tc="10+0.1",opponents=[
            dict(id=r["id"],sha256=r["binary_sha256"]) for r in self.refs])
        self.records=[dict(version="v",opponent=r["id"],pair=i,opening=f"test-{i}",
           blackthink_white=white,result="1/2-1/2",blackthink_points=.5,
           tc="10+0.1",forfeit=None) for r in self.refs for i in range(10) for white in (True,False)]
    def test_equal_rating(self):
        groups,_=calibrate.prepare(self.records,self.refs,self.manifest)
        self.assertAlmostEqual(calibrate.estimate(groups["v"],{r["id"]:r["rating"] for r in self.refs}),2000)
    def test_incomplete_pair(self):
        with self.assertRaisesRegex(ValueError,"incomplete pair"):
            calibrate.prepare(self.records[:-1],self.refs,self.manifest)
    def test_duplicate(self):
        with self.assertRaisesRegex(ValueError,"duplicate color"):
            calibrate.prepare(self.records+[self.records[0]],self.refs,self.manifest)
    def test_bad_hash(self):
        refs=copy.deepcopy(self.refs);refs[0]["binary_sha256"]="fake"
        with self.assertRaisesRegex(ValueError,"SHA mismatch"):
            calibrate.prepare(self.records,refs,self.manifest)
    def test_extreme(self):
        rec=copy.deepcopy(self.records)
        for g in rec:
            if g["opponent"]=="r0":
                g["blackthink_points"]=1
                g["result"]="1-0" if g["blackthink_white"] else "0-1"
        with self.assertRaisesRegex(ValueError,"informative opponents"):
            calibrate.prepare(rec,self.refs,self.manifest)
    def test_atomic(self):
        with tempfile.TemporaryDirectory() as d:
            p=pathlib.Path(d)/"sample.json"
            atomic(p,"1");atomic(p,"2")
            self.assertEqual(p.read_text(),"2")
            self.assertEqual(list(pathlib.Path(d).iterdir()),[p])
    def test_absolute_extremes(self):
        self.assertEqual(calibrate.solve([0],[2000],[10]),float("-inf"))
        self.assertEqual(calibrate.solve([10],[2000],[10]),float("inf"))

if __name__=="__main__": unittest.main()
