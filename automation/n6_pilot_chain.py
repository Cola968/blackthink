#!/usr/bin/env python3
"""N6 5M pilot chain (restartable): worker calibration -> n6_pilot5.py (resume-safe).

Waits until no SPRT runner / n5.exe is active, never touches foreign processes.
Calibration runs identical seeds in separate roots and compares accepted raw rows/s.
"""
import json, os, subprocess, sys, time
from pathlib import Path

W = Path(r"C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work")
P5 = W / "bt-pilot5"
OUT = W / "n51-night-2026-12-12" / "n6pilot"
PY = str(W / "pytorch-v05-cu132" / "Scripts" / "python.exe")
ENGINE = P5 / "out" / "bt_selfplay.exe"
NET = W / "n51-night-2026-12-12" / "reference" / "candidates" / "C_R2-calibrated.bnn"
EXCL = W / "n51-night-2026-12-12" / "n6" / "exclusion-keys.hex"
NET_SHA = "43ee459a3707ca1514bb5b161385e5ee569449c6a7e4eb3fb2f74651d8d923d5"
LOG = OUT / "chain.log"


def log(m):
    OUT.mkdir(parents=True, exist_ok=True)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + m + "\n")


def sha(p):
    import hashlib
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def busy():
    r = subprocess.run(["powershell", "-NoProfile", "-Command",
                        "Get-CimInstance Win32_Process | Where-Object { $_.Name -eq 'n5.exe' -or $_.CommandLine -match 'sprt(_replay)?\\.py' } | Where-Object { $_.CommandLine -notmatch 'Get-CimInstance' } | Measure-Object | Select -Expand Count"],
                       capture_output=True, text=True)
    return int((r.stdout or "0").strip() or 0)


def main():
    if sha(NET) != NET_SHA:
        log("STOP: teacher net hash mismatch"); sys.exit(2)
    engine_sha = sha(ENGINE)
    log(f"teacher net {NET_SHA[:12]} engine {engine_sha[:12]}")
    ok = 0
    while ok < 3:
        ok = ok + 1 if busy() == 0 else 0
        time.sleep(20)
    log("CPU free (no SPRT runner / n5.exe)")
    cal = OUT / "calib.json"
    res = json.loads(cal.read_text()) if cal.exists() else {}
    for w in (8, 12, 16):
        if str(w) in res:
            continue
        root = OUT / f"calib-w{w}"
        if root.exists():
            import shutil; shutil.rmtree(root)
        t = time.monotonic()
        r = subprocess.run([PY, "-u", str(P5 / "tools" / "n6_scale100.py"), "run", "--engine", str(ENGINE), "--net", str(NET),
                            "--root", str(root), "--workers", str(w), "--profile", "spike-narrow", "--deep-percent", "5",
                            "--raw-train-target", "30000", "--block-games", "64", "--execute", "--exclusive-cpu-confirmed",
                            "--owner-approved-datagen", "--experimental-profile-confirmed"],
                           capture_output=True, text=True, cwd=str(P5 / "tools"))
        dt = time.monotonic() - t
        tail = (r.stdout or "")[-600:] + (r.stderr or "")[-600:]
        log(f"calib workers={w} rc={r.returncode} wall={dt:.0f}s tail={tail!r}")
        if r.returncode != 0:
            continue
        res[str(w)] = dict(wall_s=dt)
        cal.write_text(json.dumps(res))
    if not res:
        log("STOP: calibration failed"); sys.exit(1)
    best = min(res, key=lambda k: res[k]["wall_s"])  # identical seeds/targets => shortest wall = best throughput
    log(f"calibration {res} -> workers={best}")
    cmd = [PY, "-u", str(P5 / "tools" / "n6_pilot5.py"), "--engine", str(ENGINE), "--net", str(NET),
           "--expected-engine-sha", engine_sha, "--expected-net-sha", NET_SHA, "--root", str(OUT / "campaign"),
           "--out", str(OUT / "pilot-out"), "--exclude-keys", str(EXCL), "--workers", best, "--profile", "spike-narrow",
           "--percent", "15", "--exclusive-cpu-confirmed", "--owner-approved-datagen"]
    for attempt in (1, 2, 3):
        log(f"pilot5 attempt {attempt}")
        with open(OUT / f"pilot5.attempt{attempt}.out", "w") as o:
            rc = subprocess.run(cmd, stdout=o, stderr=subprocess.STDOUT, cwd=str(P5 / "tools")).returncode
        log(f"pilot5 rc={rc}")
        if rc == 0:
            break
        # resume-safe: owner.lock / pilot.lock may be left behind by a hard kill
        for lk in (OUT / "campaign" / "owner.lock", OUT / "pilot-out" / "pilot.lock"):
            if lk.is_dir():
                try: lk.rmdir()
                except OSError: pass
    log("chain end")


if __name__ == "__main__":
    main()
