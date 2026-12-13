"""Small independent checks; native pilot additionally needs a real teacher."""
import argparse
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
import chess
import chess.pgn
import n6_selected_relabel as sr

class TestSelected(unittest.TestCase):
    def test_key_ignores_clock_and_preserves_side(self):
        b=chess.Board()
        k=sr.key(b)
        self.assertEqual(len(k),25)
        b.halfmove_clock=12
        self.assertEqual(sr.key(b),k)
        b.turn=False
        self.assertNotEqual(sr.key(b),k)

    def test_no_approval_no_write(self):
        with tempfile.TemporaryDirectory() as td:
            out=Path(td)/'out'
            with self.assertRaises(ValueError):
                sr.prepare(argparse.Namespace(own_training_only_confirmed=False,exclusive_cpu_confirmed=True,out=out))
            self.assertFalse(out.exists())

    def test_invalid_key_exclusion(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td);(p/'x.pgn').write_text('');(p/'exclude').write_text('00\n')
            with self.assertRaises(ValueError):
                sr.prepare(argparse.Namespace(own_training_only_confirmed=True,exclusive_cpu_confirmed=True,
                    out=p/'out',pgn=p/'x.pgn',exclude=p/'exclude',exclude_pack=[],max_rows=10,deep_percent=0))
            self.assertFalse((p/'out').exists())

    def test_teacher_hash_mismatch(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td);(p/'jobs.jsonl').write_text('')
            (p/'plan.json').write_text(json.dumps(dict(status='selected-relabel-plan',jobs_sha256=hashlib.sha256(b'').hexdigest())))
            (p/'engine').write_bytes(b'a');(p/'net').write_bytes(b'b')
            with self.assertRaises(ValueError):
                sr.evaluate(argparse.Namespace(exclusive_cpu_confirmed=True,owner_approved_relabel=True,workers=1,hash=1,block_games=1,
                    plan=p,engine=p/'engine',net=p/'net',expected_engine_sha='incorrect',expected_net_sha='incorrect',out=p/'out'))
            self.assertFalse((p/'out').exists())
if __name__=='__main__':unittest.main()
