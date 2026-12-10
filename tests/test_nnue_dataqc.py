import unittest

from tools.nnue_dataqc import spearman


class SpearmanRankTests(unittest.TestCase):
    def test_tied_values_receive_average_ranks(self):
        value = spearman([0, 1, 2, 3], [0, 0, 1, 1])
        self.assertAlmostEqual(value, 0.8944271909999159)

    def test_constant_or_too_short_inputs_return_zero(self):
        self.assertEqual(spearman([1, 1, 1], [1, 2, 3]), 0.0)
        self.assertEqual(spearman([1], [2]), 0.0)

    def test_invalid_shapes_are_rejected(self):
        with self.assertRaises(ValueError):
            spearman([1, 2], [1])
        with self.assertRaises(ValueError):
            spearman([[1, 2]], [[1, 2]])


if __name__ == "__main__":
    unittest.main()

