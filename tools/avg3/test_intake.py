#!/usr/bin/env python3
"""Stub tests for the UCI smoke in intake.py (POSIX): silent engine, rejected net, success."""
import os, sys, tempfile, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import intake

STUB = """#!/usr/bin/env python3
import sys, time
mode = %r
for line in sys.stdin:
    cmd = line.split()
    if not cmd: continue
    if cmd[0] == 'quit': break
    if mode == 'silent': continue
    if cmd[0] == 'setoption':
        print('info string EvalFile loaded: hidden 512' if mode == 'ok' else 'info string EvalFile rejected, using classical evaluation: x', flush=True)
    if cmd[0] == 'eval':
        print('info string eval 1 (side to move, %%s)' %% ('NNUE' if mode == 'ok' else 'classical'), flush=True)
    if cmd[0] == 'go': print('bestmove e2e4', flush=True)
"""


class Smoke(unittest.TestCase):
    def run_stub(self, mode, timeout=20):
        with tempfile.TemporaryDirectory() as d:
            engine = Path(d) / 'stub'
            engine.write_text(STUB % mode)
            os.chmod(engine, 0o755)
            return intake.smoke(engine, 'net.bnn', timeout)

    def test_silent(self):
        ok, info = self.run_stub('silent', 2)
        self.assertFalse(ok); self.assertTrue(info['timeout'])

    def test_rejected(self):
        ok, info = self.run_stub('rejected')
        self.assertFalse(ok); self.assertFalse(info['loaded']); self.assertFalse(info['timeout'])

    def test_success(self):
        ok, info = self.run_stub('ok')
        self.assertTrue(ok); self.assertTrue(info['loaded'])


if __name__ == '__main__':
    unittest.main()
