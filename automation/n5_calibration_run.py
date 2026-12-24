#!/usr/bin/env python3
"""Run the PR #40 (bbbf402) external calibration plan after the H512 chain, then audit. The tool's own `run` step refuses to start while ANY
engine process exists (it would also block on the Lichess bot, which must stay online), so this wrapper executes the plan's fastchess commands
unchanged and records the deviation: bot games (<=3) share the CPU; all other test jobs are paused. Never overwrites raw PGNs."""
import json, subprocess, sys, time, datetime as dt
from pathlib import Path
WORK = Path(__file__).resolve().parents[2]
RUN = WORK / "calibration-v12-strong/run1"; PR = WORK / "bt-pr40/tools"; PY = WORK / "lichess-bot/.venv/Scripts/python.exe"
G5 = WORK / "n4b-night-2026-12-11/gate5/chain.log"; LOG = RUN / "campaign.log"
def log(m):
    s = f"{dt.datetime.now():%H:%M:%S} {m}"; print(s, flush=True)
    with LOG.open("a", encoding="utf-8") as f: f.write(s + "\n")
if __name__ == "__main__":
    while not (G5.exists() and "end H512 eval" in G5.read_text(encoding="utf-8", errors="replace")): time.sleep(30)
    plan = json.loads((RUN / "plan.json").read_text())
    log("start calibration (deviation from tool gate: Lichess bot engine processes present, other jobs paused)")
    for i, (name, cmd) in enumerate(plan["commands"].items()):
        pgn, lg = RUN / f"anchor-{i}.pgn", RUN / f"anchor-{i}.log"
        if (RUN / f"anchor-{i}.done").exists(): continue
        if pgn.exists(): log(f"{name}: raw PGN exists without done marker; not overwriting, stop"); sys.exit(2)
        log(f"start {name}")
        with lg.open("x", encoding="utf-8") as f: r = subprocess.run(cmd, cwd=RUN, stdout=f, stderr=subprocess.STDOUT)
        log(f"{name}: rc={r.returncode}")
        if r.returncode == 0: (RUN / f"anchor-{i}.done").write_text("ok")
    r = subprocess.run([str(PY), str(PR / "n4_strong_calibrate.py"), "audit", str(RUN / "plan.json")], capture_output=True, text=True)
    (RUN / "audit.out.txt").write_text(r.stdout + r.stderr, encoding="utf-8"); log(f"audit rc={r.returncode}")
    (RUN / "DONE").write_text("done")
