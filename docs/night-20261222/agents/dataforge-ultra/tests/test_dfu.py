"""Synthetic-data tests. NOT YET RUN. From dataforge-ultra/:  python -m unittest discover -s tests -v"""
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from dfu import adaptive, dedup, diversity, keys, manifest, pipeline, records, scores  # noqa: E402

K, k, Q, R, P, p = 5, 11, 4, 3, 0, 6


def rec(pieces, stm=0, score=0, wdl=1, game=0):
    occ, nib = 0, bytearray(16)
    for i, sq in enumerate(sorted(pieces)):
        occ |= 1 << sq
        nib[i // 2] |= pieces[sq] << (4 * (i % 2))
    raw = occ.to_bytes(8, 'little') + bytes(nib) + int(score).to_bytes(2, 'little', signed=True) + bytes([wdl, stm]) + game.to_bytes(4, 'little')
    return np.frombuffer(raw, dtype=np.uint8)


def arr(*rows):
    return np.stack(rows).copy()


def kpk(pawn=8, stm=0, **kw):
    return rec({2: K, 62: k, pawn: P}, stm=stm, **kw)


class Records(unittest.TestCase):
    def test_fields(self):
        a = arr(rec({4: K, 60: k}, stm=1, score=-321, wdl=2, game=70000))
        self.assertEqual(scores.records.scores(a)[0], -321)
        self.assertEqual(records.game_index(a)[0], 70000)
        self.assertEqual((records.boards(a)[0, 4], records.boards(a)[0, 60]), (6, 12))

    def test_qc(self):
        good = kpk()
        two_kings = rec({0: K, 1: K, 60: k})
        back_rank = rec({2: K, 62: k, 56: P})
        big = kpk(score=1500)
        f = records.qc_flags(arr(good, two_kings, back_rank, big))
        self.assertEqual(f[0], 0)
        self.assertTrue(f[1] & records.BAD_KINGS)
        self.assertTrue(f[2] & records.BAD_PAWN)
        self.assertTrue(f[3] & records.BAD_SCORE)

    def test_segmentation_and_result_consistency(self):
        a = arr(*[kpk(game=1, wdl=2, stm=0), kpk(game=1, wdl=0, stm=1), kpk(game=2, wdl=2, stm=0), kpk(game=2, wdl=2, stm=1)])
        run, method = records.segment_games(a)
        self.assertEqual(method, 'game_index')
        self.assertEqual(run.tolist(), [0, 0, 1, 1])
        flags = records.flag_inconsistent_results(a, run)
        self.assertEqual((flags != 0).tolist(), [False, False, True, True])

    def test_fallback_when_ids_are_constant(self):
        a = arr(*[kpk(game=0) for _ in range(700)])
        self.assertEqual(records.segment_games(a)[1], 'heuristic')

    def test_split_function(self):
        g = next(i for i in range(1000) if records.is_validation(7, i, 10))
        a = arr(kpk(game=g))
        self.assertEqual(records.split_violations(a, 7, 10, 'validation'), [])
        self.assertEqual(records.split_violations(a, 7, 10, 'train'), [g])


class Keys(unittest.TestCase):
    def test_colour_symmetry(self):
        a = arr(rec({2: K, 62: k, 8: P}, stm=0), rec({58: k, 6: K, 48: p}, stm=1))
        a[1] = rec({2 ^ 56: k, 62 ^ 56: K, 8 ^ 56: p}, stm=1)
        h = keys.canonical_keys(a)
        self.assertEqual(h[0], h[1])

    def test_side_to_move_matters(self):
        h = keys.canonical_keys(arr(kpk(stm=0), kpk(stm=1)))
        self.assertNotEqual(h[0], h[1])

    def test_file_mirror(self):
        a = arr(rec({2: K, 62: k, 8: P}), rec({2 ^ 7: K, 62 ^ 7: k, 8 ^ 7: P}))
        h = keys.canonical_keys(a)
        self.assertEqual(h[0], h[1])
        h = keys.canonical_keys(a, mirror_files=False)
        self.assertNotEqual(h[0], h[1])

    def test_no_mirror_with_castling(self):
        a = arr(rec({4: K, 7: R, 60: k}), rec({3: K, 0: R, 59: k}))
        h = keys.canonical_keys(a)
        self.assertNotEqual(h[0], h[1])
        self.assertFalse(adaptive.eligible(a)[0])

    def test_hex_exclusion_roundtrip(self):
        r = kpk(stm=1)
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / 'x.hex'
            f.write_text((bytes(r[:24]) + bytes(r[27:28])).hex() + '\n')
            self.assertEqual(keys.canonical_keys(keys.records_from_hex_keys(f))[0], keys.canonical_keys(arr(r))[0])


class Scores(unittest.TestCase):
    def test_reliability_orders_disagreement(self):
        a = arr(kpk(score=0, game=1), kpk(score=0, game=2))
        run, _ = records.segment_games(a)
        sig = scores.signals(a, run, static_cp=np.array([0.0, 600.0]))
        r = scores.reliability(sig)
        self.assertGreater(r[0], r[1])
        self.assertTrue(((r > 0) & (r <= 1)).all())

    def test_missing_deep_is_nan(self):
        a = arr(kpk())
        sig = scores.signals(a, np.array([0]), deep_cp=np.array([np.nan]))
        self.assertTrue(np.isnan(sig['search'][0]))

    def test_temporal_uses_side_to_move(self):
        a = arr(kpk(score=200, stm=0), kpk(score=-200, stm=1))
        sig = scores.signals(a, np.array([0, 0]))
        np.testing.assert_allclose(sig['temporal'], 0.0, atol=1e-12)

    def test_sample_reproducible_and_order_independent(self):
        k_ = np.arange(1, 1001, dtype=np.uint64)
        lv = np.ones(1000)
        a = scores.mixed_sample(k_, lv, 100, seed=3)
        self.assertEqual(len(a), 100)
        b = scores.mixed_sample(k_[::-1], lv, 100, seed=3)
        self.assertEqual(set(k_[a].tolist()), set(k_[::-1][b].tolist()))

    def test_fit(self):
        u = np.linspace(0, 0.3, 200)
        nan = np.full(200, np.nan)
        sig = {'search': nan, 'static': u, 'temporal': nan, 'outcome': nan}
        label = np.zeros(200)
        ref = 400 * np.log((0.5 + u) / (0.5 - u))
        pred = scores.predict_uncertainty(sig, scores.fit_uncertainty(sig, ref, label))
        np.testing.assert_allclose(pred, u, atol=0.01)


class Selection(unittest.TestCase):
    def test_near_duplicates_only_within_game(self):
        a = arr(kpk(game=1), kpk(game=1), kpk(game=2))
        run, _ = records.segment_games(a)
        self.assertEqual(diversity.near_duplicate_filter(a, run).tolist(), [True, False, True])

    def test_cap(self):
        run = np.repeat([0, 1], [10, 3])
        out = diversity.cap_per_game(np.ones(13, bool), run, 5)
        self.assertEqual((int(out[:10].sum()), int(out[10:].sum())), (5, 3))

    def test_adaptive_plan_and_labels(self):
        a = arr(*[kpk(pawn=8 + i) for i in range(8)])
        h = keys.canonical_keys(a)
        unc = np.arange(8) / 10
        prio, ctrl = adaptive.plan(a, unc, np.zeros(8), h, node_budget=40_000, seed=1, control_share=0.25)
        self.assertEqual((len(prio), len(ctrl)), (3, 1))
        self.assertFalse(set(prio) & set(ctrl))
        out, keep = adaptive.apply_labels(a, [0, 1], [-77, 5000])
        self.assertEqual(records.scores(out)[0], -77)
        self.assertEqual(keep.tolist()[:2], [True, False])
        self.assertEqual(records.scores(a)[0], 0)


class DedupAndPipeline(unittest.TestCase):
    def test_priority(self):
        with tempfile.TemporaryDirectory() as d:
            part = dedup.Partitioner(Path(d) / 's', bits=2)
            big = np.uint64(1 << 63)
            part.add(np.array([1, 2, big], np.uint64), dedup.TRAIN, 2, np.arange(3))
            part.add(np.array([2], np.uint64), dedup.VALIDATION, 1, np.array([0]))
            part.add(np.array([big], np.uint64), dedup.EXCLUDE, 0, np.array([0]))
            got = sorted((s, int(r)) for s, rows, _ in part.resolve() for r in rows)
            self.assertEqual(got, [(1, 0), (2, 0)])

    def test_pipeline_excludes_holdout_and_is_reproducible(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            arr(*[kpk(pawn=8 + i, game=i) for i in range(10)]).tofile(d / 't.btd')
            arr(kpk(pawn=8, game=100)).tofile(d / 'v.btd')
            arr(kpk(pawn=9, game=200)).tofile(d / 'h.btd')
            # near-duplicate filter off: these one-row "games" would be merged by the fallback segmentation
            cfg = {'seed': 1, 'partition_bits': 2, 'min_changed_squares': 0, 'exclude': [str(d / 'h.btd')],
                   'inputs': [{'path': str(d / 't.btd'), 'split': 'train'}, {'path': str(d / 'v.btd'), 'split': 'validation'}]}
            m1 = pipeline.build(cfg, d / 'o1')
            m2 = pipeline.build(cfg, d / 'o2')
            self.assertEqual([f['rows'] for f in m1['files']], [8, 1])
            self.assertEqual(manifest.canonical(m1), manifest.canonical(m2))
            manifest.verify_pack(d / 'o1')
            t = keys.canonical_keys(records.load(d / 'o1/train.btd'))
            for other in ('v.btd', 'h.btd'):
                self.assertEqual(dedup.leakage(t, keys.canonical_keys(records.load(d / other))), 0)

    def test_pipeline_requires_exclusions(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ValueError):
                pipeline.build({'seed': 1, 'inputs': []}, Path(d) / 'o')


if __name__ == '__main__':
    unittest.main()
