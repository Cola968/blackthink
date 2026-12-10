from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
from nnue_rescore import verify_net_load, teacher_net

class NetLoad(unittest.TestCase):
    def test_explicit_ack(self):
        for text, accepted in [
            ("info string EvalFile loaded: hidden 256\nreadyok\n",True),
            ("info string EvalFile loaded: hidden 2560\nreadyok\n",False),
            ("info string EvalFile rejected, using classical evaluation\nreadyok\n",False),
            ("readyok\n",False)]:
            with patch("nnue_rescore.subprocess.run",return_value=subprocess.CompletedProcess([],0,text,"")):
                if accepted: verify_net_load("engine",Path("net"),True)
                else:
                    with self.assertRaises(ValueError): verify_net_load("engine",Path("net"),True)
    def test_required_net(self):
        from types import SimpleNamespace
        with self.assertRaisesRegex(ValueError,"requires|needs"):
            teacher_net(SimpleNamespace(require_n4=True))
if __name__=="__main__":
    unittest.main()
