#!/usr/bin/env python3
"""Restart-safe queue of search-heuristic SPRTs on a fixed net (docs/V0.5/STRENGTH-PLAN.md Amendment 4 / N3-PLAN §8).

Candidate and baseline are the SAME binary and the SAME net; the candidate differs only by UCI options (all defaults = V0.4 search).
One SPRT after the other (timing-sensitive jobs never overlap). Each SPRT keeps its own state/log in <logdir>; a finished test
(`verdict:` line) is skipped on a rerun, an interrupted one resumes from its state file.

  search_queue.py --engine BIN --net NET --tag N2 --logdir DIR  [--tc 3+0.03 | --nodes 5000] [--openings FILE] [--max-pairs 400] NAME [NAME ...]
NAMEs are the candidates of CANDIDATES below (or group names). Nothing here decides adoption: rules are in the plans.
"""
import argparse
import subprocess
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
PY = sys.executable

# Dependencies found by code review (src/search.cpp): the continuation-history tables are only UPDATED in the HistGravity branch, so `ContHist=1` alone is a no-op;
# LmrHist reads history+continuation scores. The S2 candidates are therefore cumulative as in the V0.4 development (hist -> cont -> lmr-hist), CorrHist and LmrAdapt are independent.
CANDIDATES = {  # one factor at a time (values frozen in STRENGTH-PLAN Amendment 4)
    "HistGravity": ["HistGravity=1"], "Cont": ["HistGravity=1", "ContHist=1"], "LmrHist": ["HistGravity=1", "LmrHist=1"],
    "ContLmrHist": ["HistGravity=1", "ContHist=1", "LmrHist=1"], "CorrHist": ["CorrHist=1"], "LmrAdapt": ["LmrAdapt=1"],
    "RFPMargin60": ["RFPMargin=60"], "RFPMargin100": ["RFPMargin=100"], "RFPDepth4": ["RFPDepth=4"], "RFPDepth8": ["RFPDepth=8"],
    "NMPBase2": ["NMPBase=2"], "NMPBase4": ["NMPBase=4"], "NMPDiv4": ["NMPDiv=4"], "NMPDiv8": ["NMPDiv=8"],
    "LMRBase50": ["LMRBase=50"], "LMRBase100": ["LMRBase=100"], "LMRDiv175": ["LMRDiv=175"], "LMRDiv275": ["LMRDiv=275"],
}
# S3 (docs/V0.5/N3-SEARCH.md): techniques the V0.4 search lacks; one factor each, then the cumulative bundle
CANDIDATES.update({"IIR": ["IIR=1"], "LMP": ["LMP=1"], "Futility": ["Futility=1"], "SEEPrune": ["SEEPrune=1"], "Razor": ["Razor=1"],
                   "S3all": ["IIR=1", "LMP=1", "Futility=1", "SEEPrune=1", "Razor=1"]})
S2 = ["HistGravity", "Cont", "LmrHist", "ContLmrHist", "CorrHist", "LmrAdapt"]
S3 = ["IIR", "LMP", "Futility", "SEEPrune", "Razor", "S3all"]
CANDIDATES.update({"Singular": ["Singular=1"], "ProbCut": ["ProbCut=1"], "S4all": ["Singular=1", "ProbCut=1"]})
S4 = ["Singular", "ProbCut", "S4all"]
CANDIDATES.update({"CaptHist": ["CaptHist=1"], "LmrCut": ["LmrCut=1"], "S5all": ["CaptHist=1", "LmrCut=1"]})
CANDIDATES.update({"LmrFrac": ["LmrFrac=1"], "Hindsight": ["Hindsight=1"]})
S5 = ["CaptHist", "LmrCut", "S5all", "LmrFrac", "Hindsight"]
GROUPS = {"S2": S2, "S3": S3, "S4": S4, "S5": S5, "S": [k for k in CANDIDATES if k not in S2 and k not in S3 and k not in S4 and k not in S5]}


def expand(names):
    out = []
    for n in names:
        if n in GROUPS:
            out += GROUPS[n]
        elif n in CANDIDATES:
            out.append(n)
        elif "=" in n:  # ad-hoc: NAME=Opt1=V,Opt2=V is not supported; use a combo spelled Opt=V+Opt=V
            out.append(n)
        else:
            raise SystemExit(f"unknown candidate {n}")
    return out


def opts_of(name):
    return CANDIDATES.get(name) or name.split("+")  # combos: "HistGravity=1+ContHist=1"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--engine", required=True)
    ap.add_argument("--net", required=True)
    ap.add_argument("--tag", required=True, help="net/series label used in log names, e.g. N2")
    ap.add_argument("--logdir", required=True, type=Path)
    ap.add_argument("--openings", default="tools/openings/balanced_8ply.txt")
    ap.add_argument("--open-tag", default="")
    ap.add_argument("--tc", default=None)
    ap.add_argument("--nodes", type=int, default=None)
    ap.add_argument("--max-pairs", type=int, default=400)
    ap.add_argument("--concurrency", type=int, default=3)
    ap.add_argument("--elo1", type=float, default=10.0)
    ap.add_argument("names", nargs="+")
    a = ap.parse_args()
    a.logdir.mkdir(parents=True, exist_ok=True)
    mode = f"n{a.nodes}" if a.nodes else (a.tc or "3+0.03").replace("+", "p")
    for name in expand(a.names):
        stem = f"{a.tag}_{name.replace('=', '').replace('+', '_')}_{mode}{('_' + a.open_tag) if a.open_tag else ''}"
        logf = a.logdir / f"{stem}.txt"
        if logf.exists() and any(l.startswith("verdict:") for l in open(logf)):
            print(f"{stem}: done, skipped", flush=True)
            continue
        cmd = [PY, "tools/sprt.py", "--candidate", a.engine, "--baseline", a.engine, "--state", a.logdir / f"{stem}.state.jsonl",
               "--pgn", a.logdir / f"{stem}.pgn", "--concurrency", a.concurrency, "--min-pairs", 30, "--openings", a.openings,
               "--max-pairs", a.max_pairs, "--elo0", 0, "--elo1", a.elo1, "--cand-opt", f"EvalFile={a.net}", "--base-opt", f"EvalFile={a.net}",
               "--checkpoint-every", 5, "--checkpoint-cmd", REPO / "tools/chain/state_sync.sh"]
        cmd += ["--nodes", a.nodes] if a.nodes else ["--tc", a.tc or "3+0.03"]
        for o in opts_of(name):
            cmd += ["--cand-opt", o]
        cmd = [str(c) for c in cmd]
        print(time.strftime("%H:%M:%S ") + "$ " + " ".join(cmd), flush=True)
        with open(logf, "a") as f:
            f.write(f"--- (re)start {time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())}\n")
            f.flush()
            rc = subprocess.call(cmd, stdout=f, stderr=subprocess.STDOUT, cwd=REPO)
        if rc:
            raise SystemExit(f"{stem}: sprt.py exited with {rc}")


if __name__ == "__main__":
    main()
