#!/usr/bin/env python3
"""Restart-safe queue of search-heuristic SPRTs on a fixed net (docs/V0.5/STRENGTH-PLAN.md Amendment 4 / N3-PLAN Â§8).

Candidate and baseline are the SAME binary and the SAME net; the candidate differs only by UCI options (all defaults = V0.4 search).
One SPRT after the other (timing-sensitive jobs never overlap). Each SPRT keeps its own state/log in <logdir>; a finished test
(`verdict:` line) is skipped on a rerun, an interrupted one resumes from its state file.

  search_queue.py --engine BIN --net NET --tag N2 --logdir DIR  [--tc 3+0.03 | --nodes 5000] [--openings FILE] [--max-pairs 400] NAME [NAME ...]
NAMEs are the candidates of CANDIDATES below (or group names). Nothing here decides adoption: rules are in the plans.
"""
import argparse
import hashlib
import re
import subprocess
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
PY = sys.executable

# Dependencies found by code review (src/search.cpp): the continuation-history tables are only UPDATED in the HistGravity branch, so `ContHist=1` alone is a no-op;
# LmrHist reads history+continuation scores. The S2 candidates are therefore cumulative as in the V0.4 development (hist -> cont -> lmr-hist), CorrHist and LmrAdapt are independent.
CANDIDATES = {  # one factor at a time (values frozen in STRENGTH-PLAN Amendment 4)
    "NoHistGravity": ["HistGravity=0"], "Cont": ["HistGravity=1", "ContHist=1"], "Cont4": ["HistGravity=1", "ContHist=1", "ContHist4=1"], "LmrHist": ["HistGravity=1", "LmrHist=1"],
    "ContLmrHist": ["HistGravity=1", "ContHist=1", "LmrHist=1"], "CorrHist": ["CorrHist=1"], "CorrMinorOnCorrHist": ["CorrHist=1", "CorrMinor=1"], "CorrMajorOnCorrHist": ["CorrHist=1", "CorrMajor=1"], "CorrCont2OnCorrHist": ["CorrHist=1", "CorrCont2=1"], "LmrAdapt": ["LmrAdapt=1"],
    "NodeTM": ["NodeTM=1"], "TM07": ["TM07=1"],
    "RFPMargin60": ["RFPMargin=60"], "RFPMargin100": ["RFPMargin=100"], "RFPDepth4": ["RFPDepth=4"], "RFPDepth8": ["RFPDepth=8"],
    "NMPBase2": ["NMPBase=2"], "NMPBase4": ["NMPBase=4"], "NMPDiv4": ["NMPDiv=4"], "NMPDiv8": ["NMPDiv=8"],
    "LMRBase50": ["LMRBase=50"], "LMRBase100": ["LMRBase=100"], "LMRDiv175": ["LMRDiv=175"], "LMRDiv275": ["LMRDiv=275"],
}
S2 = ["NoHistGravity", "Cont", "Cont4", "LmrHist", "ContLmrHist", "CorrHist", "LmrAdapt"]
TIME_ONLY = {"NodeTM", "TM07"}
GROUPS = {"S2": S2, "TIME": sorted(TIME_ONLY), "S": [k for k in CANDIDATES if k not in S2 and k not in TIME_ONLY]}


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


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def validate_mode(names, nodes):
    options = [opt for name in names for opt in opts_of(name)]
    if nodes and any(name in TIME_ONLY for name in names):
        raise ValueError("NodeTM and TM07 are clock-management tests; pass --tc, not --nodes")
    if nodes and any(opt in ("NodeTM=1", "TM07=1") for opt in options):
        raise ValueError("NodeTM and TM07 are clock-management tests; pass --tc, not --nodes")


def parse_uci_options(output):
    """Return case-insensitive UCI option specs; reject an incomplete handshake."""
    if not any(line.strip() == "uciok" for line in output.splitlines()):
        raise ValueError("engine UCI probe did not return uciok")
    specs = {}
    for line in output.splitlines():
        line = line.strip()
        if not line.startswith("option name ") or " type " not in line:
            continue
        name, tail = line[len("option name "):].split(" type ", 1)
        kind = tail.split(None, 1)[0].casefold()
        spec = {"name": name, "type": kind, "line": line}
        if kind == "spin":
            bounds = re.search(r"\bmin (-?\d+)\s+max (-?\d+)\b", tail)
            if bounds:
                spec["min"], spec["max"] = int(bounds.group(1)), int(bounds.group(2))
        if kind == "combo":
            spec["vars"] = re.findall(r"\bvar (.+?)(?=\s+var |$)", tail)
        specs[name.casefold()] = spec
    return specs


