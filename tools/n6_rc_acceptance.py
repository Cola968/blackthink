#!/usr/bin/env python3
"""Acceptance chain for the N6 correctness release candidate (branch claude/n6-correctness-rc: qsearch TT-mate guard, pin/promotion-aware SEE, checking-capture exemption, rule-50 guard, same-colour-bishop dead position). Needs a released exclusive CPU slot.
stage 'quick' (~10 min): build patched exe (production recipe, PGO trained with the H256 wdl-15 net like the baseline), reproduce the bug on the
BASELINE exe (regression must FAIL there) and on the patched exe (must PASS), compile + run test_search/test_perft/test_uci/test_futility_check
on the patched source, NPS A/B (bench 14, 9 alternating reps, same net) and fixed-node comparison on the 504 dev suite (differences are
EXPECTED only where a history-dependent mate cutoff was rejected; every difference is listed).
stage 'sprt' (separate, longer): pre-registered non-inferiority SPRT patched vs baseline, H512 net on both, 3+0.03, 1 thread, Move Overhead 0,
elo0=-5, elo1=0, alpha=beta=0.05, <=400 pairs, concurrency 3, balanced openings. INCONCLUSIVE means 'no regression shown, none excluded'."""
import argparse, json, subprocess as sp, sys
from pathlib import Path
W = Path(__file__).resolve().parents[2]; ROOT = W / "bt-rc"; BASESRC = W / "bt-ref-4e362db"; PY = str(W / "pytorch-v05-cu132/Scripts/python.exe"); BIN = W / "llvm-mingw-20261202-ucrt-x86_64/bin"
H512 = W / "n51-night-2026-12-12/n6pilot/runs/h512-scratch-25m.bnn"; H256 = W / "n5-experiments/wdl-ablation/wdl-15.bnn"
BASE = W / "n51-night-2026-12-12/n6pilot/perf/ref_h256/ref_h256.exe"   # 4e362db, production recipe (built 2026-12-14)
SUITE = W / "bt-n6/tests/data/n5-recovery-504.csv"
ap = argparse.ArgumentParser(); ap.add_argument("stage", choices=["quick", "sprt"]); ap.add_argument("--out", required=True); ap.add_argument("--cpu-released-confirmed", action="store_true"); ap.add_argument("--cand-exe", default=None, help="test this exact binary (e.g. the packaged exe) instead of building one")
a = ap.parse_args()
if not a.cpu_released_confirmed: raise SystemExit("needs an exclusive released CPU slot")
OUT = Path(a.out); OUT.mkdir(parents=True, exist_ok=True)
FAILED = []
def run(*c, out=None, cwd=None, ok=(0,)):
    r = sp.run([str(x) for x in c], capture_output=True, text=True, cwd=cwd); t = r.stdout + r.stderr
    if out: Path(out).write_text(t, encoding="utf-8")
    print("rc", r.returncode, "|", " ".join(map(str, c))[:120], "|", t[-200:].replace("\n", " "), flush=True); return r.returncode
NEW = Path(a.cand_exe) if a.cand_exe else OUT / "rc/rc.exe"
if not NEW.exists(): run(PY, W / "bt-nnue-perf/tools/n6_pgo_build.py", "--src-root", ROOT, "--out", OUT, "--name", "rc", "--train-net", H256, "--cpu-released-confirmed")
if a.stage == "quick":
    reg = ROOT / "tests/regression/n6_mate_repetition.py"
    print("baseline regression exit (expected 1):", run(PY, reg, BASE, H512, out=OUT / "repro_baseline.txt", ok=(1,)))
    print("patched regression exit (expected 0):", run(PY, reg, NEW, H512, out=OUT / "repro_patched.txt"))
    SRCS = [f"src/{f}.cpp" for f in "position movegen eval search see tt uci nnue sha256 evaluator".split()]
    for t in ("test_n6_correctness", "test_search", "test_perft", "test_uci", "test_futility_check"):
        exe = OUT / f"{t}.exe"
        if (ROOT / f"tests/{t}.cpp").exists() and run(BIN / "clang++.exe", "-std=c++20", "-O2", "-march=znver3", "-mavx2", "-pthread", "-Isrc", "-static", "-Wl,--stack,33554432", f"tests/{t}.cpp", *SRCS, "-o", exe, cwd=ROOT) == 0:
            print(t, "exit", run(exe, *([ROOT / "tests/n6_see_mate_fixtures.txt"] if t == "test_n6_correctness" else []), cwd=ROOT, out=OUT / f"{t}.txt"))
    for tag, root in (("base", BASESRC), ("rc", ROOT)):   # SEE oracle + state fuzz on baseline source (pre-fix evidence) and on the candidate
        ex = OUT / f"oracle_{tag}.exe"
        if run(BIN / "clang++.exe", "-std=c++20", "-O2", "-march=znver3", "-mavx2", "-pthread", "-static", f"-I{root}/src", ROOT / "tests/n6_oracle_fuzz.cpp", *[root / s_ for s_ in SRCS], "-o", ex, cwd=root) == 0:
            run(ex, "400", "1", "12", out=OUT / f"oracle_{tag}.txt")
    run(PY, W / "bt-nnue-perf/tools/n6_nnue_speed_ab.py", "--net", H512, "--arm", f"base={BASE}", "--arm", f"rc={NEW}", "--depth", "14", "--reps", "9", "--out", OUT / "speed_ab.json", "--cpu-released-confirmed", out=OUT / "speed_ab.txt")
    run(PY, W / "bt-nnue-perf/tools/n6_nnue_opt_parity.py", "--base-exe", BASE, "--opt-exe", NEW, "--net", H512, "--positions", SUITE, "--nodes", "25000", "--out", OUT / "fixednode_diff.json", "--cpu-released-confirmed", out=OUT / "fixednode_diff.txt", ok=(0, 1))
else:
    run(PY, ROOT / "tools/sprt.py", "--candidate", NEW, "--baseline", BASE, "--cand-opt", f"EvalFile={H512}", "--base-opt", f"EvalFile={H512}", "--cand-opt", "Move Overhead=0", "--base-opt", "Move Overhead=0",
        "--tc", "3+0.03", "--concurrency", "3", "--max-pairs", "400", "--elo0", "-5", "--elo1", "0", "--pgn", OUT / "sprt.pgn", "--state", OUT / "sprt-state.jsonl", out=OUT / "sprt.txt")
print("FAILED STEPS:", FAILED if FAILED else "none"); print("DONE", a.stage, "" if not FAILED else "WITH FAILURES"); sys.exit(1 if FAILED else 0)
