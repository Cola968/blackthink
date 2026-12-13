#!/usr/bin/env python3
"""N6 5M pilot chain v3 (single process, restartable, never overwrites data).

1. fail-closed idle check (no n5.exe / n6.exe / sprt.py / fastchess; WMI errors count as busy)
2. worker calibration (accepted raw rows/s; existing calib.json entries are kept)
3. tools/n6_teacher_launch.py (Codex branch c3659d6): resolves the teacher from the ORIGINAL combo SPRT
   (candidate header, hashes, independent replay of the H1 decision) and launches n6_pilot5.py with the
   actually tested search switches in a teacher-specific campaign/pilot directory.
"""
import json, os, subprocess, sys, time
from pathlib import Path

W = Path(r"C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work")
P5 = W / "bt-pilot5"
N = W / "n51-night-2026-12-12"
OUT = N / "n6pilot"
PY = str(W / "pytorch-v05-cu132" / "Scripts" / "python.exe")
ENGINE = P5 / "out" / "bt_selfplay.exe"
ENGINE_SHA = "813196dc3eef35a1bcc8e759568c2f4746ba50949fdaecbead51ebecf096c7d4"
NET = N / "reference" / "candidates" / "C_R2-calibrated.bnn"   # used for calibration only; the launcher resolves the real teacher
EXCL = N / "n6" / "exclusion-keys.hex"
COMBO_ENGINE_SHA = "5f101e9260f516e0de9bde658f3d76045801d3ead2be402bc7102dd670277410"
NET_SHAS = ["62d46835cd935d89960fbf58a2490d967483f38a3ad76f0128b1fbb92ec0ea19",
            "43ee459a3707ca1514bb5b161385e5ee569449c6a7e4eb3fb2f74651d8d923d5"]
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


def procs(pattern):
    """Return matching command lines; raises on WMI failure (fail closed)."""
    r = subprocess.run(["powershell", "-NoProfile", "-Command",
                        "Get-CimInstance Win32_Process | ForEach-Object { $_.ProcessId.ToString() + '|' + $_.Name + '|' + $_.CommandLine }"],
                       capture_output=True, text=True, timeout=120)
    if r.returncode != 0 or not r.stdout.strip():
        raise RuntimeError("process listing failed: " + (r.stderr or "")[:200])
    import re
    me = os.getpid()
    out = []
    for ln in r.stdout.splitlines():
        if re.search(pattern, ln) and "Get-CimInstance" not in ln and not ln.startswith(str(me) + "|"):
            out.append(ln)
    return out


IDLE_PAT = r"(?i)\|(n5|n6)\.exe\||sprt(_replay)?\.py|fastchess|stockfish\.exe|candidate\.exe"


def wait_idle():
    ok = 0
    while ok < 3:
        try:
            ok = ok + 1 if not procs(IDLE_PAT) else 0
        except Exception as e:
            log(f"idle check error (treated as busy): {e}"); ok = 0
        time.sleep(20)
    log("CPU free (no n5/n6.exe, sprt.py, fastchess, stockfish, candidate.exe)")


def main():
    log(f"chain v3 start; native engine {ENGINE_SHA[:12]}")
    if sha(ENGINE) != ENGINE_SHA:
        log("STOP: native engine hash mismatch"); sys.exit(2)
    wait_idle()
    cal = OUT / "calib.json"
    res = json.loads(cal.read_text()) if cal.exists() else {}
    for w in (8, 12, 16):
        if str(w) in res and "raw_train_rows_s" in res[str(w)]:
            continue
        root = OUT / f"calib-w{w}"
        if root.exists():
            import shutil; shutil.rmtree(root)   # only my own calibration directory
        t = time.monotonic()
        r = subprocess.run([PY, "-u", str(P5 / "tools" / "n6_scale100.py"), "run", "--engine", str(ENGINE), "--net", str(NET),
                            "--root", str(root), "--workers", str(w), "--profile", "spike-narrow", "--deep-percent", "5",
                            "--raw-train-target", "30000", "--block-games", "64", "--execute", "--exclusive-cpu-confirmed",
                            "--owner-approved-datagen", "--experimental-profile-confirmed"],
                           capture_output=True, text=True, cwd=str(P5 / "tools"))
        dt = time.monotonic() - t
        rate = None
        for ln in (r.stdout or "").splitlines():
            if ln.startswith("{") and "raw_train_rows_s" in ln:
                rate = json.loads(ln)["raw_train_rows_s"]
        log(f"calib workers={w} rc={r.returncode} wall={dt:.0f}s raw_train_rows_s={rate}")
        if r.returncode == 0 and rate is not None:
            res[str(w)] = dict(wall_s=dt, raw_train_rows_s=rate)
            cal.write_text(json.dumps(res))
    best = max(res, key=lambda k: res[k]["raw_train_rows_s"])
    log(f"calibration {res} -> workers={best}")
    base = [PY, "-u", str(P5 / "tools" / "n6_teacher_launch.py"),
            "--match-log", str(OUT / "combo-sprt-stdout-excerpt.log"),
            "--state", str(W / "blackthink-publish" / "_n5-check" / "build" / "n5" / "n51-combo" / "sprt" / "C_R2combo-vs-bb33250-clean.jsonl"),
            "--sprt-runner", str(W / "blackthink-n4-rapid-iteration" / "tools" / "sprt.py"),
            "--match-cwd", str(W / "blackthink-publish"), "--match-engine-sha", COMBO_ENGINE_SHA,
            "--native-engine", str(ENGINE), "--native-engine-sha", ENGINE_SHA, "--exclude-keys", str(EXCL),
            "--root", str(OUT / "campaigns"), "--out", str(OUT / "pilots"), "--workers", best]
    for s in NET_SHAS:
        base += ["--match-net-sha", s]
    d = subprocess.run(base, capture_output=True, text=True, cwd=str(P5 / "tools"))
    if d.returncode != 0:
        log("STOP: teacher launcher dry-run failed: " + (d.stderr or "")[-600:]); sys.exit(3)
    log("teacher launcher dry-run ok (original combo SPRT resolved, H1 replay passed)")
    for attempt in (1, 2, 3):
        wait_idle()
        log(f"teacher launch attempt {attempt}")
        with open(OUT / f"pilot5.attempt{attempt}.out", "w") as o:
            rc = subprocess.run(base + ["--execute", "--exclusive-cpu-confirmed", "--native-build-confirmed"],
                                stdout=o, stderr=subprocess.STDOUT, cwd=str(P5 / "tools")).returncode
        log(f"teacher launch rc={rc}")
        if rc == 0:
            break
        # stale locks only if no pilot/scale process of mine is alive
        if not procs(r"n6_pilot5\.py|n6_scale100\.py|bt_selfplay"):
            for lk in OUT.glob("campaigns/*/owner.lock"):
                try: lk.rmdir()
                except OSError: pass
            for lk in OUT.glob("pilots/*/pilot.lock"):
                try: lk.rmdir()
                except OSError: pass
    log("chain end")


if __name__ == "__main__":
    main()
