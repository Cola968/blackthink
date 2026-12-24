#!/usr/bin/env python3
"""Codex quality release (PR #43 head 60b780c, includes 898d1e2 'rule-50 clock in transposition identity') against the deployed ec6316c build, same net N4b-B1.
  q43   = PR #43 as is (exact halfmove clock in every TT entry)
  q43b  = same + bucketed clock (shared below halfmove 64, exact from 64) so the tree equals ec6316c outside real 50-move situations
Non-inferiority style bounds (elo0 -8 / elo1 0): the corrections are safety fixes, they must not cost strength.
Time-based (3+0.03, concurrency 3, claim_draw False, no Syzygy, no pondering). Starts after the fixed-node chain 'end chain2'."""
import importlib.util, datetime as dt, time
from pathlib import Path
here = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("chain", here / "n4_fast_gate_chain.py"); c = importlib.util.module_from_spec(spec); spec.loader.exec_module(c)
c.G = c.OUT / "gate8"; c.LOG = c.G / "chain.log"; c.CUTOFF = dt.datetime.now() + dt.timedelta(hours=24)
BASE = c.WORK / "bt-v5-audit/out/bt-v5a-static.exe"; Q = c.WORK / "bt-v5-q43/out/bt-q43-static.exe"; QB = c.WORK / "bt-v5-q43/out/bt-q43b-static.exe"
opt = [("EvalFile", c.B1), ("Hash", 128)]
if __name__ == "__main__":
    c.G.mkdir(exist_ok=True)
    g7 = c.OUT / "gate7/chain.log"
    while not (g7.exists() and "end chain2" in g7.read_text(encoding="utf-8", errors="replace")): time.sleep(30)
    c.log("start Q43 SPRTs")
    c.sprt("q43b-vs-ec6316c-stc", QB, opt, BASE, opt, ["--tc", "3+0.03"], 3, 600, -8, 0)
    c.sprt("q43-vs-ec6316c-stc", Q, opt, BASE, opt, ["--tc", "3+0.03"], 3, 600, -8, 0)
    c.log("end Q43 SPRTs")
