#!/usr/bin/env python3
"""Static guard for the default-off CaptureLMR experiment.

This test checks the intended code invariants without running an engine. Runtime
default-parity and path-reachability tests must still be run in an approved CPU
window; this source guard is not a substitute for them.
"""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
SEARCH_H = (ROOT / "src/search.hpp").read_text(encoding="utf-8")
SEARCH_CPP = (ROOT / "src/search.cpp").read_text(encoding="utf-8")
UCI_CPP = (ROOT / "src/uci.cpp").read_text(encoding="utf-8")


class CaptureLmrGuard(unittest.TestCase):
    def test_options_are_default_off(self):
        self.assertIn("int capture_lmr = 0;", SEARCH_H)
        self.assertIn("int capture_lmr_trace = 0;", SEARCH_H)
        self.assertIn('{"CaptureLMR", &SearchParams::capture_lmr, 0, 0, 1}', UCI_CPP)
        self.assertIn('{"CaptureLMRTrace", &SearchParams::capture_lmr_trace, 0, 0, 1}', UCI_CPP)

    def test_reduction_is_limited_to_late_losing_non_pv_captures(self):
        start = SEARCH_CPP.index("const bool capture_lmr_candidate")
        end = SEARCH_CPP.index("Undo u;", start)
        predicate = SEARCH_CPP[start:end]
        for fragment in ("params.capture_lmr", "!pv_node", "depth >= 4", "i >= 3",
                         "m.is_capture()", "!m.is_promo()", "!in_check",
                         "!see_ge(pos_, m, 0)"):
            self.assertIn(fragment, predicate)
        self.assertIn("&& !gives_check", SEARCH_CPP[start:SEARCH_CPP.index("// Principal variation search:", start)])
        self.assertIn("if (capture_lmr_candidate && r > 1) r = 1;", SEARCH_CPP)
        self.assertIn("if (capture_lmr_candidate && r > 0) ++capture_lmr_reductions_;", SEARCH_CPP)

    def test_no_lmr_override_covers_fractional_and_integer_paths(self):
        start = SEARCH_CPP.index("int r = 0;", SEARCH_CPP.index("const bool capture_lmr_candidate"))
        end = SEARCH_CPP.index("// Principal variation search:", start)
        section = SEARCH_CPP[start:end]
        self.assertIn("if (params.lmr_frac)", section)
        self.assertIn("lmr16_[", section)
        self.assertIn("lmr_[", section)
        override = section.index("if (params.diag_no_lmr) r = 0;")
        self.assertGreater(override, section.index("r = std::clamp"))
        self.assertLess(override, section.index("if (params.threat_lmr"))

    def test_trace_is_opt_in_and_reports_actual_reduction_count(self):
        self.assertIn('if (info && params.capture_lmr_trace)', SEARCH_CPP)
        self.assertIn('info("info string CaptureLMR reductions "', SEARCH_CPP)
        self.assertIn("capture_lmr_reductions_ = 0;", SEARCH_CPP)


if __name__ == "__main__":
    unittest.main()
