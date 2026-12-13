"""Build and function-gate the isolated, default-off TM07 candidate.

Run from the workspace root with the QA venv Python. The frozen bb33250
binary and WDL15 package are inputs only; all outputs stay under build/n5/tm07.
"""
from __future__ import annotations

import hashlib
import os
from pathlib import Path
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT.parent.parent
OUT = ROOT / "build" / "n5" / "tm07"
LLVM = WORK / "llvm-mingw-20261202-ucrt-x86_64" / "bin"
CLANG = LLVM / "clang++.exe"
PROFDATA = LLVM / "llvm-profdata.exe"
NET = ROOT / "build" / "n5" / "recovery" / "N5-WDL15-TB-offline" / "wdl-15.bnn"
BASELINE = ROOT / "build" / "n5" / "n5.exe"
BASELINE_SHA = "694076e667baa2789d6d9b23a6947d1bd777a626183d79d8e7ca419e105af09e"
NET_SHA = "62d46835cd935d89960fbf58a2490d967483f38a3ad76f0128b1fbb92ec0ea19"
UNITS = "position movegen eval see tt nnue sha256 evaluator search uci main".split()
CORE_UNITS = "position movegen eval see tt nnue sha256 evaluator search uci".split()
PGO_FLAGS = [
    "-std=c++20", "-O3", "-DNDEBUG", "-march=znver3", "-mavx2", "-flto",
    "-static", "-pthread", "-Isrc", "-Wl,--stack,33554432", "-Wl,--threads=1",
]
TEST_FLAGS = [
    "-std=c++20", "-O2", "-march=znver3", "-mavx2", "-static", "-pthread",
    "-Isrc", "-Itests", "-Wl,--stack,33554432", "-Wl,--threads=1",
]


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def run(args: list[str | Path], *, cwd: Path, env=None, log: Path | None = None,
        timeout: int = 600) -> None:
    args = [str(x) for x in args]
    if log is None:
        subprocess.run(args, cwd=cwd, env=env, check=True, timeout=timeout)
    else:
        with log.open("w", encoding="utf-8", newline="\n") as f:
            subprocess.run(args, cwd=cwd, env=env, check=True, timeout=timeout,
                           stdout=f, stderr=subprocess.STDOUT)


def main() -> int:
    if sha256(BASELINE) != BASELINE_SHA or sha256(NET) != NET_SHA:
        raise SystemExit("frozen bb33250/WDL15 hash mismatch")
    if not CLANG.is_file() or not PROFDATA.is_file():
        raise SystemExit(f"LLVM toolchain missing: {CLANG}")
    OUT.mkdir(parents=True, exist_ok=True)
    os.chdir(ROOT)
    sources = [ROOT / "src" / f"{unit}.cpp" for unit in UNITS]
    run([CLANG, *PGO_FLAGS, "-fprofile-instr-generate", *sources, "-o", OUT / "instrument.exe"], cwd=ROOT)

    profraw = OUT / "bench.profraw"
    profdata = OUT / "bench.profdata"
    env = os.environ.copy()
    env["LLVM_PROFILE_FILE"] = str(profraw)
    run([OUT / "instrument.exe", "bench", "9", NET], cwd=OUT, env=env,
        log=OUT / "pgo-bench.log", timeout=900)
    if not profraw.is_file() or profraw.stat().st_size == 0:
        raise SystemExit("PGO bench did not produce profile data")
    run([PROFDATA, "merge", profraw, "-o", profdata], cwd=OUT)
    run([CLANG, *PGO_FLAGS, f"-fprofile-instr-use={profdata}",
         "-Werror=profile-instr-out-of-date", *sources, "-o", OUT / "candidate.exe"], cwd=ROOT)

    for name in ("perft", "search", "futility_check", "uci"):
        test = OUT / f"test_{name}.exe"
        source = ROOT / "tests" / f"test_{name}.cpp"
        run([CLANG, *TEST_FLAGS, *(ROOT / "src" / f"{unit}.cpp" for unit in CORE_UNITS),
             source, "-o", test], cwd=ROOT)
        run([test], cwd=OUT, log=OUT / f"test_{name}.log", timeout=300)
        print(f"PASS {name}: {(OUT / f'test_{name}.log').read_text(encoding='utf-8').splitlines()[-1]}", flush=True)

    qa_python = WORK / "qa-venv" / "Scripts" / "python.exe"
    run([qa_python, ROOT / "tests" / "test_see.py", OUT / "candidate.exe", "400"],
        cwd=ROOT, log=OUT / "test_see.log", timeout=300)
    print(f"PASS SEE: {(OUT / 'test_see.log').read_text(encoding='utf-8').splitlines()[-1]}", flush=True)

    commands = "uci\nsetoption name EvalFile value {}\nisready\nquit\n".format(NET)
    uci = subprocess.run([str(OUT / "candidate.exe")], input=commands, text=True,
                         cwd=OUT, capture_output=True, check=True, timeout=30)
    for expected in ("uciok", "info string EvalFile loaded: hidden 256", "readyok"):
        if expected not in uci.stdout.splitlines():
            raise SystemExit(f"UCI gate missing {expected!r}:\n{uci.stdout}")
    print("PASS UCI EvalFile load and readiness", flush=True)
    print(f"candidate={OUT / 'candidate.exe'}", flush=True)
    print(f"sha256={sha256(OUT / 'candidate.exe')}", flush=True)
    print(f"baseline_sha256={BASELINE_SHA}", flush=True)
    print(f"network_sha256={NET_SHA}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

