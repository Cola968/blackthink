"""Orchestration tests: no production datagen or training."""
import sys, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
import n6_pilot5 as p

class Pilot(unittest.TestCase):
    def test_target(self):
        self.assertIsNone(p.next_target(5_000_000,4_250_000,4_250_000))
        self.assertGreater(p.next_target(5_000_000,3_800_000,4_250_000),5_000_000)
        self.assertEqual(p.next_target(7_999_999,2_000_000,4_250_000),8_000_000)
        with self.assertRaises(ValueError):p.next_target(8_000_000,2_000_000,4_250_000)
    def test_early_replay_failure_stops(self):
        with tempfile.TemporaryDirectory() as t:
            d=Path(t);e=d/'engine';n=d/'net';x=d/'exclude'
            for f in (e,n,x):f.write_bytes(b'fixture')
            argv=['pilot','--engine',str(e),'--net',str(n),'--root',str(d/'raw'),'--out',str(d/'out'),
                  '--exclude-keys',str(x),'--expected-net-sha',p.sha(n),'--expected-engine-sha',p.sha(e),
                  '--exclusive-cpu-confirmed','--owner-approved-datagen']
            with patch.object(sys,'argv',argv),patch.object(p.importlib.util,'find_spec',return_value=True),patch.object(p,'run') as r,patch.object(p,'checked_replay',side_effect=ValueError('bad replay')),patch.object(p,'pack') as pack:
                with self.assertRaisesRegex(ValueError,'bad replay'):p.main()
                self.assertEqual(r.call_count,1);self.assertEqual(r.call_args.args[0].raw_train_target,5000)
                pack.assert_not_called();self.assertFalse((d/'out'/'pilot.lock').exists())
if __name__=='__main__':unittest.main()
