#!/usr/bin/env python3
"""H512 (scratch, N4 recipe, same pack as N4) vs N4 H256 and vs N4b-B1: fixed-node (per-node strength) and 3+0.03 (per-time).
Same static v5 engine for both sides; claim_draw=False, no Syzygy, no pondering (tools/sprt.py)."""
import importlib.util, datetime as dt
from pathlib import Path
here = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("chain", here / "n4_fast_gate_chain.py"); c = importlib.util.module_from_spec(spec); spec.loader.exec_module(c)
c.G = c.OUT / "gate5"; c.LOG = c.G / "chain.log"; c.CUTOFF = dt.datetime.now() + dt.timedelta(hours=8)
ENG = c.WORK / "bt-v5-clean/out/bt-v5-static.exe"
H512 = c.WORK / "n5-experiments/h512-d2clean/h512-d2clean.bnn"
if __name__ == "__main__":
    c.G.mkdir(exist_ok=True)
    o = lambda n: [("EvalFile", n), ("Hash", 128)]
    c.log("start H512 eval")
    c.sprt("h512-vs-n4-100k", ENG, o(H512), ENG, o(c.N4), ["--nodes", "100000"], 3, 400, 0, 8)
    c.sprt("h512-vs-b1-100k", ENG, o(H512), ENG, o(c.B1), ["--nodes", "100000"], 3, 400, 0, 8)
    c.sprt("h512-vs-b1-stc", ENG, o(H512), ENG, o(c.B1), ["--tc", "3+0.03"], 3, 400, 0, 8)
    c.log("end H512 eval")
