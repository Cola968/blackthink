import importlib.util
import tempfile
import unittest
from pathlib import Path

spec=importlib.util.spec_from_file_location("evolution",Path(__file__).resolve().parents[1]/"tools/evolution.py")
e=importlib.util.module_from_spec(spec)
spec.loader.exec_module(e)
prop_spec=importlib.util.spec_from_file_location("propose_lmr",Path(__file__).resolve().parents[1]/"tools/evolution_propose_lmr.py")
prop=importlib.util.module_from_spec(prop_spec)
prop_spec.loader.exec_module(prop)

PASS="final: pairs  100 games  200  W/D/L 108/60/32  penta [2, 8, 28, 36, 26]  Elo +139.0 [+101.0, +180.4]  LLR +8.22 (-2.94, 2.94)  forfeits c/b 0/0\nverdict: H1 accepted (PASS)   wall time 554 s\n"

class Tests(unittest.TestCase):
    def test_pass(self):
        r=e.parse_match(PASS,100)
        self.assertEqual(r["elo"],139.0)
        self.assertTrue(e.gate(r))
    def test_one_pair_ci_is_unknown(self):
        text="final: pairs 1 games 2 W/D/L 1/1/0 penta [0, 0, 0, 1, 0] Elo +190.8 [+nan, +nan] LLR +0.00 (-2.94, 2.94) forfeits c/b 0/0\nverdict: INCONCLUSIVE   wall time 11 s\n"
        r=e.parse_match(text,1)
        self.assertIsNone(r["lower"])
        self.assertFalse(e.gate(r))
    def test_proposal_exact_edit(self):
        s="std::log(double(m)) / 2.25; unrelated=2.25;"
        changed,old,new=prop.patch_lmr(s,2.35)
        self.assertEqual(changed,"std::log(double(m)) / 2.35; unrelated=2.25;")
        self.assertEqual((old,new),("2.25","2.35"))
        for value in [2.25,0,6,float("nan")]:
            with self.assertRaises(ValueError): prop.patch_lmr(s,value)
        with self.assertRaises(ValueError): prop.patch_lmr(s+s,2.35)
    def test_forfeit_reject(self):
        self.assertFalse(e.gate(e.parse_match(PASS.replace("forfeits c/b 0/0","forfeits c/b 1/0"),100)))
    def test_uncertain_reject(self):
        self.assertFalse(e.gate(e.parse_match(PASS.replace("+101.0","-0.1"),100)))
    def test_incomplete_reject(self):
        with self.assertRaises(ValueError): e.parse_match(PASS,101)
        with self.assertRaises(ValueError): e.parse_match(PASS.replace("final: ","pairs "),100)
    def test_inconsistent_reject(self):
        with self.assertRaises(ValueError): e.parse_match(PASS.replace("108/60/32","109/59/32"),100)
    def test_plan_gates(self):
        with tempfile.TemporaryDirectory() as folder:
            p=Path(folder)
            for f in ("baseline","candidate"): (p/f).write_text(f)
            (p/"a").write_text("e2e4\n")
            (p/"b").write_text("d2d4\n")
            plan={"baseline":"baseline","candidates":[{"id":"x","kind":"search","hypothesis":"test","binary":"candidate"}],
                  "screen":{"pairs":1,"tc":"1+0.05","openings":"a"},"confirm":{"pairs":1,"tc":"2+0.05","openings":"b"}}
            self.assertEqual(len(e.validate(plan,p,True)),1)
            with self.assertRaises(ValueError): e.validate(plan,p,False)
            plan["confirm"]["openings"]="a"
            with self.assertRaises(ValueError): e.validate(plan,p,True)

if __name__=="__main__": unittest.main()
