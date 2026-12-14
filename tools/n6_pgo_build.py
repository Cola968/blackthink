#!/usr/bin/env python3
"""Reproducible Clang PGO builds for the H512 inference path (build only, no benchmark). Same flags as the production W39 build
(tools/n5_build_w39.py: llvm-mingw clang++ -O3 -march=znver3 -mavx2 -flto -static, 32 MiB stack) but the profile can be trained
with a chosen network. The production profile was trained with the (H256) wdl-15 net, so a profile trained with the H512 net is
the candidate. PGO changes code layout only; parity must still be proven with n6_nnue_opt_parity.py.
usage: n6_pgo_build.py --src-root <worktree> --out <dir> --name <tag> --train-net <bnn> [--no-pgo] [--defines NAME ...]"""
import argparse, hashlib, os, subprocess as sp
from pathlib import Path

WORK = Path(__file__).resolve().parents[2]
BIN = WORK / "llvm-mingw-20261202-ucrt-x86_64" / "bin"
SRC = "position movegen eval search see tt uci nnue sha256 evaluator main".split()
FLAGS = ["-std=c++20", "-O3", "-DNDEBUG", "-march=znver3", "-mavx2", "-flto", "-static", "-pthread", "-Isrc", "-Wl,--stack,33554432", "-Wl,--threads=1"]


def run(*cmd, **kw):
    sp.run([str(c) for c in cmd], check=True, creationflags=sp.BELOW_NORMAL_PRIORITY_CLASS, **kw)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src-root", required=True); ap.add_argument("--out", required=True); ap.add_argument("--name", required=True)
    ap.add_argument("--train-net", required=True); ap.add_argument("--train-depth", default="9"); ap.add_argument("--no-pgo", action="store_true")
    ap.add_argument("--cpu-released-confirmed", action="store_true")
    a = ap.parse_args()
    if not a.cpu_released_confirmed: raise SystemExit("compiling with LTO+PGO is CPU heavy: run only with a released CPU slot")
    root = Path(a.src_root).resolve(); os.chdir(root)
    out = Path(a.out).resolve() / a.name; out.mkdir(parents=True, exist_ok=True)
    src = [f"src/{f}.cpp" for f in SRC]
    cxx = BIN / "clang++.exe"
    if a.no_pgo:
        run(cxx, *FLAGS, *src, "-o", out / f"{a.name}.exe")
    else:
        run(cxx, *FLAGS, "-fprofile-instr-generate", *src, "-o", out / "train.exe")
        os.environ["LLVM_PROFILE_FILE"] = str(out / "train.profraw")
        run(out / "train.exe", "bench", a.train_depth, a.train_net)
        run(BIN / "llvm-profdata.exe", "merge", out / "train.profraw", "-o", out / "prof.profdata")
        run(cxx, *FLAGS, f"-fprofile-instr-use={out / 'prof.profdata'}", "-Werror=profile-instr-out-of-date", *src, "-o", out / f"{a.name}.exe")
    exe = out / f"{a.name}.exe"
    h = hashlib.sha256(exe.read_bytes()).hexdigest()
    (out / "build.json").write_text(__import__("json").dumps({"name": a.name, "src_root": str(root), "exe_sha256": h, "pgo": not a.no_pgo,
        "train_net_sha256": hashlib.sha256(Path(a.train_net).read_bytes()).hexdigest(), "flags": FLAGS}, indent=1))
    print(a.name, h)


if __name__ == "__main__":
    main()
