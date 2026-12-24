#!/usr/bin/env python3
"""Single-option STC SPRTs of the ported S2-S5 search options (claude/n5-search-port) on the deployed net N4b-B1.
Candidate and baseline are the SAME binary (options off = bench-tree-identical to v5 + clock fixes); only one option (group) differs.
3+0.03, paired balanced openings, claim_draw=False, no Syzygy, no pondering, H0 0 / H1 +6 Elo, alpha=beta=0.05. Restartable (per-test done.json).
Waits for the H512 evaluation chain (gate5) to finish. usage: n5_search_sprt.py [name ...]"""
import json, subprocess, importlib.util, datetime as dt, sys, time
from pathlib import Path
here = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("chain", here / "n4_fast_gate_chain.py"); c = importlib.util.module_from_spec(spec); spec.loader.exec_module(c)
c.G = c.OUT / "gate6"; c.LOG = c.G / "chain.log"; c.CUTOFF = dt.datetime.now() + dt.timedelta(hours=20)
ENG = c.WORK / "bt-v5-s/out/bt-v5s-static.exe"
# Fixed order from the owner's audit update (2026-12-11, after the quality release): Futility; move ordering (bad captures below killers, then ContHist and
# CaptHist one at a time); adaptive LMR (improving/history/cut one at a time, no aggressive LMP); QSeeChecks (PR #44), Lazy SMP (PR #36) and the margin
# calibration are separate stages with their own binaries; Correction History (-34.9 Elo on N4 earlier) goes to the very end.
# Order (owner update 2026-12-11, speed-up): the three biggest levers first - Futility (with the FUTILITY-CHECK-001 check protection), BadCaptOrder, Lazy SMP
# (2 vs 1 thread at equal time; on a clear H1 win directly 4 vs 2) - then the remaining candidates; Correction History (-34.9 Elo on N4 earlier) at the very end.
# Wide bounds for the large levers (Futility, SMP): H0 0 / H1 +15 Elo, alpha = beta = 0.05, pentanomial GSPRT (tools/sprt.py, same statistic as fastchess -sprt ... -report penta=true).
# Test tuple: (name, candidate options, engine, baseline options, elo1, concurrency).
SMPE = c.WORK / "bt-v5-smp/out/bt-smpq-static.exe"  # Lazy SMP (own implementation on the v5 line + PR #43 quality release, q43b bucket); PR #36 is a stack on the N4 line
TESTS = [("Futility", [("Futility", 1)], ENG, [], 15, 3),
         ("BadCapt1", [("BadCaptOrder", 1)], ENG, [], 6, 3),
         ("SMP2", [("Threads", 2)], SMPE, [("Threads", 1)], 15, 3),
         ("SMP4", [("Threads", 4)], SMPE, [("Threads", 2)], 15, 2),  # only runs after SMP2 ended with H1 (checked below); 2 games x 6 threads fit the 16 logical CPUs
         ("HistCont", [("HistGravity", 1), ("ContHist", 1)], ENG, [], 6, 3), ("CaptHist", [("CaptHist", 1)], ENG, [], 6, 3),
         ("LmrAdapt", [("LmrAdapt", 1)], ENG, [], 6, 3), ("LmrHist", [("HistGravity", 1), ("LmrHist", 1)], ENG, [], 6, 3), ("LmrCut", [("LmrCut", 1)], ENG, [], 6, 3),
         ("QSeeChecks", [("QSeeChecks", 1)], c.WORK / "bt-v5-qsee/out/bt-qsee-static.exe", [], 6, 3),  # PR #44 d62fe41, own binary, same binary on both sides
         ("BadCapt2", [("BadCaptOrder", 2)], ENG, [], 6, 3), ("HistGravity", [("HistGravity", 1)], ENG, [], 6, 3), ("IIR", [("IIR", 1)], ENG, [], 6, 3),
         ("SEEPrune", [("SEEPrune", 1)], ENG, [], 6, 3), ("Razor", [("Razor", 1)], ENG, [], 6, 3), ("ProbCut", [("ProbCut", 1)], ENG, [], 6, 3),
         ("QDelta", [("QDelta", 1)], ENG, [], 6, 3), ("NodeTM", [("NodeTM", 1)], ENG, [], 6, 3), ("LMP", [("LMP", 1)], ENG, [], 6, 3),
         ("CorrHist", [("CorrHist", 1)], ENG, [], 6, 3),
         ("Singular", [("Singular", 1)], ENG, [], 6, 3)]  # last: B03 (RFP/razor in exclusion nodes) is fixed, but the option stays default-off until the rest of the queue is done
if __name__ == "__main__":
    c.G.mkdir(exist_ok=True)
    gate5 = c.OUT / "gate5/chain.log"
    while not (gate5.exists() and "end H512 eval" in gate5.read_text(encoding="utf-8", errors="replace")): time.sleep(30)
    cal = c.WORK / "calibration-v12-strong/run1/DONE2"  # external calibration runs first, on the least loaded CPU
    while not cal.exists(): time.sleep(30)
    g7 = c.OUT / "gate7/chain.log"  # A3/WDL fixed-node tests (user priority 1+2) run before the time-based option tests
    while not (g7.exists() and "end chain2" in g7.read_text(encoding="utf-8", errors="replace")): time.sleep(30)
    g8 = c.OUT / "gate8/chain.log"  # Codex quality release (PR #43) qualification comes before the option tests
    while not (g8.exists() and "end Q43 SPRTs" in g8.read_text(encoding="utf-8", errors="replace")): time.sleep(30)
    sel = set(sys.argv[1:]); base = [("EvalFile", c.B1), ("Hash", 128)]
    c.log("start search option SPRTs (STC 3+0.03, same binary, one option on)")
    for tst in TESTS:
        name, opts, eng, bopts, elo1, conc = tst
        if sel and name not in sel: continue
        if name == "SMP4":
            d2 = c.G / "opt-SMP2-stc.done.json"
            if not (d2.exists() and "H1" in (json.loads(d2.read_text(encoding="utf-8")).get("verdict") or "")):
                c.log("skip SMP4: SMP2 did not end with a clear H1 accept"); continue
        while (c.WORK / "n5-experiments/PAUSE_SEARCH").exists(): time.sleep(30)  # CPU window handed to another own job (e.g. relabelling); no test is interrupted
        thr = dict(opts).get("Threads")  # every thread count that is tested is preflighted on its own binary
        if thr:  # SMP preflight (real worker count, legal bestmoves, ponderhit, stop); SMP tests are always time based
            pf = c.G / f"smp-preflight-{name}.json"
            rc = subprocess.run([str(c.PY), str(c.REPO / "tools/n5_smp_preflight.py"), str(eng), str(c.B1), str(thr), str(pf)], capture_output=True, text=True).returncode
            c.log(f"smp preflight {name} threads={thr} rc={rc}")
            if rc: continue
        c.sprt(f"opt-{name}-stc", eng, base + opts, eng, base + bopts, ["--tc", "3+0.03"], conc, 600, 0, elo1)
    c.log("end search option SPRTs")
