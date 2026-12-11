#!/usr/bin/env python3
"""Re-run one calibration anchor whose first run was interrupted by an anchor-engine crash/stall (fastchess stops the tournament without -recover).
The interrupted raw PGN/log are preserved (renamed *.aborted-<timestamp>), the plan command is repeated unchanged plus `-recover` (the crashed game is a
technical game and is excluded with its pair by the tool's audit). Runs after the first calibration pass (run1/DONE), then re-audits and writes DONE2.
usage: n5_calibration_rerun_anchor.py ANCHOR_INDEX"""
import json, os, subprocess, sys, time, datetime as dt
from pathlib import Path
WORK = Path(__file__).resolve().parents[2]
RUN = WORK / "calibration-v12-strong/run1"; PR = WORK / "bt-pr40/tools"; PY = WORK / "lichess-bot/.venv/Scripts/python.exe"
LOG = RUN / "campaign.log"
def log(m):
    s = f"{dt.datetime.now():%H:%M:%S} {m}"; print(s, flush=True)
    with LOG.open("a", encoding="utf-8") as f: f.write(s + "\n")
def archive(path):
    if not path.exists():
        return
    dest = path.with_name(path.name + ".aborted-" + str(time.time_ns()))
    path.rename(dest)


def rerun(i):
    plan = json.loads((RUN / "plan.json").read_text())
    name, cmd = list(plan["commands"].items())[i]
    pgn, lg = RUN / f"anchor-{i}.pgn", RUN / f"anchor-{i}.log"
    anchor_done = RUN / f"anchor-{i}.done"
    done = RUN / "DONE2"
    # Preserve old markers/reports without treating them as current evidence.
    archive(done)
    if not anchor_done.exists():
        archive(pgn)
        archive(lg)
        log(f"rerun {name} with -recover")
        with lg.open("x", encoding="utf-8") as f:
            r = subprocess.run(cmd + ["-recover"], cwd=RUN, stdout=f, stderr=subprocess.STDOUT)
        log(f"{name}: rerun rc={r.returncode}")
        if r.returncode != 0:
            return 1
        anchor_done.write_text("ok")
    else:
        log(f"{name}: already complete; re-audit")
    report = RUN / "strong-report.json"
    archive(report)
    a = subprocess.run([str(PY), str(PR / "n4_strong_calibrate.py"), "audit", str(RUN / "plan.json")],
                       capture_output=True, text=True)
    (RUN / "audit2.out.txt").write_text(a.stdout + a.stderr, encoding="utf-8")
    log(f"audit2 rc={a.returncode}")
    if a.returncode != 0 or not report.is_file():
        return 1
    try:
        result = json.loads(report.read_text(encoding="utf-8"))
        if type(result.get("eligible")) is not bool:
            raise ValueError("missing eligibility decision")
    except (OSError, ValueError, AttributeError) as e:
        log(f"invalid audit report: {e}")
        return 1
    # DONE2 signals completed calibration and audit, not a valid Elo estimate.
    # An ineligible but successfully audited campaign need not block search tests.
    tmp = done.with_suffix(".tmp")
    with tmp.open("w", encoding="utf-8") as f:
        json.dump({"audit_eligible": result["eligible"], "audit_returncode": 0,
                   "anchor": name}, f)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, done)
    log(f"calibration audit complete; eligible={result['eligible']}")
    return 0


if __name__ == "__main__":
    i = int(sys.argv[1])
    while not (RUN / "DONE").exists():
        time.sleep(30)
    sys.exit(rerun(i))
