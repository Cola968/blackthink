import unittest
from k1_measurement import plan,validate_plan,expected_games,evaluate,parse_games

class K1Test(unittest.TestCase):
    def setUp(self):
        self.ids=[f"id{i}" for i in range(250)]
        self.cells=plan(self.ids,12)
        self.records=[dict(opening_id=o,opponent=e,subject=s,color=c,points=.5,termination="normal") for o,e,s,c in sorted(expected_games(self.cells))]
    def test_exact_balance_determinism(self):
        self.assertEqual(len(validate_plan(self.cells)),250)
        self.assertEqual(self.cells,plan(self.ids[::-1],12))
        self.assertEqual(len(self.records),4000)
        self.assertNotEqual(self.cells,plan(self.ids,13))
    def test_duplicate_opening(self):
        with self.assertRaises(ValueError):plan(self.ids[:-1]+[self.ids[0]],12)
    def test_partial_or_duplicate_game(self):
        for r in (self.records[:-1],self.records+[self.records[0]]):
            with self.assertRaises(ValueError):parse_games(self.cells,r)
    def test_equal_subjects_delta_zero(self):
        r=evaluate(self.cells,self.records,bootstrap=20)
        self.assertAlmostEqual(r["metrics"]["delta_gap"]["estimate"],0)
        self.assertAlmostEqual(r["metrics"]["delta_gap"]["lo"],0)
        self.assertEqual(r["games"],4000)
    def test_forfeit_counted(self):
        self.records[0].update(points=0,termination="subject_forfeit")
        r=parse_games(self.cells,self.records)
        self.assertIn((0.,"subject_forfeit"),r.values())
        self.records[0]["points"]=1
        with self.assertRaises(ValueError):parse_games(self.cells,self.records)
    def test_invalid_plan(self):
        with self.assertRaises(ValueError):validate_plan(self.cells[:-1]+[self.cells[0]])
if __name__=="__main__":unittest.main()
