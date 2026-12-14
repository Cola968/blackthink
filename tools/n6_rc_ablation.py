#!/usr/bin/env python3
"""Ablation of the N6 correctness switches (compile-time): builds core / +rule50 / +qcheck / +maincheck / full (PGO like production), then
(1) corrected unit test + SEE oracle/state fuzz (static builds) on base and RC source, (2) per-variant tree difference vs the 4e362db build on 504+extras
at 25k nodes, (3) NPS A/B (bench 14, alternating, 7 reps). Needs the exclusive CPU slot."""
import argparse, json, subprocess as sp, sys
from pathlib import Path
W = Path(__file__).resolve().parents[2]; ROOT = W / "bt-rc"; BASESRC = W / "bt-ref-4e362db"; PY = str(W / "pytorch-v05-cu132/Scripts/python.exe"); BIN = W / "llvm-mingw-20261202-ucrt-x86_64/bin"
H512 = W / "n51-night-2026-12-12/n6pilot/runs/h512-scratch-25m.bnn"; H256 = W / "n5-experiments/wdl-ablation/wdl-15.bnn"
BASE = W / "n51-night-2026-12-12/n6pilot/perf/ref_h256/ref_h256.exe"; SUITE = W / "bt-n6/tests/data/n5-recovery-504.csv"; PERF = W / "bt-nnue-perf/tools"
ap = argparse.ArgumentParser(); ap.add_argument("--out", required=True); ap.add_argument("--variants", default=""); ap.add_argument("--cpu-released-confirmed", action="store_true"); a = ap.parse_args()
if not a.cpu_released_confirmed: raise SystemExit("needs the exclusive CPU slot")
OUT = Path(a.out); OUT.mkdir(parents=True, exist_ok=True)
FAILED = []
def run(*c, out=None, cwd=None, ok=(0,)):
    r = sp.run([str(x) for x in c], capture_output=True, text=True, cwd=cwd); t = r.stdout + r.stderr
    if out: Path(out).write_text(t, encoding="utf-8")
    print("rc", r.returncode, "|", " ".join(map(str, c))[:110], "|", t[-220:].replace("\n", " "), flush=True)
    if r.returncode not in ok: FAILED.append((r.returncode, " ".join(map(str, c))[:160]))
    return r.returncode
ALL = ["N6_NO_QCHECK", "N6_NO_MAINCHECK", "N6_NO_RULE50", "N6_NO_ROOTHM"]
VAR = {"core": ALL, "rule50": [d for d in ALL if d != "N6_NO_RULE50"], "qcheck": [d for d in ALL if d != "N6_NO_QCHECK"],
       "maincheck": [d for d in ALL if d != "N6_NO_MAINCHECK"], "roothm": [d for d in ALL if d != "N6_NO_ROOTHM"], "full": []}
if a.variants: VAR = {k: v for k, v in VAR.items() if k in a.variants.split(",")}
for v, defs in VAR.items():
    if not (OUT / f"{v}/{v}.exe").exists():
        run(PY, PERF / "n6_pgo_build.py", "--src-root", ROOT, "--out", OUT, "--name", v, "--train-net", H256, *sum([["--define", d] for d in defs], []), "--cpu-released-confirmed")
SRCS = [f"src/{f}.cpp" for f in "position movegen eval search see tt uci nnue sha256 evaluator".split()]
CF = ["-std=c++20", "-O2", "-march=znver3", "-mavx2", "-pthread", "-static", "-Wl,--stack,33554432"]
ex = OUT / "test_n6_correctness.exe"
if run(BIN / "clang++.exe", *CF, "-Isrc", "tests/test_n6_correctness.cpp", *SRCS, "-o", ex, cwd=ROOT) == 0: run(ex, ROOT / "tests/n6_see_mate_fixtures.txt", out=OUT / "test_n6_correctness.txt", cwd=ROOT)
for tag, root in (("base", BASESRC), ("rc", ROOT)):
    ox = OUT / f"oracle_{tag}.exe"
    if run(BIN / "clang++.exe", *CF, f"-I{root}/src", ROOT / "tests/n6_oracle_fuzz.cpp", *[root / s for s in SRCS], "-o", ox, cwd=root) == 0: run(ox, "400", "1", "12", out=OUT / f"oracle_{tag}.txt")
for v in VAR:
    E = OUT / f"{v}/{v}.exe"
    run(PY, PERF / "n6_nnue_opt_parity.py", "--base-exe", BASE, "--opt-exe", E, "--net", H512, "--positions", SUITE, "--nodes", "25000", "--out", OUT / f"diff_{v}.json", "--cpu-released-confirmed", out=OUT / f"diff_{v}.txt", ok=(0, 1))
arms = ["--arm", f"base={BASE}"] + sum([["--arm", f"{v}={OUT}/{v}/{v}.exe"] for v in VAR], [])
run(PY, PERF / "n6_nnue_speed_ab.py", "--net", H512, *arms, "--depth", "14", "--reps", "7", "--out", OUT / "speed_ab.json", "--cpu-released-confirmed", out=OUT / "speed_ab.txt")
print("FAILED STEPS:", FAILED if FAILED else "none"); print("DONE ablation" if not FAILED else "DONE ablation WITH FAILURES"); sys.exit(1 if FAILED else 0)
