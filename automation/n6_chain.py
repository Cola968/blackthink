#!/usr/bin/env python3
"""N6 A0/B0 chain v2 (sequential, restartable from the last successful step, no repeated training):
 0 provenance gate: teacher exe/net must equal the hashes PINNED in the original 40k relabel script (tools/n5_relabel_c.py ENGINE_SHA256/NET_SHA256, which verified them at every
   run start and always used teacher/blackthink.exe + teacher/wdl-15.bnn), not just a freshly computed SHA
 1 wait until the whole SPRT runner is gone (no n5.exe AND no sprt.py/sprt_replay.py process) for 60 s
 2 build n6.exe (idle priority) 3 pure native-label pack 4 widen -> A0 -> B0 (trainer resumes from checkpoint.pt when its step is rerun) -> exports + Q3 5 dev quality gate
Each step has a marker file in n51-night-2026-12-12/n6/state; completed steps are skipped on restart; a failed step is retried once (the trainer resumes), then the chain exits non-zero.
No deployment, no release. Log: n51-night-2026-12-12/n6/chain.log"""
import argparse, datetime as dt, hashlib, importlib.util, json, re, subprocess, sys, time
from pathlib import Path
WORK = Path(__file__).resolve().parents[2]; O = WORK / "n51-night-2026-12-12/n6"; ST = O / "state"; ST.mkdir(parents=True, exist_ok=True)
SRC = WORK / "bt-n6"; REC = WORK / "blackthink-publish/_n5-check/build/n5/recovery"; LAB = REC / "training/C-targeted"; RELABEL = WORK / "blackthink-publish/_n5-check/tools/n5_relabel_c.py"
PY = str(WORK / "pytorch-v05-cu132/Scripts/python.exe"); LOG = O / "chain.log"
def log(m): LOG.open("a", encoding="utf-8").write(f"{dt.datetime.now():%F %T} {m}\n")
def sha(p):
    with open(p, "rb") as f: return hashlib.file_digest(f, "sha256").hexdigest()
def done(k): return (ST / (k + ".ok")).exists()
def mark(k, info=""): (ST / (k + ".ok")).write_text(info + "\n")
def die(m): log("STOP: " + m); sys.exit(1)
def step(key, cmd, **kw):
    if done(key): log(f"skip {key} (done)"); return
    for attempt in (1, 2):
        log(f"start {key} attempt {attempt}"); r = subprocess.run(cmd, capture_output=True, text=True, **kw)
        (O / f"{key}.attempt{attempt}.out").write_text(r.stdout + "\n--- stderr ---\n" + r.stderr, encoding="utf-8")
        log(f"{key} rc={r.returncode} tail: " + (r.stdout + r.stderr)[-300:].replace("\n", " | "))
        if r.returncode == 0: mark(key); return
    die(f"{key} failed twice")
def runner_alive():
    ps = "(Get-CimInstance Win32_Process | Where-Object { $_.Name -eq 'n5.exe' -or $_.CommandLine -match 'sprt(_replay)?\\.py' } | Measure-Object).Count"
    return int(subprocess.run(["powershell.exe", "-NoProfile", "-Command", ps], capture_output=True, text=True).stdout.strip() or 1) > 0

# 0 provenance gate
text = RELABEL.read_text(encoding="utf-8"); pin = dict(re.findall(r'^(ENGINE_SHA256|NET_SHA256|SELECTION_SHA256|MANIFEST_SHA256) = "([0-9a-f]{64})"', text, re.M))
if set(pin) != {"ENGINE_SHA256", "NET_SHA256", "SELECTION_SHA256", "MANIFEST_SHA256"}: die("pins not found in original relabel script")
tengine = LAB / "teacher/blackthink.exe"; tnet = LAB / "teacher/wdl-15.bnn"; sel = LAB / "selection/selection-final.npz"; pack_in = WORK / "blackthink-n4-fast-v5-2026-12-09/d2clean-v1/pack"
if not done("provenance"):
    got = {"ENGINE_SHA256": sha(tengine), "NET_SHA256": sha(tnet), "SELECTION_SHA256": sha(sel), "MANIFEST_SHA256": sha(pack_in / "manifest.json")}
    if got != pin: die(f"teacher/selection hash differs from the original run pins: {got} vs {pin}")
    if sha(REC / "N5-WDL15-TB-offline/blackthink.exe") != pin["ENGINE_SHA256"] or sha(REC / "N5-WDL15-TB-offline/wdl-15.bnn") != pin["NET_SHA256"]: die("offline package copy differs from the pinned teacher")
    mark("provenance", json.dumps({"relabel_script_sha256": sha(RELABEL), **pin}))
    log("provenance ok: teacher exe/net/selection/pack equal the pins of the original relabel script " + sha(RELABEL)[:12])
