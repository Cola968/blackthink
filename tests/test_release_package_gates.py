#!/usr/bin/env python3
"""CPU-free fail-closed unit tests for the release packager's required gates."""
import importlib.util
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("n6_release_package", ROOT / "tools" / "n6_release_package.py")
PACKAGER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(PACKAGER)

GOOD = {
    "handshake_first_line_is_id": True,
    "handshake_ends_uciok": True,
    "handshake_ends_readyok": True,
    "singular_default_is_1": True,
    "autoload_equals_explicit_on_8_fens": True,
    "nnue_eval_parity_pass": True,
    "classical_empty_returns_bestmove": True,
    "classical_empty_eval_confirmed": True,
    "missing_evalfile_reports_rejection": True,
    "missing_evalfile_returns_bestmove": True,
    "missing_evalfile_eval_confirmed": True,
}


class ReleasePackageGates(unittest.TestCase):
    def test_handshake_option_default_parser(self):
        transcript = "id name Blackthink" + chr(10) + "option name Singular type spin default 1 min 0 max 1" + chr(10) + "uciok" + chr(10)
        self.assertEqual(PACKAGER.uci_option_default(transcript, "Singular"), "1")
        self.assertIsNone(PACKAGER.uci_option_default(transcript, "Missing"))

    def test_all_required_gates_pass_only_when_all_true(self):
        self.assertEqual(PACKAGER.required_gate_failures(GOOD), [])

    def test_each_failed_gate_blocks_package(self):
        for name in GOOD:
            with self.subTest(gate=name):
                checks = dict(GOOD)
                checks[name] = False
                self.assertEqual(PACKAGER.required_gate_failures(checks), [name])

    def test_missing_gate_is_not_treated_as_pass(self):
        checks = dict(GOOD)
        del checks["missing_evalfile_reports_rejection"]
        self.assertEqual(PACKAGER.required_gate_failures(checks), ["missing_evalfile_reports_rejection"])



class UciTerminalResponse(unittest.TestCase):
    class FakeInput:
        def __init__(self):
            self.writes = []
        def write(self, value):
            self.writes.append(value)
        def flush(self):
            pass

    class FakeChild:
        def __init__(self, output):
            self.stdin = UciTerminalResponse.FakeInput()
            self.stdout = output
            self.wait_calls = 0
            self.killed = False
        def wait(self, timeout=None):
            self.wait_calls += 1
            return 0
        def kill(self):
            self.killed = True

    def test_search_is_not_quit_before_bestmove(self):
        from unittest.mock import patch
        child = self.FakeChild(["info depth 1 score cp 0 nodes 10\n", "bestmove e2e4\n"])
        with patch.object(PACKAGER.sp, "Popen", return_value=child):
            out = PACKAGER.uci("fake-engine", ["uci", "position startpos", "go nodes 10"], timeout=0.1)
        self.assertIn("bestmove e2e4", out)
        self.assertEqual(child.stdin.writes[-1], "quit\n")
        self.assertEqual(child.wait_calls, 1)
        self.assertFalse(child.killed)

    def test_eof_without_bestmove_fails_and_cleans_up(self):
        from unittest.mock import patch
        child = self.FakeChild(["id name Fake\n", "uciok\n"])
        with patch.object(PACKAGER.sp, "Popen", return_value=child):
            with self.assertRaisesRegex(RuntimeError, "ended before required bestmove"):
                PACKAGER.uci("fake-engine", ["uci", "position startpos", "go infinite"], timeout=0.1)
        self.assertEqual(child.stdin.writes[-1], "stop" + chr(10) + "quit" + chr(10))
        self.assertEqual(child.wait_calls, 1)

class ChildReaping(unittest.TestCase):
    class FakeProcess:
        def __init__(self, timeout_waits):
            self.timeout_waits = timeout_waits
            self.wait_calls = 0
            self.killed = False
        def wait(self, timeout=None):
            self.wait_calls += 1
            if self.timeout_waits > 0:
                self.timeout_waits -= 1
                raise PACKAGER.sp.TimeoutExpired("fake", timeout)
            return 0
        def kill(self):
            self.killed = True

    def test_child_reaped_after_kill(self):
        p = self.FakeProcess(timeout_waits=1)
        self.assertFalse(PACKAGER._wait_or_kill(p, grace=0.01))
        self.assertTrue(p.killed)
        self.assertEqual(p.wait_calls, 2)

    def test_graceful_exit_does_not_kill(self):
        p = self.FakeProcess(timeout_waits=0)
        self.assertTrue(PACKAGER._wait_or_kill(p, grace=0.01))
        self.assertFalse(p.killed)
        self.assertEqual(p.wait_calls, 1)


    def test_kill_race_still_waits_and_reaps(self):
        class ExitedDuringKill(self.FakeProcess):
            def kill(self):
                raise OSError("process exited concurrently")
        p = ExitedDuringKill(timeout_waits=1)
        self.assertFalse(PACKAGER._wait_or_kill(p, grace=0.01))
        self.assertEqual(p.wait_calls, 2)

    def test_unreapable_child_fails_closed(self):
        p = self.FakeProcess(timeout_waits=2)
        with self.assertRaises(RuntimeError):
            PACKAGER._wait_or_kill(p, grace=0.01)
        self.assertTrue(p.killed)
        self.assertEqual(p.wait_calls, 2)


    def test_broken_pipe_during_command_write_reaps_child(self):
        class BrokenInput:
            def write(self, _):
                raise BrokenPipeError("closed")
            def flush(self):
                raise BrokenPipeError("closed")
        class Child:
            def __init__(self):
                self.stdin = BrokenInput()
                self.wait_calls = 0
            def wait(self, timeout=None):
                self.wait_calls += 1
                return 0
            def kill(self):
                raise AssertionError("already exited child should not be killed")
        child = Child()
        with self.assertRaisesRegex(RuntimeError, "exited while receiving commands"):
            PACKAGER._write_commands_or_reap(child, ["uci"])
        self.assertEqual(child.wait_calls, 1)


if __name__ == "__main__":
    unittest.main()
