#!/usr/bin/env python3
"""CPU-free parser tests for the repeatable fixed-node/time benchmark."""
import importlib.util
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("n4_fixednodes_compare", ROOT / "tools" / "n4_fixednodes_compare.py")
BENCH = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(BENCH)


class BenchmarkArguments(unittest.TestCase):
    def test_default_and_node_budgets(self):
        self.assertEqual(BENCH.parse_budgets(None, None), ("nodes", [50000, 100000]))
        self.assertEqual(BENCH.parse_budgets("25000,50000", None), ("nodes", [25000, 50000]))

    def test_fixed_time_budgets(self):
        self.assertEqual(BENCH.parse_budgets(None, "50,100,200"), ("movetime_ms", [50, 100, 200]))

    def test_rejects_mixed_or_nonpositive_budgets(self):
        for args in (("1000", "10"), ("0", None), (None, "-1"), ("x", None)):
            with self.subTest(args=args), self.assertRaises(ValueError):
                BENCH.parse_budgets(*args)

    def test_suite_hash_is_stable_sha256(self):
        value = BENCH.suite_sha256()
        self.assertEqual(value, BENCH.suite_sha256())
        self.assertEqual(len(value), 64)


if __name__ == "__main__":
    unittest.main()
