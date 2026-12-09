"""Preserve bit-level packing and corruption rejection."""
import random
import sys
import tempfile
import unittest
from pathlib import Path
import chess
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
import nnue_data as d
import nnue_pack as p
from test_nnue_data import fixture

class PackFastTests(unittest.TestCase):
    def test_reference_encoding(self):
        rng=random.Random(44)
        for i in range(10):
            board=chess.Board()
            for j in range(60):
                nib=bytearray(16)
                for k,(_,piece) in enumerate(sorted(board.piece_map().items())):
                    code=(0 if piece.color==chess.WHITE else 6)+piece.piece_type-1
                    nib[k//2] |= code << (4*(k%2))
                expected=p.RECORD.pack(int(board.occupied),bytes(nib),j,1,0 if board.turn else 1,i)
                self.assertEqual(p.pack_board(board,j,1,i),expected)
                if board.is_game_over():break
                board.push(rng.choice(list(board.legal_moves)))

    def test_corrupt_nibble_even_with_valid_hash(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);source=root/"src";c,g=fixture()
            d.atomic_text(source/"config.json",d.canonical(c));d.atomic_text(d.game_path(source,0),d.canonical(g))
            d.export_dataset(source,root/"export",shards=1)
            m=p.pack(root/"export",root/"pack")
            self.assertEqual(sum(p.verify_pack(root/"pack")["rows"].values()),4)
            entry=next(f for f in m["files"] if f["rows"])
            path=root/"pack"/entry["file"];raw=bytearray(path.read_bytes());raw[8]|=15;path.write_bytes(raw)
            entry["sha256"]=d.file_digest(path);d.atomic_text(root/"pack"/"manifest.json",d.canonical(m))
            with self.assertRaisesRegex(ValueError,"invalid piece code"):p.verify_pack(root/"pack")

if __name__=="__main__":unittest.main()
