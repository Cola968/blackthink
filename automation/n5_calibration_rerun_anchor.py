#!/usr/bin/env python3
"""Re-run one calibration anchor whose first run was interrupted by an anchor-engine crash/stall (fastchess stops the tournament without -recover).
The interrupted raw PGN/log are preserved (renamed *.aborted-1), the plan command is repeated unchanged plus `-recover` (the crashed game is a
technical game and is excluded with its pair by the tool's audit). Runs after the first calibration pass (run1/DONE), then re-audits and writes DONE2.
usage: n5_calibration_rerun_anchor.py ANCHOR_INDEX"""
import json, subprocess, sys, time, datetime as dt
from pathlib import Path
WORK = Path(__file__).resolve().parents[2]
RUN = WORK / "calibration-v12-strong/run1"; PR = WORK / "bt-pr40/tools"; PY = WORK / "lichess-bot/.venv/Scripts/python.exe"
LOG = RUN / "campaign.log"
def log(m):
    s = f"{dt.datetime.now():%H:%M:%S} {m}"; print(s, flush=True)
    with LOG.open("a", encoding="utf-8") as f: f.write(s + "\n")
if __name__ == "__main__":
    i = int(sys.argv[1])
    while not (RUN / "DONE").exists(): time.sleep(30)
    plan = json.loads((RUN / "plan.json").read_text()); name, cmd = list(plan["commands"].items())[i]
    pgn, lg = RUN / f"anchor-{i}.pgn", RUN / f"anchor-{i}.log"
    if (RUN / f"anchor-{i}.done").exists(): log(f"{name}: already complete"); (RUN / "DONE2").write_text("ok"); sys.exit(0)
    if pgn.exists(): pgn.rename(RUN / f"anchor-{i}.pgn.aborted-1"); lg.rename(RUN / f"anchor-{i}.log.aborted-1")
    log(f"rerun {name} with -recover (first run interrupted by an anchor crash/stall)")
    with lg.open("x", encoding="utf-8") as f: r = subprocess.run(cmd + ["-recover"], cwd=RUN, stdout=f, stderr=subprocess.STDOUT)
    log(f"{name}: rerun rc={r.returncode}")
    if r.returncode == 0: (RUN / f"anchor-{i}.done").write_text("ok")
    a = subprocess.run([str(PY), str(PR / "n4_strong_calibrate.py"), "audit", str(RUN / "plan.json")], capture_output=True, text=True)
    (RUN / "audit2.out.txt").write_text(a.stdout + a.stderr, encoding="utf-8"); log(f"audit2 rc={a.returncode}")
    (RUN / "DONE2").write_text("done")
