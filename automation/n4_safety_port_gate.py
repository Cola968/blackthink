#!/usr/bin/env python3
"""Non-regression SPRT: v5 + ported safety fixes vs plain static v5 (both with N4b-B1). Waits for the deploy gate to finish."""
import importlib.util, time, datetime as dt
from pathlib import Path
here = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("chain", here / "n4_fast_gate_chain.py"); c = importlib.util.module_from_spec(spec); spec.loader.exec_module(c)
c.G = c.OUT / "gate3"; c.LOG = c.G / "chain.log"; c.CUTOFF = dt.datetime(2026, 12, 11, 5, 30)
PORT = c.WORK / "bt-v5-safety/out/bt-v5s-static.exe"; BASE = c.WORK / "bt-v5-clean/out/bt-v5-static.exe"
if __name__ == "__main__":
    c.G.mkdir(exist_ok=True)
    prev = c.OUT / "gate2/chain.log"
    while dt.datetime.now() < c.CUTOFF and "gate end" not in (prev.read_text(errors="replace") if prev.exists() else ""):
        time.sleep(20)
    c.log("safety port gate start")
    o = [("EvalFile", c.B1), ("Hash", 128)]
    c.sprt("port-vs-plain-v5-stc", PORT, o, BASE, o, ["--tc", "3+0.03"], 6, 600, -10, 0)
    c.log("safety port gate end")