def validate_uci_assignments(specs, assignments):
    """Fail closed if any requested UCI option/value is not declared by this binary."""
    for assignment in assignments:
        if "=" not in assignment:
            raise ValueError(f"UCI assignment must be NAME=VALUE: {assignment}")
        name, value = assignment.split("=", 1)
        spec = specs.get(name.casefold())
        if spec is None:
            raise ValueError(f"engine does not declare UCI option {name!r}")
        if name != spec["name"]:
            raise ValueError(f"UCI option {name!r} must use the exact advertised spelling {spec['name']!r}")
        if spec["type"] == "spin":
            try:
                number = int(value)
            except ValueError as exc:
                raise ValueError(f"{name} requires an integer value, got {value!r}") from exc
            if "min" in spec and not spec["min"] <= number <= spec["max"]:
                raise ValueError(f"{name}={number} is outside [{spec['min']}, {spec['max']}]")
        elif spec["type"] == "check" and value.casefold() not in ("true", "false"):
            raise ValueError(f"{name} requires true/false, got {value!r}")
        elif spec["type"] == "combo" and value not in spec.get("vars", []):
            raise ValueError(f"{name}={value!r} is not one of {spec.get('vars', [])}")
    enabled = {a.split("=", 1)[0]: a.split("=", 1)[1].casefold() for a in assignments}
    dimensions = ("CorrMinor", "CorrMajor", "CorrCont2")
    if any(enabled.get(name) == "1" for name in dimensions) and enabled.get("CorrHist") != "1":
        raise ValueError("CorrMinor/CorrMajor/CorrCont2 require CorrHist=1; otherwise the correction path is inactive")


def probe_uci_options(engine):
    """Start only the selected engine, request UCI declarations, and exit."""
    proc = subprocess.run(
        [str(engine)], input="uci\nquit\n", text=True, capture_output=True,
        timeout=8, cwd=REPO,
    )
    if proc.returncode != 0:
        raise ValueError(f"UCI option probe exited with {proc.returncode}: {proc.stderr[-500:]}")
    return parse_uci_options(proc.stdout)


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
    ap.add_argument("--dry-run", action="store_true", help="print the first command without starting a match")
    ap.add_argument("names", nargs="+")
    a = ap.parse_args()
    requested = expand(a.names)
    try:
        validate_mode(requested, a.nodes)
        declared = probe_uci_options(a.engine)
        assignments = [f"EvalFile={a.net}", "Threads=1", "Hash=128", "Move Overhead=0", "Ponder=false"]
        assignments.extend(opt for candidate in requested for opt in opts_of(candidate))
        validate_uci_assignments(declared, assignments)
    except (ValueError, subprocess.TimeoutExpired) as exc:
        ap.error(f"UCI option preflight failed: {exc}")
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
               "--max-pairs", a.max_pairs, "--elo0", 0, "--elo1", a.elo1, "--cand-opt", f"EvalFile={a.net}", "--base-opt", f"EvalFile={a.net}"]
        for opt in ("Threads=1", "Hash=128", "Move Overhead=0", "Ponder=false"):
            cmd += ["--cand-opt", opt, "--base-opt", opt]
        cmd += ["--nodes", a.nodes] if a.nodes else ["--tc", a.tc or "3+0.03"]
        for o in opts_of(name):
            cmd += ["--cand-opt", o]
        cmd = [str(c) for c in cmd]
        print(time.strftime("%H:%M:%S ") + "$ " + " ".join(cmd), flush=True)
        if a.dry_run:
            print(f"sha256 engine={sha256(a.engine)} net={sha256(a.net)} openings={sha256(a.openings)}")
            return
        with open(logf, "a") as f:
            f.write(f"--- (re)start {time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())}\n")
            f.write(f"sha256 engine={sha256(a.engine)} net={sha256(a.net)} openings={sha256(a.openings)}\n")
            chosen = [f"EvalFile={a.net}", "Threads=1", "Hash=128", "Move Overhead=0", "Ponder=false", *opts_of(name)]
            f.write("uci_options=" + " | ".join(chosen) + "\n")
            f.write("uci_declarations=" + " | ".join(declared[x.split("=", 1)[0].casefold()]["line"] for x in chosen) + "\n")
            f.flush()
            rc = subprocess.call(cmd, stdout=f, stderr=subprocess.STDOUT, cwd=REPO)
        if rc:
            raise SystemExit(f"{stem}: sprt.py exited with {rc}")


if __name__ == "__main__":
    main()

