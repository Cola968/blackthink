#!/usr/bin/env python3
"""Fixed-node (clock-free) non-regression SPRT of the v5 safety port vs plain v5, both with N4b-B1. Separates strength from the port's ~3% NPS cost."""
import importlib.util, time, datetime as dt
from pathlib import Path
here = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("chain", here / "n4_fast_gate_chain.py"); c = importlib.util.module_from_spec(spec); spec.loader.exec_module(c)
c.G = c.OUT / "gate4"; c.LOG = c.G / "chain.log"; c.CUTOFF = dt.datetime.now() + dt.timedelta(hours=3)
PORT = c.WORK / "bt-v5-safety/out/bt-v5s-static.exe"; BASE = c.WORK / "bt-v5-clean/out/bt-v5-static.exe"
if __name__ == "__main__":
    c.G.mkdir(exist_ok=True); probe = c.WORK / "n5-experiments/probe-mate16.json"
    while not probe.exists(): time.sleep(15)
    o = [("EvalFile", c.B1), ("Hash", 128)]
    c.log("start fixed-node port gate")
    c.sprt("port-vs-v5-100k", PORT, o, BASE, o, ["--nodes", "100000"], 3, 800, -5, 0)
    c.log("end fixed-node port gate")
