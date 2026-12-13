#!/usr/bin/env python3
"""Targeted-source chain (runs strictly AFTER the broad pilot): independent selfplay campaign (own seed, same teacher
and search switches from the teacher receipt) -> replay check -> pack -> n6_target_pack (structural categories)
-> n6_mix_packs (4.25M broad + 750k targeted = 5M).  Restartable; never overwrites; never touches foreign processes."""
import json, os, subprocess, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import n6_pilot_chain as C   # reuse log/sha/procs/wait_idle constants (does not start anything)

W, P5, OUT = C.W, C.P5, C.OUT
PY = C.PY
SEED = 20261214
TARGET_ROWS_MIN = 760_000
LOG = OUT / "target-chain.log"


def log(m):
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + m + "\n")


def run(cmd, name):
    log("start " + name)
    with open(OUT / f"{name}.out", "a") as o:
        rc = subprocess.run(cmd, stdout=o, stderr=subprocess.STDOUT, cwd=str(P5 / "tools")).returncode
    log(f"{name} rc={rc}")
    return rc


def main():
    # 1) wait for the broad pilot to finish
    while True:
        done = False
        for p in sorted(OUT.glob("pilot5.attempt*.out")):
            t = p.read_text(errors="replace")
            if "broad-pilot-ready-targeted-source-pending" in t:
                done = True
        cl = (OUT / "chain.log").read_text(errors="replace")
        if done and "chain end" in cl.splitlines()[-1]:
            break
        if "chain end" in cl.splitlines()[-1] and not done:
            log("STOP: broad pilot chain ended without a ready broad pack"); sys.exit(1)
        time.sleep(300)
    d = sorted((OUT / "pilots").glob("teacher-*"))[-1]
    rcpt = json.loads((d / "teacher-receipt.json").read_text())
    root_b = OUT / "campaigns" / d.name
    root_t = OUT / "campaigns" / (d.name + "-target-src")
    pack_t = OUT / "pilots" / (d.name + "-target-src") / "source-pack"
    tgt = OUT / "pilots" / (d.name + "-target-src") / "target-pack"
    mixed = d / "mixed-5m"
    cmd0 = [PY, "-u", str(P5 / "tools" / "n6_scale100.py")]
    raw = 4_000_000
    while True:
        C.wait_idle()
        flags = ["--engine", str(C.ENGINE), "--net", rcpt["net"], "--root", str(root_t), "--workers", "16", "--hash", str(rcpt["hash_mb"]),
                 "--seed", str(SEED), "--profile", "spike-narrow", "--deep-percent", "5", "--raw-train-target", str(raw),
                 "--execute", "--exclusive-cpu-confirmed", "--owner-approved-datagen", "--experimental-profile-confirmed"]
        if raw > 5_000_000:
            flags.append("--scale-approved")
        for p in rcpt["search_params"]:
            flags += ["--teacher-param", p]
        if run(cmd0 + ["run"] + flags, "target-run") != 0:
            sys.exit(2)
        lock = root_t / "owner.lock"; lock.mkdir()
        try:
            rc = run(cmd0 + ["replay", "--root", str(root_t), "--games", "512", "--exclusive-cpu-confirmed"], "target-replay")
        finally:
            lock.rmdir()
        if rc != 0:
            sys.exit(3)
        p_out = pack_t.parent / f"source-pack-{raw}"
        if not p_out.exists():
            if run(cmd0 + ["pack", "--root", str(root_t), "--out", str(p_out), "--exclude-keys", str(C.EXCL), "--exclusive-cpu-confirmed"], "target-pack-source") != 0:
                sys.exit(4)
        t_out = tgt.parent / f"target-pack-{raw}"
        if not t_out.exists():
            if run([PY, "-u", str(W / "bt-n51" / "tools" / "n6_target_pack.py"), "--source-pack", str(p_out), "--out", str(t_out),
                    "--teacher-engine", str(C.ENGINE), "--teacher-net", rcpt["net"], "--workers", "16", "--exclusive-cpu-confirmed"], "target-select") != 0:
                sys.exit(5)
        m = json.loads((t_out / "manifest.json").read_text())
        n = m["rows"]["train"]
        log(f"target pack raw={raw}: train rows {n}")
        if n >= TARGET_ROWS_MIN:
            break
        if raw >= 8_000_000:
            log("STOP: target pack still short at raw cap 8M"); sys.exit(6)
        raw = min(8_000_000, int(raw * 1.5))
    broad = sorted((d).glob("broad-rawtarget-*"))[-1]
    code = ("import sys;from pathlib import Path;sys.path.insert(0,r'%s');from n6_mix_packs import build;"
            "build(Path(r'%s'),Path(r'%s'),Path(r'%s'),Path(r'%s'),Path(r'%s'),5000000,15,6,True,True)"
            % (P5 / "tools", broad, t_out, root_b / "campaign.json", C.EXCL, mixed))
    if not mixed.exists():
        if run([PY, "-c", code], "target-mix") != 0:
            sys.exit(7)
    log(f"mixed 5M pack ready: {mixed}")


if __name__ == "__main__":
    main()
