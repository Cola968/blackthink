import json
import random
import sys
import tempfile
import unittest
from pathlib import Path
import chess
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
import nnue_data as nd
import nnue_pack as npk
from nnue_direct_pack import direct_pack
from nnue_engine_batch import record_fen, engine_evals
from unittest.mock import patch
import subprocess

def make_source(root,n=24):
    config=dict(schema=1,seed=5,random_plies=0,max_plies=30,sample_every=3)
    nd.atomic_text(root/"config.json",nd.canonical(config))
    for i in range(n):
        b=chess.Board();rng=random.Random(920+i);moves=[];samples=[]
        while len(moves)<30 and not b.is_game_over(claim_draw=True):
            m=rng.choice(list(b.legal_moves));ply=len(moves)
            if ply%3==0:
                samples.append(dict(ply=ply,fen=b.fen(),position_id=nd.position_id(b),bestmove=m.uci(),score_cp=rng.randint(-500,500),mate=None))
            moves.append(m.uci());b.push(m)
        o=b.outcome(claim_draw=True)
        record=dict(schema=1,index=i,engine_name="Blackthink test fixture",config_sha256=nd.digest(nd.canonical(config).encode()),
                    moves=moves,samples=samples,result=o.result() if o else "*",termination=o.termination.name if o else "PLY_LIMIT")
        nd.atomic_text(nd.game_path(root,i),nd.canonical(record))

class RapidData(unittest.TestCase):
    def test_direct_parity_workers_and_tamper(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);src=root/"games";make_source(src)
            settings=dict(include_unfinished=True,shards=3,validation_percent=30)
            old=nd.export_dataset(src,root/"jsonl",**settings)
            expected=npk.pack(root/"jsonl",root/"old")
            for workers in (1,2):
                out=root/f"direct{workers}"
                actual=direct_pack(src,out,workers=workers,**settings)
                self.assertEqual(actual["files"],expected["files"])
                self.assertEqual(actual["dropped"],expected["dropped"])
                self.assertEqual(actual["rows"],expected["rows"])
                self.assertEqual(json.loads((out/"direct-source.json").read_text())["filters"],old["filters"])
                self.assertEqual(npk.verify_pack(out)["rows"],expected["rows"])
                for f in expected["files"]:
                    self.assertEqual((out/f["file"]).read_bytes(),(root/"old"/f["file"]).read_bytes())
            game=nd.read_json(nd.game_path(src,0));game["samples"][0]["fen"]="bad";nd.atomic_text(nd.game_path(src,0),nd.canonical(game))
            with self.assertRaises(ValueError):direct_pack(src,root/"bad",**settings)
            self.assertFalse((root/"bad").exists())
    def test_record_fen(self):
        b=chess.Board();b.push_uci("e2e4")
        other=chess.Board(record_fen(npk.pack_board(b,0,1,1)))
        self.assertEqual(other.board_fen(),b.board_fen());self.assertEqual(other.turn,b.turn)
    def test_missing_engine_eval_or_classical_fails(self):
        fen=chess.Board().fen();out="uciok\ninfo string EvalFile loaded: hidden 128\nreadyok\ninfo string eval 10 (side to move, classical)\n"
        with patch("nnue_engine_batch.subprocess.run",return_value=subprocess.CompletedProcess([],0,out,"")):
            with self.assertRaises(RuntimeError):engine_evals("fake","net",[fen])
        good=out.replace("classical","NNUE")
        with patch("nnue_engine_batch.subprocess.run",return_value=subprocess.CompletedProcess([],0,good,"")):
            self.assertEqual(engine_evals("fake","net",[fen]),[10])

if __name__=="__main__":unittest.main()
