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


if __name__ == "__main__":
    unittest.main()
