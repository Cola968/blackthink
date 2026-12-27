#!/usr/bin/env python3
"""Small, dependency-free fake-UCI regression; no engine games."""
import sys
import time
import unittest
from pathlib import Path

if len(sys.argv) > 1 and sys.argv[1] == "--fake":
    mode = sys.argv[2]
    for line in sys.stdin:
        line = line.strip()
        def say(text):
            print(text, flush=True)
        if line == "uci":
            for name in ("EvalFile", "Threads", "Hash", "HistPrune", "HistPruneSafe"):
                say(f"option name {name} type string default arbitrary")
            say("uciok")
        elif line.startswith("setoption name EvalFile"):
            if mode == "reject":
                say("info string EvalFile rejected, using classical evaluation: bad")
            elif mode != "silent":
                say("info string EvalFile loaded: hidden 512")
        elif line == "isready":
            say("readyok")
        elif line.startswith("go nodes "):
            if mode == "hang":
                time.sleep(10)
            elif mode == "eof":
                sys.exit(0)
            else:
                time.sleep(.04)
                if mode != "noinfo":
                    say("info depth 5 score cp 17 nodes 500 pv e2e4")
                say("bestmove e2e4")
        elif line == "quit":
            sys.exit(0)
    sys.exit(1)

from test_default_off_options import run, FENS

class ProtocolTest(unittest.TestCase):
    def call(self, mode, opts=(), timeout=2):
        return run([sys.executable, str(Path(__file__).resolve()), "--fake", mode],
                   "fake.bnn", FENS[0], 500, opts, timeout)

    def test_wait_for_completed_search(self):
        self.assertEqual(self.call("ok"), ("e2e4", ["cp", "17"], "500"))

    def test_reject_network(self):
        with self.assertRaisesRegex(RuntimeError, "network not loaded"):
            self.call("reject")

    def test_silent_fallback(self):
        with self.assertRaisesRegex(RuntimeError, "acknowledgement"):
            self.call("silent")

    def test_unknown_option(self):
        with self.assertRaisesRegex(RuntimeError, "does not advertise"):
            self.call("ok", ["Imaginary=1"])

    def test_missing_info(self):
        with self.assertRaisesRegex(RuntimeError, "without completed"):
            self.call("noinfo")

    def test_eof(self):
        with self.assertRaisesRegex(RuntimeError, "exited before"):
            self.call("eof")

    def test_timeout(self):
        with self.assertRaises(TimeoutError):
            self.call("hang", timeout=.25)

if __name__ == "__main__":
    unittest.main()
