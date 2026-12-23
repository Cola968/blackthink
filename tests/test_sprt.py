#!/usr/bin/env python3
"""Tests for tools/sprt.py: sequential decision, restart safety, no double counting.

  python3 tests/test_sprt.py            # unit tests
  BT_ENGINE=/path/to/blackthink python3 tests/test_sprt.py   # + kill/resume integration test
"""
import json
import os
import random
import re
import signal
import subprocess
import sys
import tempfile
import time
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import sprt  # noqa: E402

M1 = json.load(open(os.path.join(ROOT, "tests", "data", "m1_penta_by_idx.json")))  # real run, 161 pairs


def classic_llr(penta_list, elo0, elo1):
    st = sprt.Stats(elo0, elo1, 0.05, 0.05)
    for p in penta_list:
        st.penta[p] += 1
    return st.llr(), st


def reference_decision(penta_list, elo0, elo1, min_pairs=10):
    """Brute force: LLR of every prefix from scratch, first crossing wins."""
    for n in range(min_pairs, len(penta_list) + 1):
        l, st = classic_llr(penta_list[:n], elo0, elo1)
        if l >= st.upper:
            return "H1 accepted (PASS)", n
        if l <= st.lower:
            return "H0 accepted (FAIL)", n
    return "INCONCLUSIVE", None


class SequentialDecision(unittest.TestCase):
    def test_m1_regression_in_flight_pairs_cannot_undo_the_decision(self):
        # M1 (RFP vs V0.3): the bound was crossed at pair 159 (LLR +2.96) but two pairs were still in
        # flight; the old end-of-run verdict used all 161 pairs (LLR +2.90 < 2.94) and said INCONCLUSIVE.
        l_all, st = classic_llr(M1, 0, 10)
        self.assertLess(l_all, st.upper)  # the old, wrong verdict input
        t = sprt.SeqTest(0, 10)
        for i, p in enumerate(M1):
            t.add(i, p)
        self.assertEqual(t.verdict(), "H1 accepted (PASS)")
        self.assertEqual(t.pairs_used, 159)
        self.assertAlmostEqual(t.llr_at, 2.96, places=2)
        self.assertEqual(t.next, 161)  # all pairs were consumed; decision stayed latched
        self.assertEqual(sprt.ordered_decision(dict(enumerate(M1)), 0, 10)[:2], ("H1 accepted (PASS)", 159))

    def test_incremental_equals_bruteforce_on_random_data(self):
        rng = random.Random(7)
        for trial in range(300):
            n = rng.randint(1, 120)
            w = [rng.random() for _ in range(5)]
            data = rng.choices(range(5), weights=w, k=n)
            for elo0, elo1 in ((0, 20), (-15, 5), (0, 10)):
                t = sprt.SeqTest(elo0, elo1)
                for i, p in enumerate(data):
                    t.add(i, p)
                self.assertEqual((t.verdict(), t.pairs_used), reference_decision(data, elo0, elo1), (trial, elo0, elo1))

    def test_decision_independent_of_completion_order(self):
        rng = random.Random(11)
        for _ in range(100):
            data = rng.choices(range(5), weights=[1, 3, 5, 3, 2], k=80)
            order = list(range(80))
            ref = reference_decision(data, 0, 20)
            for _ in range(5):
                # concurrent games finish nearly in order, with local shuffling
                shuffled = sorted(order, key=lambda i: i + rng.uniform(0, 6))
                t = sprt.SeqTest(0, 20)
                for i in shuffled:
                    t.add(i, data[i])
                self.assertEqual((t.verdict(), t.pairs_used), ref)

    def test_latched_decision_never_changes(self):
        data = [4, 3, 4, 2, 3, 4, 3, 4, 4, 3, 4, 3, 4, 4, 3] + [0] * 300
        t = sprt.SeqTest(0, 20)
        for i, p in enumerate(data):
            t.add(i, p)
        self.assertEqual(t.verdict(), "H1 accepted (PASS)")
        self.assertLess(t.pairs_used, 30)

    def test_gap_blocks_decision(self):
        data = {i: p for i, p in enumerate(M1)}
        del data[5]  # pair 5 never finished: only the prefix 0..4 counts
        self.assertEqual(sprt.ordered_decision(data, 0, 10), ("INCONCLUSIVE", None, None, 5))

    def test_min_pairs_blocks_decisions_on_tiny_samples(self):
        data = [4, 3, 4, 4, 3, 4, 3, 4, 4, 3, 4, 4]  # 12 pairs, overwhelming for the normal approximation
        t10 = sprt.SeqTest(0, 20, min_pairs=10)
        t30 = sprt.SeqTest(0, 20, min_pairs=30)
        for i, p in enumerate(data):
            t10.add(i, p)
            t30.add(i, p)
        self.assertEqual(t10.verdict(), "H1 accepted (PASS)")   # how runs before 2026-12-07 decided (e.g. V0.4 C7)
        self.assertEqual(t30.verdict(), "INCONCLUSIVE")

    def test_pair_fed_twice_is_rejected(self):
        t = sprt.SeqTest(0, 20)
        t.add(0, 2)
        with self.assertRaises(ValueError):
            t.add(0, 2)

    def test_llr_sign(self):
        better = sprt.Stats(0, 20, 0.05, 0.05)
        better.penta = [2, 10, 30, 40, 18]
        worse = sprt.Stats(0, 20, 0.05, 0.05)
        worse.penta = [18, 40, 30, 10, 2]
        self.assertGreater(better.llr(), 0)
        self.assertLess(worse.llr(), 0)


