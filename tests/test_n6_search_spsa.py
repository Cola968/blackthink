import importlib.util
import tempfile
import unittest
from pathlib import Path

MODULE = Path(__file__).parents[1] / "tools" / "n6_search_spsa.py"
spec = importlib.util.spec_from_file_location("spsa_search", MODULE)
spsa = importlib.util.module_from_spec(spec)
spec.loader.exec_module(spsa)


class SpsaSearchTests(unittest.TestCase):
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

