#!/usr/bin/env python3
"""Fixed-node (clock-free) SPRTs for the A3-H256 control and the WDL arms, run at concurrency 2 next to the calibration (fixed-node results do not
depend on CPU speed). Same engine binary (bt-v5a3, A2 trees identical to ec6316c) on both sides, claim_draw=False, no Syzygy, no pondering."""
import importlib.util, datetime as dt, time
from pathlib import Path
here = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("chain", here / "n4_fast_gate_chain.py"); c = importlib.util.module_from_spec(spec); spec.loader.exec_module(c)
c.G = c.OUT / "gate7"; c.LOG = c.G / "chain.log"; c.CUTOFF = dt.datetime.now() + dt.timedelta(hours=12)
ENG = c.WORK / "bt-v5-a3/out/bt-v5a3-static.exe"; E = c.WORK / "n5-experiments"


def o(n): return [("EvalFile", n), ("Hash", 128)]


def wait(p):
    while not p.exists(): time.sleep(30)


if __name__ == "__main__":
    c.G.mkdir(exist_ok=True); c.log("start chain2")
    a3 = E / "a3-h256-d2clean/a3-h256-d2clean.bnn"; wait(a3)
    c.sprt("a3-vs-n4-100k", ENG, o(a3), ENG, o(c.N4), ["--nodes", "100000"], 2, 400, 0, 8)
    c.sprt("a3-vs-b1-100k", ENG, o(a3), ENG, o(c.B1), ["--nodes", "100000"], 2, 400, 0, 8)
    W = E / "wdl-ablation"
    for arm in ("wdl-00", "wdl-15", "wdl-25"):
        wait(W / f"{arm}.bnn")
        c.sprt(f"{arm}-vs-b1-100k", ENG, o(W / f"{arm}.bnn"), ENG, o(c.B1), ["--nodes", "100000"], 2, 400, 0, 8)
    for arm in ("wdl-15", "wdl-25"):
        c.sprt(f"{arm}-vs-wdl00-100k", ENG, o(W / f"{arm}.bnn"), ENG, o(W / "wdl-00.bnn"), ["--nodes", "100000"], 2, 400, 0, 8)
    c.log("end chain2")