class StateFile(unittest.TestCase):
    def rec(self, i, p=2):
        return {"idx": i, "penta": p, "game_points": [1.0, 0.0], "forfeits": [], "pgn": ["g1", "g2"]}

    def test_truncated_last_line_and_duplicates_are_dropped(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "s.jsonl")
            with open(path, "w") as f:
                f.write(json.dumps(self.rec(0, 2)) + "\n" + json.dumps(self.rec(1, 3)) + "\n")
                f.write(json.dumps(self.rec(1, 0)) + "\n")            # duplicate index: first one wins
                f.write(json.dumps(self.rec(2, 4))[:-7])              # killed mid-write
            recs, dropped = sprt.load_state(path)
            self.assertEqual(sorted(recs), [0, 1])
            self.assertEqual(recs[1]["penta"], 3)
            self.assertEqual(dropped, 2)
            with open(path) as f:
                self.assertEqual(f.read().count("\n"), 2)        # file repaired
            sprt.append_record(path, self.rec(2, 1))                  # appending after repair is safe
            recs, dropped = sprt.load_state(path)
            self.assertEqual((sorted(recs), dropped), ([0, 1, 2], 0))

    def test_invalid_records_are_dropped(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "s.jsonl")
            bad = [{"idx": 0, "penta": 9, "game_points": [1, 0]}, {"idx": "x", "penta": 1, "game_points": [1, 0]},
                   {"idx": 1, "penta": 1, "game_points": [1]}]
            with open(path, "w") as f:
                for b in bad:
                    f.write(json.dumps(b) + "\n")
                f.write(json.dumps(self.rec(3)) + "\n")
            recs, dropped = sprt.load_state(path)
            self.assertEqual((sorted(recs), dropped), ([3], 3))

    def test_missing_file(self):
        self.assertEqual(sprt.load_state("/nonexistent/x.jsonl"), ({}, 0))


