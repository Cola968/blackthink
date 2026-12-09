import json
import tempfile
import unittest
from pathlib import Path
from n4_profile_stats import profile

class TestProfile(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.run = Path(self.temp.name)
        (self.run/"stats").mkdir()
        (self.run/"config.json").write_text(json.dumps({"nodes":4000,"fast_nodes":400,"sample_every":3}))
    def tearDown(self):
        self.temp.cleanup()
    def write(self, idx, **kw):
        base=dict(index=idx,generator="native",game_seconds=2.0,seconds_sampled=1.2,seconds_fast=.3,
                  nodes_sampled=4000,nodes_fast=400,searches_sampled=1,searches_fast=1,samples=1,plies=10)
        base.update(kw)
        (self.run/"stats"/f"{idx:09d}.json").write_text(json.dumps(base))
    def test_share(self):
        self.write(0)
        self.write(1)
        p=profile(self.run,0,2,2,workers=8,games_per_min=120)
        self.assertAlmostEqual(p["native_search_share"],.75)
        self.assertAlmostEqual(p["capacity_model"]["unaccounted_worker_seconds_estimate"],2.0)
    def test_excludes(self):
        self.write(0)
        self.write(1,generator="python")
        self.write(2,seconds_sampled=3)
        p=profile(self.run,0,4,4)
        self.assertEqual(p["native_games"],1)
        self.assertEqual(p["excluded"],dict(missing=1,fallback=1,invalid=1))
    def test_empty(self):
        self.assertEqual(profile(self.run,0,1,1)["native_games"],0)
    def test_bound(self):
        with self.assertRaises(ValueError): profile(self.run,0,100000,10001)
    def test_determinism(self):
        for i in range(10): self.write(i,game_seconds=2+i)
        self.assertEqual(profile(self.run,0,10,5),profile(self.run,0,10,5))
    def test_invalid_rate(self):
        with self.assertRaises(ValueError): profile(self.run,0,1,1,workers=8,games_per_min=float("nan"))

if __name__=="__main__":
    unittest.main()
