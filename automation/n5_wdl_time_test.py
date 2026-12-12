#!/usr/bin/env python3
"""Owner's N5 step 2: ONE time-based WDL test, wdl-15 vs wdl-00 at 3+0.03 (same engine binary, only the net differs; wdl-15 vs B1 is dropped as redundant).
Gate: the byte-26 audit (n5-experiments/byte26-audit-armD.json) must have found no mismatch; otherwise the test is skipped and wdl-lambda stays 0.0.
H0 0 / H1 +6 Elo, alpha=beta=0.05, claim_draw off, no Syzygy, no ponder, balanced openings, concurrency 3. Writes gate9/decision.json."""
import json, importlib.util, datetime as dt, time
from pathlib import Path
here = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("chain", here / "n4_fast_gate_chain.py"); c = importlib.util.module_from_spec(spec); spec.loader.exec_module(c)
c.G = c.OUT / "gate9"; c.LOG = c.G / "chain.log"; c.CUTOFF = dt.datetime.now() + dt.timedelta(hours=6); c.G.mkdir(exist_ok=True)
EXP = c.WORK / "n5-experiments"; ENG = c.WORK / "bt-v5-s/out/bt-v5s-static.exe"; WDL = EXP / "wdl-ablation"
a = EXP / "byte26-audit-armD.json"
while not a.exists(): time.sleep(20)
rep = json.loads(a.read_text()); dec = {"byte26_audit": {k: rep[k] for k in ("rows_audited", "rows_compared", "mismatches_vs_raw_game_result", "verdict")}}
if rep["mismatches_vs_raw_game_result"] != 0:
    dec.update(wdl_lambda=0.0, reason="byte-26 audit found mismatches"); c.log("byte-26 audit failed: wdl-lambda stays 0.0, time test skipped")
else:
    c.log("byte-26 audit clean; start wdl-15 vs wdl-00 time test")
    c.sprt("wdl15-vs-wdl00-stc", ENG, [("EvalFile", WDL / "wdl-15.bnn"), ("Hash", 128)], ENG, [("EvalFile", WDL / "wdl-00.bnn"), ("Hash", 128)], ["--tc", "3+0.03"], 3, 600, 0, 6)
    d = json.loads((c.G / "wdl15-vs-wdl00-stc.done.json").read_text()); v = d.get("verdict") or ""
    dec.update(time_test=d, wdl15_confirmed=("H1 accepted" in v), wdl_lambda=0.15 if "H1 accepted" in v else 0.0)
(c.G / "decision.json").write_text(json.dumps(dec, indent=1)); c.log("decision: " + json.dumps({k: dec[k] for k in ("wdl_lambda",)}))
