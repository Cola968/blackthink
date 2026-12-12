#!/usr/bin/env python3
"""N5.1 night sprint: run time-based SPRTs one after another (never concurrently), each candidate against the current best confirmed state.

Usage: n51_sprt_queue.py QUEUE.json [CALIB.json]   -- QUEUE.json = [{"key","cand","cand_opts":{...},"base","base_opts":{...},"pairs","elo0","elo1"}, ...]
Rules (owner's night-sprint contract): 3+0.03, claim_draw off, no Syzygy, no pondering, balanced paired openings, concurrency = safe_concurrency from the calibration file (default 3, max 4),
bounds fixed BEFORE the run in the queue file, <= 500 pairs (1000 games) per candidate. Results: n51-night-2026-12-12/sprt/<key>.*
A queue entry whose <key>.done.json exists is skipped (restartable)."""
import datetime as dt, importlib.util, json, subprocess, sys, time
from pathlib import Path
here = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("chain", here / "n4_fast_gate_chain.py"); c = importlib.util.module_from_spec(spec); spec.loader.exec_module(c)
OUT = c.WORK / "n51-night-2026-12-12"; G = OUT / "sprt"; G.mkdir(parents=True, exist_ok=True)
c.G = G; c.LOG = G / "chain.log"; c.CUTOFF = dt.datetime.now().replace(hour=9, minute=50, second=0) + dt.timedelta(days=1 if dt.datetime.now().hour >= 10 else 0)
def busy():  # never run next to another timed test (the Codex SPRT)
    s = subprocess.run(["tasklist", "/FO", "CSV"], capture_output=True, text=True).stdout.lower()
    return "n5.exe" in s or "sprt_cr2" in s
quiet = 0
while quiet < 3:  # three consecutive idle observations, 20 s apart
    quiet = 0 if busy() else quiet + 1; time.sleep(20)
CONC = 3
if len(sys.argv) > 2 and Path(sys.argv[2]).exists(): CONC = min(4, int(json.loads(Path(sys.argv[2]).read_text())["safe_concurrency"]))
c.log(f"queue start, concurrency {CONC}")
for t in json.loads(Path(sys.argv[1]).read_text(encoding="utf-8-sig")):
    assert t["pairs"] <= 500, "owner limit: at most 1000 games per candidate"
    c.sprt(t["key"], t["cand"], list(t["cand_opts"].items()), t["base"], list(t["base_opts"].items()), ["--tc", "3+0.03"], CONC, t["pairs"], t["elo0"], t["elo1"])
c.log("queue end")
