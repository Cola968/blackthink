#!/usr/bin/env python3
"""One detached chain for the NNUE perf validation (needs a released exclusive CPU slot). Steps, each logged and resumable by skipping
existing outputs: builds (reference 4e362db and perf branch, PGO trained on H256 wdl-15 control vs H512), identity + diag tests,
split benchmark, speed A/B, parity (504 dev suite). No training, no data generation. Writes only to --out."""
import json, os, subprocess as sp, sys, time
from pathlib import Path
W = Path(__file__).resolve().parents[2]; PERF = W / "bt-nnue-perf"; REF = W / "bt-ref-4e362db"; BIN = W / "llvm-mingw-20261202-ucrt-x86_64" / "bin"
PY = str(W / "pytorch-v05-cu132/Scripts/python.exe"); N = W / "n51-night-2026-12-12"
H512 = N / "n6pilot/runs/h512-scratch-25m.bnn"
OUT = Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True); LOG = OUT / "chain.log"
def log(*a):
    s = time.strftime("%H:%M:%S ") + " ".join(map(str, a)); print(s, flush=True); open(LOG, "a", encoding="utf-8").write(s + "\n")
def run(*c, cwd=None, out=None):
    log("RUN", " ".join(map(str, c))[:250]); r = sp.run([str(x) for x in c], cwd=cwd, capture_output=True, text=True, creationflags=sp.BELOW_NORMAL_PRIORITY_CLASS)
    if out: Path(out).write_text(r.stdout + r.stderr, encoding="utf-8")
    log("rc", r.returncode, (r.stdout + r.stderr)[-300:].replace("\n", " | ")); return r.returncode
H256 = Path(sys.argv[2])
SUITE = W / "bt-n6/tests/data/n5-recovery-504.csv"
for tag, root in (("ref", REF), ("perf", PERF)):
    for nm, net in (("h256", H256), ("h512", H512)):
        if not (OUT / f"{tag}_{nm}/{tag}_{nm}.exe").exists():
            run(PY, PERF / "tools/n6_pgo_build.py", "--src-root", root, "--out", OUT, "--name", f"{tag}_{nm}", "--train-net", net, "--cpu-released-confirmed")
SRCS = [f"src/{f}.cpp" for f in "position movegen eval search see tt uci nnue sha256 evaluator".split()]
CF = ["-std=c++20", "-O2", "-march=znver3", "-mavx2", "-pthread", "-Isrc", "-static", "-Wl,--stack,33554432"]
for t in ("test_nnue_opt_identity", "test_n6_diag_tt", "test_n6_diag_lmr", "bench_nnue_split"):
    exe = OUT / f"{t}.exe"
    if run(BIN / "clang++.exe", *CF, f"tests/{t}.cpp", *SRCS, "-o", exe, cwd=PERF) == 0:
        args = [exe] + (["512", "5", "0", "5"] if t == "bench_nnue_split" else [])
        run(*args, cwd=PERF, out=OUT / f"{t}.txt")
        if t == "bench_nnue_split": run(exe, "256", "5", "0", "5", cwd=PERF, out=OUT / f"{t}_h256.txt")
E = lambda n: OUT / f"{n}/{n}.exe"
run(PY, PERF / "tools/n6_nnue_opt_parity.py", "--base-exe", E("ref_h512"), "--opt-exe", E("perf_h512"), "--net", H512, "--positions", SUITE, "--nodes", "25000",
    "--opt-option", "NNUELazy=1", "--out", OUT / "parity_h512pgo_lazy.json", "--cpu-released-confirmed", out=OUT / "parity.txt")
run(PY, PERF / "tools/n6_nnue_opt_parity.py", "--base-exe", E("ref_h512"), "--opt-exe", E("perf_h512"), "--net", H512, "--positions", SUITE, "--nodes", "25000",
    "--out", OUT / "parity_h512pgo_eager.json", "--cpu-released-confirmed", out=OUT / "parity_eager.txt")
arms = []
for n in ("ref_h256", "ref_h512"): arms += ["--arm", f"{n}={E(n)}"]
for n in ("perf_h256", "perf_h512"): arms += ["--arm", f"{n}_eager={E(n)}", "--arm", f"{n}_lazy={E(n)}:lazy"]
run(PY, PERF / "tools/n6_nnue_speed_ab.py", "--net", H512, *arms, "--depth", "9", "--reps", "9", "--out", OUT / "speed_ab_h512net.json", "--cpu-released-confirmed", out=OUT / "speed_ab.txt")
log("CHAIN DONE")
