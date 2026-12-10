import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
import stockfish_roadmap as r

class Roadmap(unittest.TestCase):
    def test_draw_contract(self):
        self.assertEqual(len(r.runner_gate()),64)
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"runner.py"
            for text in ("board.outcome(claim_draw=True)","board.outcome(claim_draw=flag)","board.outcome()"):
                p.write_text(text)
                with self.assertRaises(ValueError):r.runner_gate(p)
            p.write_text("board.outcome(claim_draw=False)")
            self.assertEqual(len(r.runner_gate(p)),64)
    def test_fail_closed_unknown_resources(self):
        with patch.object(r,"windows_status",return_value={"known":False,"quiet":False}):
            with self.assertRaises(RuntimeError):r.require_quiet(True)
        with self.assertRaises(ValueError):r.require_quiet(False)
    def test_phase_order_and_single_feature(self):
        cfg=r.read(r.CONFIG);steps=cfg["steps"]
        self.assertEqual([x["id"] for x in steps[:3]],["avx2","movegen","search_carrier"])
        self.assertEqual(next(x for x in steps if x["id"]=="continuation")["requires"],"history_gravity")
        for x in steps:
            if x["kind"]=="feature":
                self.assertIn(x["option"],r.OFF_OPTIONS);self.assertIsInstance(x["option"],str)
        self.assertEqual(cfg["tc"],"10+0.1")
    def test_preflight_hard_disable_tb(self):
        import subprocess
        first="option name EvalFile type string default <empty>\noption name SyzygyPath type string default C:/tables\noption name CorrHist type spin default 0 min 0 max 1\nuciok\n"
        replies=[subprocess.CompletedProcess([],0,first,""),
                 subprocess.CompletedProcess([],0,"info string EvalFile loaded: hidden 256\nreadyok\n","")]
        with patch.object(r,"run",side_effect=replies) as run:
            opts=r.preflight("engine","net",{"CorrHist":1})
            self.assertEqual(opts["SyzygyPath"],"")
            self.assertIn("setoption name SyzygyPath value \n",run.call_args.kwargs["input"])
        with patch.object(r,"run",return_value=replies[0]):
            with self.assertRaises(ValueError):r.preflight("engine","net",{"SyzygyPath":1})
    def test_regression_labels_are_not_silently_dropped(self):
        from regress import parse_epd
        path=Path(__file__).resolve().parent/"regress"/"positions.epd"
        rows=parse_epd(path)
        self.assertEqual(len(rows),5)
        self.assertEqual(rows[0]["bm"],["Rd8#"])
        self.assertTrue(all(x["bm"] or x["am"] for x in rows))
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"test.epd"
            p.write_text("6k1/5ppp/8/8/8/8/5PPP/3R2K1 w - - bm Rd8#; id \"test\";")
            self.assertEqual(parse_epd(p)[0]["bm"],["Rd8#"])
            p.write_text("6k1/5ppp/8/8/8/8/5PPP/3R2K1 w - - 0 1; id \"test\";")
            with self.assertRaises(ValueError):parse_epd(p)
    def test_worktree_preparation_does_not_change_main(self):
        import subprocess,json
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);repo=root/"repo";repo.mkdir()
            def git(*args):
                return subprocess.run(["git","-C",str(repo),*args],check=True,capture_output=True,text=True).stdout.strip()
            git("init","-b","main");git("config","user.email","fixture@example.invalid");git("config","user.name","fixture")
            (repo/"source.txt").write_text("baseline")
            git("add","source.txt");git("commit","-m","base")
            base=git("rev-parse","HEAD")
            git("switch","-c","candidate")
            (repo/"source.txt").write_text("candidate")
            git("add","source.txt");git("commit","-m","one patch")
            source=git("rev-parse","HEAD");git("switch","main")
            cfg=root/"config.json";cfg.write_text(json.dumps({"candidate_sources":{"avx2":source}}))
            out=root/"isolated"
            with patch.object(r,"CONFIG",cfg):r.prepare_tree(repo,base,"avx2",out)
            self.assertEqual(git("rev-parse","HEAD"),base)
            self.assertEqual((repo/"source.txt").read_text(),"baseline")
            self.assertEqual((out/"source.txt").read_text(),"candidate")
            self.assertEqual(r.read(out/"roadmap-source.json")["source"],source)
    def test_block_patterns(self):
        for x in ("blackthink.exe","python tools/sprt.py","python nnue_datagen_native.py","lichess-bot.py","nnue_train.py"):
            self.assertTrue(r.BLOCK_PATTERN.search(x),x)
if __name__=="__main__":unittest.main()
