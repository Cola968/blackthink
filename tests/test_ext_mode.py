import json, sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import n6_gen2_auto as a

class Stub:
    def __init__(s, d): s.A = Path(d)

class ExtMode(unittest.TestCase):
    def test_modes(self):
        with tempfile.TemporaryDirectory() as d:
            s = Stub(d); f = Path(d) / 'ext_calibration.json'; cls = a.Auto
            self.assertEqual(cls.ext_mode(s), 'auto')               # no file: unchanged default
            f.write_text(json.dumps({'external_calibration': 'off'})); self.assertEqual(cls.ext_mode(s), 'off')
            f.write_text(json.dumps({'external_calibration': 'OFF'})); self.assertEqual(cls.ext_mode(s), 'off')
            f.write_text(json.dumps({'external_calibration': 'bogus'})); self.assertEqual(cls.ext_mode(s), 'auto')
            f.write_text('{broken'); self.assertEqual(cls.ext_mode(s), 'auto')
if __name__ == '__main__': unittest.main()
