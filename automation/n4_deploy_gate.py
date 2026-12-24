#!/usr/bin/env python3
"""Confirmation SPRTs for the exact deployment artifact (static v5 + N4b), reusing helpers of n4_fast_gate_chain."""
import importlib.util, sys
from pathlib import Path
here = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("chain", here / "n4_fast_gate_chain.py"); c = importlib.util.module_from_spec(spec); spec.loader.exec_module(c)
import datetime as dt
c.G = c.OUT / "gate2"; c.LOG = c.G / "chain.log"; c.CUTOFF = dt.datetime(2026, 12, 11, 5, 15)
STATIC = c.WORK / "bt-v5-clean/out/bt-v5-static.exe"
if __name__ == "__main__":
    c.G.mkdir(exist_ok=True)
    stc = ["--tc", "3+0.03"]
    c.log("deploy gate start")
    # exact deployment artifact + N4b seed 1 vs frozen N4 on the engine that produced the original evidence
    c.sprt("deploy-static-B1-vs-N4-stc", STATIC, [("EvalFile", c.B1), ("Hash", 128)], c.V5, [("EvalFile", c.N4), ("Hash", 128)], stc, 6, 400, 0, 5)
    c.sprt("B2-vs-N4-stc", c.V5, [("EvalFile", c.B2), ("Hash", 128)], c.V5, [("EvalFile", c.N4), ("Hash", 128)], stc, 6, 400, 0, 5)
    c.log("deploy gate end")
