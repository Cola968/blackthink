#!/usr/bin/env python3
"""N6 A0/B0 chain (single detached script, sequential, stops at the first failing step):
 wait until the Codex SPRT is finished (no n5.exe for 60 s) -> build n6.exe (idle priority) -> pure native-label pack (no N3 scores) -> n6_launch_ab.py
 (WDL15 -> A0 H256 and B0 H512 on the RTX 4070, Q3 + engine export parity) -> n6_quality_gate dev stage (A=WDL15 vs A0/B0, 504 suite, 25k nodes and 12 ms).
No deployment, no release. Log: n51-night-2026-12-12/n6/chain.log"""
import datetime as dt, hashlib, json, os, subprocess, sys, time
from pathlib import Path
WORK = Path(__file__).resolve().parents[2]; O = WORK / "n51-night-2026-12-12/n6"; O.mkdir(parents=True, exist_ok=True)
SRC = WORK / "bt-n6"; REC = WORK / "blackthink-publish/_n5-check/build/n5/recovery"; LAB = REC / "training/C-targeted"
PY = str(WORK / "pytorch-v05-cu132/Scripts/python.exe"); LOG = O / "chain.log"
def log(m): LOG.open("a", encoding="utf-8").write(f"{dt.datetime.now():%F %T} {m}\n")
def sha(p):
    with open(p, "rb") as f: return hashlib.file_digest(f, "sha256").hexdigest()
def run(step, cmd, **kw):
    log(f"start {step}"); r = subprocess.run(cmd, capture_output=True, text=True, **kw)
    (O / f"{step}.out").write_text(r.stdout + "\n--- stderr ---\n" + r.stderr, encoding="utf-8")
    log(f"{step} rc={r.returncode} tail: " + (r.stdout + r.stderr)[-400:].replace("\n", " | "))
    if r.returncode: log("chain stopped"); sys.exit(1)
def busy(): return "n5.exe" in subprocess.run(["tasklist", "/FO", "CSV"], capture_output=True, text=True).stdout.lower()
q = 0
while q < 3: q = 0 if busy() else q + 1; time.sleep(20)
log("machine quiet: Codex SPRT finished")
exe = O / "bin/n6.exe"; (O / "bin").mkdir(exist_ok=True)
if not exe.exists():
    srcs = [f"src/{n}.cpp" for n in "position movegen eval see tt nnue sha256 evaluator search uci main".split()]
    clang = str(WORK / "llvm-mingw-20261202-ucrt-x86_64/bin/clang++.exe")
    run("build-n6", [clang, "-std=c++20", "-O3", "-DNDEBUG", "-march=znver3", "-mavx2", "-flto", "-static", "-pthread", "-Isrc", "-Wl,--stack,33554432", *srcs, "-o", str(exe)],
        cwd=SRC, creationflags=0x40)
pack_in = WORK / "blackthink-n4-fast-v5-2026-12-09/d2clean-v1/pack"; sel = LAB / "selection/selection-final.npz"
labels = sorted((LAB / "labels").glob("worker-*.jsonl")); pack_out = O / "N6-A0-pure-pack"
tengine = REC / "N5-WDL15-TB-offline/blackthink.exe"; tnet = REC / "N5-WDL15-TB-offline/wdl-15.bnn"
if not pack_out.exists():
    run("build-pack", [PY, str(SRC / "tools/n6_pure_relabel_pack.py"), "--pack", str(pack_in), "--pack-sha", sha(pack_in / "manifest.json"), "--selection", str(sel), "--selection-sha", sha(sel),
        "--labels", *map(str, labels), "--score-field", "score_cp", "--teacher-engine", str(tengine), "--engine-sha", sha(tengine), "--teacher-net", str(tnet), "--net-sha", sha(tnet),
        "--run-metadata", str(LAB / "relabel-run-report.json"), "--exclude-keys", str(O / "exclusion-keys.hex"), "--out", str(pack_out)])
ck = WORK / "n5-experiments/wdl-ablation/runs/wdl-15/best.pt"; out = O / "runs/N6-AB"
if not out.exists():
    run("launch-ab", [PY, str(SRC / "tools/n6_launch_ab.py"), "--pack", str(pack_out), "--pack-sha", sha(pack_out / "manifest.json"), "--checkpoint", str(ck), "--checkpoint-sha", sha(ck),
        "--engine", str(exe), "--engine-sha", sha(exe), "--out", str(out), "--exclusive-cpu-confirmed", "--owner-approved-gpu", "--execute"], cwd=SRC)
cfg = O / "compare.json"
cfg.write_text(json.dumps({"exe": str(exe), "judge": str(WORK / "stockfish/stockfish/stockfish-windows-x86-64-universal.exe"),
    "nets": {"A": str(tnet), "A0": str(out / "A0.bnn"), "B0": str(out / "B0.bnn")}, "options": {}}, indent=1))
run("quality-dev", [PY, str(SRC / "tools/n6_quality_gate.py"), "--stage", "dev", "--candidate", "A0", "B0", "--config", str(cfg), "--out", str(O / "n6-dev.json"), "--exclusive-cpu-confirmed"], cwd=SRC)
log("chain end")
