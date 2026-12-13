import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
from n6_judge_cache import JudgeCache, adjudicate

class TestCache(unittest.TestCase):
    def test_differing_choices_and_escalation(self):
        cache=JudgeCache()
        scores={100000:{None:80,"a":60,"b":-50,"c":25},500000:{None:100,"a":90,"b":-150,"c":40}}
        for choices in (["a","b"],["a","c"],["b","c"],["a","b"]):
            direct=lambda n,m:scores[n][m]
            cached=lambda n,m:cache.get("fen",n,m,lambda:direct(n,m))
            self.assertEqual(adjudicate(choices,direct),adjudicate(choices,cached))
        self.assertGreater(cache.hits,cache.misses)
        self.assertEqual(cache.misses,8)
    def test_keys_and_failure(self):
        c=JudgeCache()
        for fen,n,m in [("one",1,"a"),("one",2,"a"),("one",1,None),("two",1,"a")]:
            self.assertEqual(c.get(fen,n,m,lambda:33),33)
        self.assertEqual(c.misses,4)
        with self.assertRaises(RuntimeError):
            c.get("bad",1,None,lambda:(_ for _ in ()).throw(RuntimeError()))
        self.assertEqual(c.get("bad",1,None,lambda:42),42)

if __name__=="__main__":unittest.main()