q = 0
while q < 3: q = 0 if runner_alive() else q + 1; time.sleep(20)
log("SPRT runner gone (no n5.exe, no sprt.py)")
exe = O / "bin/n6.exe"; (O / "bin").mkdir(exist_ok=True)
if not done("build-n6"):
    srcs = [f"src/{n}.cpp" for n in "position movegen eval see tt nnue sha256 evaluator search uci main".split()]
    exe.unlink(missing_ok=True)
    step("build-n6", [str(WORK / "llvm-mingw-20261202-ucrt-x86_64/bin/clang++.exe"), "-std=c++20", "-O3", "-DNDEBUG", "-march=znver3", "-mavx2", "-flto", "-static", "-pthread", "-Isrc", "-Wl,--stack,33554432", *srcs, "-o", str(exe)], cwd=SRC, creationflags=0x40)
pack_out = O / "N6-A0-pure-pack"
if not pack_out.exists():   # builder renames a finished temp dir: either complete or absent
    done_ = (ST / "build-pack.ok"); done_.unlink(missing_ok=True)
step("build-pack", [PY, str(SRC / "tools/n6_pure_relabel_pack.py"), "--pack", str(pack_in), "--pack-sha", pin["MANIFEST_SHA256"], "--selection", str(sel), "--selection-sha", pin["SELECTION_SHA256"],
    "--labels", *map(str, sorted((LAB / "labels").glob("worker-*.jsonl"))), "--score-field", "score_cp", "--teacher-engine", str(tengine), "--engine-sha", pin["ENGINE_SHA256"], "--teacher-net", str(tnet), "--net-sha", pin["NET_SHA256"],
    "--run-metadata", str(LAB / "relabel-run-report.json"), "--exclude-keys", str(O / "exclusion-keys.hex"), "--out", str(pack_out)])
# 4 training via the launcher's own frozen plan, step by step
spec = importlib.util.spec_from_file_location("launch", SRC / "tools/n6_launch_ab.py"); L = importlib.util.module_from_spec(spec); spec.loader.exec_module(L)
ck = WORK / "n5-experiments/wdl-ablation/runs/wdl-15/best.pt"; out = O / "runs/N6-AB"; ns = argparse.Namespace(pack=pack_out, pack_sha=sha(pack_out / "manifest.json"), checkpoint=ck, checkpoint_sha=sha(ck), engine=exe, engine_sha=sha(exe), out=out / "__preflight_unused__")
if not done("preflight"): L.preflight(ns); mark("preflight"); log("launcher preflight ok (pack/shards/manifest, checkpoint, engine hashes)")
import torch
if not torch.cuda.is_available(): die("CUDA unavailable; not falling back to CPU")
out.mkdir(parents=True, exist_ok=True); plan = L.commands(pack_out, ck, exe, out)
step("test-widen", [PY, str(SRC / "tests/test_n6_widen.py")], cwd=SRC)
names = ["widen", "train-A0", "train-B0", "export-A0", "export-B0"]
for key, cmd in zip(names, plan):
    if key.startswith("export-"):
        n = key[-2:]; b, r = out / (n + ".bnn"), out / (n + "-q3.json")
        if b.exists() and not r.exists() and not done(key): b.unlink()   # partial export: redo
    if key == "widen" and (out / "WDL15-H512-init.pt").exists(): mark(key)
    step(key, cmd, cwd=SRC)
q3 = {}
for n in ("A0", "B0"):
    r = json.loads((out / (n + "-q3.json")).read_text())
    q3[n] = bool(r["q3_gates"]["Q3_FID_max_abs_cp_le_1.1"] is True and r["engine_cross_check"]["mismatches"] == 0 and r["engine_cross_check"]["positions"] > 0 and r["file_sha256"] == sha(out / (n + ".bnn")))
log(f"Q3/export parity: {q3}")
(out / "launch-status.json").write_text(json.dumps({"state": "exports_checked" if all(q3.values()) else "q3_failed", "q3_pass": q3, "release_approved": False}, indent=1))
if not all(q3.values()): die("Q3/parity failed for " + str([k for k, v in q3.items() if not v]))
cfg = O / "compare.json"
cfg.write_text(json.dumps({"exe": str(exe), "judge": str(WORK / "stockfish/stockfish/stockfish-windows-x86-64-universal.exe"),
    "nets": {"A": str(tnet), "A0": str(out / "A0.bnn"), "B0": str(out / "B0.bnn")}, "options": {}}, indent=1))
step("quality-dev", [PY, str(SRC / "tools/n6_quality_gate.py"), "--stage", "dev", "--candidate", "A0", "B0", "--config", str(cfg), "--out", str(O / "n6-dev.json"), "--exclusive-cpu-confirmed"], cwd=SRC)
log("chain end")
