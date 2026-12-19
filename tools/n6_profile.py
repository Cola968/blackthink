#!/usr/bin/env python3
"""N6 profiling: single-thread NPS and per-feature node/time table (fixed depth, Hash 16, 1 thread).
usage: n6_profile.py --exe E --net N [--mode nps|features|both] [--depth 9] [--reps 3] [--features IIR=1,Singular=1,...]
  nps      : 12 FENs at fixed depth, each FEN repeated --reps times, median time/nodes per FEN; prints per-FEN rows + total NPS
  features : baseline plus every 'Option=value' of --features (default list: every spin/check option of the exe is NOT toggled
             automatically; pass --features, or use --features auto = the known search feature switches that exist in 'uci').
             Prints nodes, time, NPS and delta vs baseline (nodes and time, summed over the 12 FENs, median of reps).
Numbers are only meaningful on an idle machine; the tool prints the load note. Timeouts kill the engine."""
import argparse, statistics, sys, time
sys.path.insert(0, __import__("os").path.dirname(__file__))
from n6_qa import Engine, start, search, FENS  # noqa: E402

PROF_FENS = [FENS[i] for i in (0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 12, 16)]  # 12 positions: opening, middlegame, tactics, endgames
AUTO = ["IIR=1", "TTEval=1", "TTEval=2", "ImprovingFallback=1", "RFPImp=1", "FutLmr=1", "HistPrune=1", "LmrAdapt=1", "ContHist=1",
        "LmrHist=1", "BadCaptOrder=1", "Singular=1", "ProbCut=1", "LMP=1", "LmrCut=1", "Razor=1", "QDelta=1", "LiteLegal=1", "QStaleLazy=1"]


def measure(e, depth, reps, timeout):
    """returns [(fen, median_nodes, median_ms)] ; time measured around the search (wall clock)"""
    rows = []
    for f in PROF_FENS:
        ns, ts = [], []
        for _ in range(reps):
            t = time.perf_counter(); _, _, n = search(e, f, f"go depth {depth}", timeout); ts.append((time.perf_counter() - t) * 1000); ns.append(n)
        rows.append((f, statistics.median(ns), statistics.median(ts)))
    return rows


def run_cfg(exe, net, opts, depth, reps, timeout):
    e, hdr = start(exe, net)
    try:
        names = {l.split(" type ")[0][12:] for l in hdr if l.startswith("option name ")}
        for o in opts:
            k, v = o.split("=")
            if k not in names: raise KeyError(f"option {k} not in engine")
            e.send(f"setoption name {k} value {v}")
        e.send("isready"); e.wait_for("readyok", 20)
        return measure(e, depth, reps, timeout)
    finally:
        e.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--exe", required=True); ap.add_argument("--net", required=True)
    ap.add_argument("--mode", default="both"); ap.add_argument("--depth", type=int, default=9)
    ap.add_argument("--reps", type=int, default=3); ap.add_argument("--features", default="auto"); ap.add_argument("--timeout", type=float, default=60)
    a = ap.parse_args()
    print("NOTE: wall-clock numbers; valid only if the machine is idle (other jobs running => noisy/lower NPS).")
    base = run_cfg(a.exe, a.net, [], a.depth, a.reps, a.timeout)
    bn = sum(r[1] for r in base); bt = sum(r[2] for r in base)
    if a.mode in ("nps", "both"):
        print(f"\n== single-thread NPS, depth {a.depth}, median of {a.reps} ==")
        for f, n, t in base: print(f"{n:>9.0f} nodes {t:>8.1f} ms {n / t * 1000:>10.0f} nps  {f}")
        print(f"TOTAL {bn:.0f} nodes {bt:.0f} ms  NPS {bn / bt * 1000:.0f}")
    if a.mode in ("features", "both"):
        feats = AUTO if a.features == "auto" else [x for x in a.features.split(",") if x]
        print(f"\n== feature table, depth {a.depth} (sum over {len(PROF_FENS)} FENs, median of {a.reps}) ==")
        print(f"{'option':<26}{'nodes':>10}{'d.nodes%':>10}{'ms':>9}{'d.time%':>9}{'nps':>10}")
        print(f"{'(baseline)':<26}{bn:>10.0f}{0:>10.1f}{bt:>9.0f}{0:>9.1f}{bn / bt * 1000:>10.0f}")
        for o in feats:
            try:
                r = run_cfg(a.exe, a.net, [o], a.depth, a.reps, a.timeout)
            except KeyError as ex:
                print(f"{o:<26} skipped ({ex})"); continue
            except Exception as ex:
                print(f"{o:<26} ERROR {ex!r}"); continue
            n = sum(x[1] for x in r); t = sum(x[2] for x in r)
            print(f"{o:<26}{n:>10.0f}{(n / bn - 1) * 100:>10.1f}{t:>9.0f}{(t / bt - 1) * 100:>9.1f}{n / t * 1000:>10.0f}")


if __name__ == "__main__":
    main()
