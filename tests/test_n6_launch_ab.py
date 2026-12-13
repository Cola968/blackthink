import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
from n6_launch_ab import commands

class LaunchTests(unittest.TestCase):
    def test_exact_fair_training_pair(self):
        plan=commands(Path("pure"),Path("WDL15.pt"),Path("n6.exe"),Path("runs"))
        self.assertEqual(len(plan),5)
        a,b=plan[1:3]
        for flag,expected in (("--epochs","2"),("--batch","8192"),("--seed","6"),
                              ("--wdl-lambda","0"),("--device","cuda"),("--pack","pure")):
            self.assertEqual(a[a.index(flag)+1],expected)
            self.assertEqual(b[b.index(flag)+1],expected)
        self.assertEqual(a[a.index("--hidden")+1],"256")
        self.assertEqual(b[b.index("--hidden")+1],"512")
        self.assertEqual(a[a.index("--init-checkpoint")+1],"WDL15.pt")
        self.assertEqual(b[b.index("--init-checkpoint")+1],str(Path("runs/WDL15-H512-init.pt")))
        self.assertTrue(all("--checkpoint" in cmd for cmd in plan[3:]))

if __name__=="__main__": unittest.main()
