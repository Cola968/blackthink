#!/usr/bin/env python3
"""One detached chain: wait for a quiet machine -> TM07 UCI test -> concurrency calibration -> sequential SPRT queue. Log: n51-night-2026-12-12/sprt/night-chain.log"""
import datetime as dt, subprocess, sys, time
from pathlib import Path
H = Path(__file__).resolve().parent; WORK = H.parents[1]; O = WORK / "n51-night-2026-12-12"; (O / "sprt").mkdir(exist_ok=True, parents=True)
PY = str(WORK / "pytorch-v05-cu132/Scripts/python.exe"); EXE = str(O / "sprt-bin/bt-n51-night3.exe"); NET = str(O / "sprt-bin/wdl-15.bnn"); L = O / "sprt/night-chain.log"
def log(m): L.open("a", encoding="utf-8").write(f"{dt.datetime.now():%F %T} {m}\n")
def busy():
    s = subprocess.run(["tasklist", "/FO", "CSV"], capture_output=True, text=True).stdout.lower(); return "n5.exe" in s
q = 0
while q < 3: q = 0 if busy() else q + 1; time.sleep(20)
log("machine quiet")
r = subprocess.run([PY, str(WORK / "bt-n51/tests/test_tm07.py"), EXE, NET], capture_output=True, text=True); log("test_tm07 rc=%d %s" % (r.returncode, (r.stdout + r.stderr)[-600:].replace("\n", " | ")))
r = subprocess.run([PY, str(H / "n51_concurrency_calib.py"), EXE, NET, str(O / "sprt/calib.json")], capture_output=True, text=True); log("calib rc=%d %s" % (r.returncode, r.stdout[-500:].replace("\n", " ")))
subprocess.run([PY, str(H / "n51_sprt_queue.py"), str(H / "n51_queue_night1.json"), str(O / "sprt/calib.json")]); log("chain end")
