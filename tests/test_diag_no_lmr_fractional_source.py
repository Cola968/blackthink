"""Source guard for the diagnostic LMR ablation's integer and fractional paths.

A runtime engine trace is still required before interpreting no-LMR ablations.
"""
from pathlib import Path
import unittest


SOURCE = Path(__file__).parents[1] / "src" / "search.cpp"


def matching_brace(text: str, opening: int) -> int:
    depth = 0
    for i in range(opening, len(text)):
        if text[i] == "{":
            depth += 1
        elif text[i] == "}":
            depth -= 1
            if depth == 0:
                return i
    raise AssertionError("unbalanced braces")


class DiagnosticNoLMRSourceTest(unittest.TestCase):
    def test_override_covers_fractional_and_integer_branches(self):
        source = SOURCE.read_text(encoding="utf-8")
        start = source.index("if (params.lmr_frac) {")
        open_brace = source.index("{", start)
        frac_end = matching_brace(source, open_brace)
        else_start = source.index("else {", frac_end)
        else_open = source.index("{", else_start)
        else_end = matching_brace(source, else_open)
        diag = "if (params.diag_no_lmr) r = 0;"
        self.assertEqual(source.count(diag), 1)
        diag_pos = source.index(diag)
        threat_pos = source.index("if (params.threat_lmr", else_end)
        self.assertGreater(diag_pos, else_end)
        self.assertLess(diag_pos, threat_pos)


if __name__ == "__main__":
    unittest.main()