class Configuration(unittest.TestCase):
    """F2: a rejected net must not play silently, and a resumed run must be the same experiment."""

    def engine(self, d, reply):
        path = os.path.join(d, "fake-engine")
        with open(path, "w") as f:
            f.write(f"#!{sys.executable}\nimport sys\nfor line in sys.stdin:\n    if line.startswith('setoption name EvalFile'): print('{reply}', flush=True)\n    if line.strip() == 'quit': break\n")
        os.chmod(path, 0o755)
        return path

    @unittest.skipIf(os.name == "nt", "script engine needs a POSIX shebang")
    def test_rejected_net_stops_the_match(self):
        with tempfile.TemporaryDirectory() as d:
            bad = self.engine(d, "info string EvalFile rejected, using classical evaluation: BTNN: checksum mismatch")
            with self.assertRaises(SystemExit):
                sprt.check_nets_load(bad, ["EvalFile=x.bnn"])
            sprt.check_nets_load(bad, ["Hash=16"])  # no net requested
            good = self.engine(d, "info string EvalFile loaded: hidden 512")
            sprt.check_nets_load(good, ["EvalFile=x.bnn"])

    def test_fingerprint_covers_binaries_options_nets_openings_and_limits(self):
        with tempfile.TemporaryDirectory() as d:
            p = {n: os.path.join(d, n) for n in ("a", "b", "open", "net")}
            for n, path in p.items():
                with open(path, "w") as f:
                    f.write(n)
            args = [p["a"], p["b"], ["EvalFile=" + p["net"]], ["Hash=64"], p["open"], "10+0.1", None]
            base = sprt.fingerprint(*args)
            self.assertEqual(base, sprt.fingerprint(*args))
            for i, v in ((0, p["b"]), (3, ["Hash=32"]), (5, "3+0.03"), (6, 25000)):
                other = list(args)
                other[i] = v
                self.assertNotEqual(base, sprt.fingerprint(*other), i)
            for name in ("net", "open", "b"):
                with open(p[name], "a") as f:
                    f.write("changed")
                new = sprt.fingerprint(*args)
                self.assertNotEqual(base, new, name)
                base = new


ENGINE = os.environ.get("BT_ENGINE")


@unittest.skipUnless(ENGINE, "set BT_ENGINE to a blackthink binary for the kill/resume integration test")
class KillResume(unittest.TestCase):
    def test_kill_and_resume_loses_nothing_and_counts_nothing_twice(self):
        with tempfile.TemporaryDirectory() as d:
            st, pgn = os.path.join(d, "r.state.jsonl"), os.path.join(d, "r.pgn")
            cmd = [sys.executable, os.path.join(ROOT, "tools", "sprt.py"), "--candidate", ENGINE, "--baseline", ENGINE,
                   "--openings", os.path.join(ROOT, "tools", "openings", "balanced_8ply.txt"), "--tc", "0.3+0.01",
                   "--concurrency", "1", "--max-pairs", "10", "--no-sprt-stop", "--state", st, "--pgn", pgn]
            p = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, cwd=ROOT)
            deadline = time.time() + 120
            while time.time() < deadline and (not os.path.exists(st) or sum(1 for _ in open(st)) < 3):
                time.sleep(0.2)
            os.kill(p.pid, signal.SIGKILL)
            p.wait()
            before, _ = sprt.load_state(st)
            self.assertGreaterEqual(len(before), 3)
            out = subprocess.run(cmd, capture_output=True, text=True, cwd=ROOT, timeout=300).stdout
            self.assertIn(f"resumed {len(before)} finished pairs", out)
            after, dropped = sprt.load_state(st)
            self.assertEqual(sorted(after), list(range(10)))
            for i in before:
                self.assertEqual(after[i], before[i])  # kept pairs untouched
            changed = subprocess.run(cmd + ["--cand-opt", "Hash=8"], capture_output=True, text=True, cwd=ROOT, timeout=60)
            self.assertNotEqual(changed.returncode, 0)
            self.assertIn("other binaries, options", changed.stderr)
            with open(pgn) as f:
                text = f.read()
            rounds = re.findall(r'\[Round "(\d+\.\d)"\]', text)
            self.assertEqual(len(rounds), 20)
            self.assertEqual(len(set(rounds)), 20)  # no game twice, none missing
            m = re.search(r"final: pairs\s+(\d+) games\s+(\d+)", out)
            self.assertEqual((m.group(1), m.group(2)), ("10", "20"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
