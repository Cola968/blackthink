#!/usr/bin/env python3
"""End-to-end CPU smoke of tools/kaggle_h512_ab.py on synthetic packs: filtering, common validation, equal rows, train, export."""
import hashlib, json, os, random, sys, tempfile, unittest
from pathlib import Path
import chess
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import holdout_manifest as hm  # noqa: E402
import kaggle_h512_ab as ab  # noqa: E402
import nnue_pack  # noqa: E402


def positions(n, seed):
    rnd = random.Random(seed); out, seen = [], set()
    while len(out) < n:
        b = chess.Board()
        for _ in range(rnd.randrange(8, 100)):
            moves = list(b.legal_moves)
            if not moves:
                break
            b.push(rnd.choice(moves))
            if b.ply() > 8 and b.board_fen() not in seen and b.king(True) is not None:
                seen.add(b.board_fen()); out.append(b.copy(stack=False))
    return out[:n]


def pack(path, boards, split):
    path.mkdir()
    data = b''.join(nnue_pack.pack_board(b, (i % 401) - 200, 255, i) for i, b in enumerate(boards))
    (path / 'x.btd').write_bytes(data)
    (path / 'manifest.json').write_text(json.dumps(dict(format='BTDATA1', record_bytes=32,
        files=[dict(file='x.btd', split=split, rows=len(boards), sha256=hashlib.sha256(data).hexdigest())])))


# BT_DEVICE=cuda runs the same checks on a GPU (Kaggle); the default is CPU
DEVICE = ['--device', 'cuda', '--owner-approved-gpu'] if os.environ.get('BT_DEVICE') == 'cuda' else []


class AB(unittest.TestCase):
    def test_end_to_end(self):
        with tempfile.TemporaryDirectory() as t:
            t = Path(t); p = positions(900, 1)
            val, held, a_rows, b_rows = p[:100], p[100:110], p[110:600], p[600:900]
            pack(t / 'eval', val, 'validation')
            pack(t / 'a', a_rows + held + [val[0].mirror()], 'train')
            pack(t / 'b', b_rows + [held[0].mirror()], 'train')
            h = t / 'holdout'; h.mkdir()
            d = np.unique(np.concatenate([ab.digests_of(np.frombuffer(b''.join(nnue_pack.pack_board(x, 0, 255, 0) for x in held), np.uint8).reshape(-1, 32))])).astype('<u8').tobytes()
            files = {}
            for tier, blob in (('A', d), ('B', b'')):
                (h / f'tier{tier}-positions.u64').write_bytes(blob)
                files[tier] = dict(files={f'tier{tier}-positions.u64': hashlib.sha256(blob).hexdigest()})
            (h / 'manifest.json').write_text(json.dumps(dict(version=hm.VERSION, tiers=files)))
            args = ['--arm', f'A={t / "a"}', '--arm', f'B={t / "b"}', '--eval-pack', str(t / 'eval'), '--holdout', str(h),
                    '--out', str(t / 'out'), '--epochs', '1', '--hidden', '32', '--batch', '64']
            ab.main(args + DEVICE)
            s = json.loads((t / 'out/summary.json').read_text())
            self.assertEqual(s['data']['arms']['A']['removed_holdout'], 10)
            self.assertEqual(s['data']['arms']['A']['removed_validation_overlap'], 1)
            self.assertEqual(s['data']['arms']['B']['removed_holdout'], 1)
            self.assertEqual(s['data']['arms']['A']['train_rows'], s['data']['arms']['B']['train_rows'])
            self.assertEqual(len(s['results']), 2)
            self.assertTrue((t / 'out/A-s6-final.bnn').exists() and (t / 'out/B-s6-best.bnn').exists())

            # H768 v4 route (technical check only, on a tiny stand-in parent): widen the trained net, then train control and wide arm
            import n7_h768v4_init as v4
            parent = t / 'out/run-A-s6/checkpoint.pt'
            v4.main(['--parent', str(parent), '--out', str(t / 'init/checkpoint.pt'), '--hidden', '48'])
            ab.main(args[:1] + [f'ctl={t / "a"}', '--arm', f'wide={t / "a"}'] + args[4:-4] + ['--epochs', '1', '--batch', '64',
                    '--out', str(t / 'out2'), '--arm-model', f'ctl=32:{parent}', '--arm-model', f'wide=48:{t / "init/checkpoint.pt"}'] + DEVICE)
            s2 = json.loads((t / 'out2/summary.json').read_text())
            self.assertEqual([s2['recipe']['models'][k]['hidden'] for k in ('ctl', 'wide')], [32, 48])
            self.assertEqual(s2['status'], 'RESEARCH_ONLY')
            self.assertTrue((t / 'out2/wide-s6-final.bnn').exists())


if __name__ == '__main__':
    unittest.main()
