import sys
from pathlib import Path
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
from n4_spsa_step import arms,updated

class SPSA(unittest.TestCase):
    def test_bounds_and_direction(self):
        p=[{"name":"x","min":1,"max":5,"start":5,"c_end":1,"r_end":.1}]
        plus,minus,delta,steps=arms(p,{"x":5},0,200,42)
        self.assertNotEqual(plus,minus)
        for arm in (plus,minus): self.assertTrue(1<=arm["x"]<=5)
        plan={"pairs":1,"adjudication":"r","theta":{"x":3},"steps":steps,"delta":delta,
              "parameters":p,"iteration":0,"campaign":{}}
        rec={"idx":0,"game_points":[1,1],"penta":4,"forfeits":[],"adjudication":"r"}
        result=updated(plan,[rec])
        self.assertGreater((result["theta"]["x"]-3)*delta["x"],0)
        rec["forfeits"]=["baseline"]
        with self.assertRaises(ValueError):updated(plan,[rec])
    def test_incomplete(self):
        with self.assertRaises(ValueError):updated({"pairs":2},[])
if __name__=="__main__":unittest.main()
