#!/usr/bin/env python3
"""Independent SPRT acceptance of an SPSA result: final theta (from the state file) as candidate options vs the unchanged defaults, same binary and net,
on the CONFIRM opening set (SPSA tuned on balanced_8ply.txt), H0 0 / H1 +10, alpha = beta = 0.05, restart-safe via sprt.py --state.
  spsa_accept.py --engine BIN --net NET --state spsa_state.json --tc 3+0.03 --out accept_dir [--defaults defaults.json]
Only parameters whose rounded theta differs from the default (params.json "start") become candidate options; if none differs, nothing is tested.
SPSA never adopts anything by itself: a parameter set counts as accepted only if this SPRT ends H1 and the usual replication (10+0.1) agrees."""
import argparse
import json
import subprocess
import sys
from pathlib import Path


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--engine", required=True)
    ap.add_argument("--net", required=True)
    ap.add_argument("--state", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--tc")
    ap.add_argument("--nodes", type=int)
    ap.add_argument("--openings", default="tools/openings/balanced_8ply_confirm.txt")
    ap.add_argument("--concurrency", type=int, default=3)
    a = ap.parse_args()
    if (a.tc is None) == (a.nodes is None):
        ap.error("exactly one of --tc / --nodes")
    st = json.loads(a.state.read_text())
    diff = {p["name"]: int(round(t)) for p, t in zip(st["params"], st["theta"]) if int(round(t)) != int(p["start"])}
    a.out.mkdir(parents=True, exist_ok=True)
    (a.out / "theta.json").write_text(json.dumps({"k": st["k"], "theta": {p["name"]: round(t, 2) for p, t in zip(st["params"], st["theta"])}, "candidate_options": diff}, indent=1))
    if not diff:
        print("theta equals the defaults after rounding: nothing to test")
        return 0
    cand = ["--cand-opt", f"EvalFile={a.net}"] + [x for k, v in diff.items() for x in ("--cand-opt", f"{k}={v}")]
    cmd = [sys.executable, str(Path(__file__).resolve().parent / "sprt.py"), "--candidate", a.engine, "--baseline", a.engine, *cand,
           "--base-opt", f"EvalFile={a.net}", "--openings", a.openings, "--concurrency", str(a.concurrency),
           "--state", str(a.out / "sprt.state.jsonl"), "--pgn", str(a.out / "sprt.pgn")]
    cmd += ["--tc", a.tc] if a.tc else ["--nodes", str(a.nodes)]
    print(" ".join(cmd), flush=True)
    return subprocess.call(cmd, stdout=open(a.out / "sprt.txt", "a"), stderr=subprocess.STDOUT)


if __name__ == "__main__":
    sys.exit(main())
