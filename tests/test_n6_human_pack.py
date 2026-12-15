import csv
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
import n6_human_pack as human
from n6_training_reference import pack_fen,key_record,unpack_record,sha

A="4k3/8/8/8/8/8/4P3/4K3 w - - 0 1"
M="4k3/4p3/8/8/8/8/8/4K3 b - - 0 1"
B="4k3/8/8/8/8/8/3P4/4K3 w - - 0 1"

class HumanPackTests(unittest.TestCase):
    def test_exact_mirror_keys_omit_special_rights_and_clocks(self):
        self.assertEqual(human.mirror_fen_key(A),key_record(pack_fen(M)))
        self.assertEqual(human.canonical_key(A),human.canonical_key(M))
        self.assertEqual(human.canonical_key(A),human.canonical_key(A.replace("0 1","42 90")))
        self.assertNotEqual(human.canonical_key(A),human.canonical_key(B))

    def test_exclusion_requires_same_bytes_and_catches_mirror(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);suite=p/"suite.csv";suite.write_text("fen\n"+M+"\n")
            gamefile=p/"blocked.txt";gid=human.game_hash(["e2e4"]);gamefile.write_text(gid+"\n")
            meta={"exclusion_sha256":[sha(suite)],"excluded_game_hashes_sha256":sha(gamefile)}
            human.recheck_exclusions(meta,[{"fen":B}],[{"game_sha256":"a"*64}],[suite],gamefile)
            with self.assertRaises(ValueError):
                human.recheck_exclusions(meta,[{"fen":A}],[],[suite],gamefile)
            with self.assertRaises(ValueError):
                human.recheck_exclusions(meta,[],[{"game_sha256":gid}],[suite],gamefile)
            gamefile.write_text("b"*64+"\n")
            with self.assertRaises(ValueError):human.recheck_exclusions(meta,[],[],[suite],gamefile)

    def test_independent_source_review_is_hash_bound(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);pgn=p/"games.pgn";pgn.write_text("fixture")
            review=p/"review.json"
            r={"pgn_sha256":sha(pgn),"independent_human_games":True,"source_game_independence_verified":True,
                "source":"test only","license":"test only","reviewer":"fixture"}
            review.write_text(json.dumps(r));self.assertEqual(human.source_review(pgn,review),r)
            pgn.write_text("changed")
            with self.assertRaises(ValueError):human.source_review(pgn,review)

    def test_packed_rows_perspective_and_no_cross_split_mirrors(self):
        rows=[({"fen":A,"wdl":2,"game_index":0,"split":"train"},{"score_cp":150},"accepted"),
              ({"fen":B,"wdl":0,"game_index":1,"split":"validation"},{"score_cp":-200},"accepted")]
        with tempfile.TemporaryDirectory() as d,patch.object(human,"MIN_TRAIN_ROWS",1):
            p=Path(d);counts,files=human.pack_result(rows,p)
            self.assertEqual(counts,{"train":1,"validation":1})
            self.assertEqual(unpack_record((p/"train-00000.btd").read_bytes())[2:],(150,2,0))
            self.assertEqual(unpack_record((p/"validation-00000.btd").read_bytes())[2:],(-200,0,1))
            self.assertEqual(files[0]["sha256"],sha(p/files[0]["file"]))
        with tempfile.TemporaryDirectory() as d,patch.object(human,"MIN_TRAIN_ROWS",1):
            with self.assertRaises(ValueError):human.pack_result([rows[0],({**rows[1][0],"fen":M},rows[1][1],"accepted")],Path(d))

    def test_real_pgn_selection_if_python_chess_available(self):
        try:import chess.pgn
        except ImportError:self.skipTest("python-chess unavailable; required on operator host")
        pgn="""[Event "Human test fixture"]
[White "Alice"]
[Black "Bob"]
[WhiteElo "2400"]
[BlackElo "2400"]
[Result "1-0"]

1. e4 e5 2. Nf3 Nc6 3. Bb5 a6 4. Ba4 Nf6 5. O-O Be7 6. Re1 b5 7. Bb3 d6 8. c3 O-O 9. h3 1-0

"""
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"input.pgn";path.write_text(pgn+pgn)
            rows,games,stats=human.candidates(path,set(),set(),6,5,50,2200)
            self.assertEqual(len(games),1)
            self.assertTrue(rows)
            self.assertEqual(stats["games_duplicate_or_excluded"],1)
            for r in rows:
                self.assertEqual(human.board_for(r,games[r["game_index"]]).fen(),r["fen"])
                self.assertEqual(r["split"],games[0]["split"])

if __name__=="__main__":unittest.main()
