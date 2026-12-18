#!/usr/bin/env python3
"""Static regression guard for DiagNoLMR reduction paths.

This intentionally does not start a search process or use the shared CPU.
It protects against reverting DiagNoLMR to the integer-only LMR branch.
"""
from pathlib import Path
import re
import unittest


SOURCE = Path(__file__).resolve().parents[1] / "src" / "search.cpp"


class DiagNoLmrSourceTest(unittest.TestCase):
    def test_diagnostic_override_after_fractional_integer_and_capture_reductions(self):
        src = SOURCE.read_text(encoding="utf-8")
        start = src.find("    int r = 0;")
        self.assertGreaterEqual(start, 0, "LMR reduction initialization not found")
        end = src.find("    // Principal variation search:", start)
        self.assertGreater(end, start, "LMR reduction boundary not found")
        section = src[start:end]
        for marker in ("if (params.lmr_frac)", "lmr16_", "lmr_[", "r = std::clamp"):
            self.assertIn(marker, section)
        override = re.search(r"^    if \(params\.diag_no_lmr\) r = 0;$", section, re.MULTILINE)
        self.assertIsNotNone(override, "DiagNoLMR must override both LMR branches")
        self.assertGreater(override.start(), section.index("    }\n    // Diagnostic mode"), "override must follow reduction branch")
        self.assertLess(override.start(), section.index("if (params.threat_lmr)"))
        self.assertEqual(section.count("if (params.diag_no_lmr)"), 1)


if __name__ == "__main__":
    unittest.main()
