import importlib.util
import tempfile
import unittest
from pathlib import Path

MODULE = Path(__file__).parents[1] / "tools" / "n6_search_spsa.py"
spec = importlib.util.spec_from_file_location("spsa_search", MODULE)
spsa = importlib.util.module_from_spec(spec)
spec.loader.exec_module(spsa)


def fake_uci(default_overrides=None):
    defaults = default_overrides or {}
    lines = ["uciok", "option name EvalFile type string default <empty>",
             "option name Hash type spin default 16 min 1 max 4096",
             "option name Threads type spin default 1 min 1 max 64",
             "option name Move Overhead type spin default 30 min 0 max 5000",
             "option name Ponder type check default false"]
    for name, (initial, low, high, _, _) in spsa.DEFAULT_PARAMS.items():
        lines.append(f"option name {name} type spin default {defaults.get(name, initial)} min {low} max {high}")
    pinned = {x.split("=", 1)[0]: x.split("=", 1)[1] for x in spsa.PINNED_SEARCH_OPTIONS}
    for name, value in pinned.items():
        if name in spsa.DEFAULT_PARAMS or name in {"EvalFile", "Hash", "Threads", "Move Overhead", "Ponder"}:
            continue
        if name == "SoftTimePct":
            lines.append("option name SoftTimePct type spin default 50 min 25 max 125")
        else:
            default = value if value.isdigit() else ("false" if value == "false" else "true")
            lines.append(f"option name {name} type spin default {default} min 0 max 1")
    return "\n".join(lines)


class SpsaSearchTests(unittest.TestCase):
    def test_uci_preflight_accepts_matching_eight_parameter_engine(self):
        spsa.validate_uci_options(fake_uci())

    def test_uci_preflight_rejects_missing_option_and_wrong_default(self):
        with self.assertRaisesRegex(ValueError, "lacks required"):
            spsa.validate_uci_options("uciok")
        with self.assertRaisesRegex(ValueError, "default does not match"):
            spsa.validate_uci_options(fake_uci({"RFPMargin": 81}))

    def test_perturbation_is_deterministic_and_bounded(self):
        theta = {name: values[0] for name, values in spsa.DEFAULT_PARAMS.items()}
        first = spsa.make_perturbation(theta, spsa.DEFAULT_PARAMS, 123, 0)
        second = spsa.make_perturbation(theta, spsa.DEFAULT_PARAMS, 123, 0)
        self.assertEqual(first, second)
        plus, minus, _ = first
        for name, (_, low, high, _, _) in spsa.DEFAULT_PARAMS.items():
            self.assertGreaterEqual(plus[name], low)
            self.assertLessEqual(plus[name], high)
            self.assertGreaterEqual(minus[name], low)
            self.assertLessEqual(minus[name], high)
            self.assertNotEqual(plus[name], minus[name])

    def test_requested_search_vector_is_exactly_eight_options(self):
        self.assertEqual(set(spsa.DEFAULT_PARAMS), {
            "RFPMargin", "RFPDepth", "NMPBase", "NMPDiv", "NMPMinDepth",
            "LMRBase", "LMRDiv", "AspDelta",
        })

    def test_claim_draw_policy_is_explicit_for_both_modes(self):
        self.assertEqual(spsa.claim_draw_flag(True), "--claim-draw")
        self.assertEqual(spsa.claim_draw_flag(False), "--no-claim-draw")

    def test_logit_elo_has_expected_sign_and_zero(self):
        self.assertLess(spsa.logit_elo(0.25), 0)
        self.assertAlmostEqual(spsa.logit_elo(0.5), 0)
        self.assertGreater(spsa.logit_elo(0.75), 0)

    def test_reads_paired_game_points_and_forfeits(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "state.jsonl"
            path.write_text(
                '{"idx":0,"game_points":[1.0,0.5],"forfeits":[]}\n'
                '{"idx":1,"game_points":[0.0,0.0],"forfeits":["candidate"]}\n'
                '{broken final line',
                encoding="utf-8",
            )
            pairs, points, forfeits = spsa.read_pairs(path)
            self.assertEqual((pairs, points, forfeits), (2, 1.5, 1))


if __name__ == "__main__":
    unittest.main()

