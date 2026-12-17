"""Static source-contract checks for the Gen9 search candidate branch.

These are preparation tests only; they do not launch the engine or prove playing
strength. Run them with the normal test suite after the coordinated CPU window.
"""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
SEARCH = (ROOT / "src" / "search.cpp").read_text(encoding="utf-8")
HEADER = (ROOT / "src" / "search.hpp").read_text(encoding="utf-8")
UCI = (ROOT / "src" / "uci.cpp").read_text(encoding="utf-8")


class SearchCandidateSourceContracts(unittest.TestCase):
    def test_experimental_pruning_and_capture_lmr_default_off(self):
        for field in ("rfp_improving_guard", "fut_improving_guard", "lmr_good_captures"):
            self.assertRegex(HEADER, rf"int {field} = 0;")
        for name, field in (
            ("RfpImprovingGuard", "rfp_improving_guard"),
            ("FutImprovingGuard", "fut_improving_guard"),
            ("LmrGoodCaptures", "lmr_good_captures"),
            ("DiagNoLMR", "diag_no_lmr"),
            ("DiagNoNMP", "diag_no_nmp"),
            ("DiagNoTTCut", "diag_no_ttcut"),
        ):
            self.assertIn(f'"{name}", &SearchParams::{field}, 0, 0, 1', UCI)

    def test_fractional_and_integer_lmr_share_diagnostic_override(self):
        start = SEARCH.index("if (depth >= 3 && i >= (pv_node ? 3 : 2)")
        end = SEARCH.index("if (params.threat_lmr", start)
        block = SEARCH[start:end]
        self.assertIn("if (params.lmr_frac)", block)
        self.assertIn("else {", block)
        self.assertIn("else if (late_good_capture && !gives_check)", block)
        self.assertEqual(block.count("if (params.diag_no_lmr) r = 0;"), 1)
        self.assertGreater(block.index("if (params.diag_no_lmr) r = 0;"),
                           block.index("else if (late_good_capture && !gives_check)"))

    def test_tactical_lmr_is_limited_and_researched_by_existing_pvs_path(self):
        self.assertIn("ply > 0 && depth >= 5", SEARCH)
        self.assertIn("i >= (pv_node ? 5 : 4)", SEARCH)
        self.assertIn("depth >= 5", SEARCH)
        self.assertIn("!in_check && m.is_capture() && !m.is_promo() && see_ge(pos_, m, 0)", SEARCH)
        self.assertIn("else if (late_good_capture && !gives_check) {\n      r = 1;", SEARCH)
        self.assertIn("if (s > alpha && r > 0 && !stop)", SEARCH)
        self.assertIn("int confirm_depth = depth - 1 + ext;", SEARCH)

    def test_no_tt_cut_diagnostic_covers_main_and_qsearch(self):
        main = SEARCH.index("int Search::negamax")
        qstart = SEARCH.index("int Search::qsearch")
        qend = SEARCH.index("// LazyLegal", qstart)
        main_block = SEARCH[main:qstart]
        qblock = SEARCH[qstart:qend]
        self.assertIn("!params.diag_no_ttcut", main_block)
        self.assertIn("if (!params.diag_no_ttcut && (pos_.halfmove == 0", qblock)
        self.assertIn("!params.diag_no_nmp", main_block)

    def test_bad_capture_stage_keeps_capture_history_signal(self):
        start = SEARCH.index("void Search::score_moves")
        end = SEARCH.index("// LMR reduction", start)
        block = SEARCH[start:end]
        bad = block.index("params.bad_capt_order")
        history = block.index("if (params.capt_hist)")
        self.assertGreater(history, bad)
        self.assertIn("Apply capture history after choosing the good/bad-capture stage", block)

    def test_improving_guards_only_make_pruning_more_conservative(self):
        self.assertIn("static_eval - RFP_MARGIN * (depth + 1) >= beta", SEARCH)
        self.assertIn("static_eval + params.fut_margin * (depth + 1)", SEARCH)


if __name__ == "__main__":
    unittest.main()
