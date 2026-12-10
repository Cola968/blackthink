#!/usr/bin/env python3
"""Isolated GCC PGO+LTO build; fail closed on missing profiles or bench mismatch."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

N4_SHA = "f2a1afaa4a646ea7fb82253fcf739df46c3cc4bed052e522c620b616851b53d1"
CORE = "position movegen eval search see tt uci nnue sha256 evaluator".split()

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def trace(output):
    rows = [line for line in output.splitlines() if " -> bestmove " in line]
    nodes = re.findall(r"^Nodes searched: (\d+)$", output, re.M)
    if len(rows) != 8 or len(nodes) != 1:
        raise ValueError("incomplete bench")
    return rows, int(nodes[0])

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source", type=Path, default=Path(__file__).resolve().parents[1])
    p.add_argument("--net", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--cxx", default="g++")
    p.add_argument("--profile-depth", type=int, default=10)
    p.add_argument("--bench-depth", type=int, default=8)
    p.add_argument("--runtime-dll-dir", type=Path, help="explicit Windows runtime fallback; no static flag")
    a = p.parse_args()
    src, net, out = a.source.resolve(), a.net.resolve(), a.out.resolve()
    if digest(net) != N4_SHA:
        p.error("wrong N4 network")
    if min(a.profile_depth, a.bench_depth) < 1:
        p.error("depth must be positive")
    if out.exists():
        p.error("use an unused output directory (no stale profiles)")
    compiler = shutil.which(a.cxx)
    if not compiler:
        p.error("GCC compiler missing")
    version = subprocess.check_output([compiler, "--version"], text=True)
    if "clang" in version.lower() or "free software foundation" not in version.lower():
        p.error("this script supports GCC only; LLVM requires llvm-profdata")
    if os.name == "nt":
        import ctypes
        ctypes.windll.kernel32.SetErrorMode(0x0001 | 0x0002)
    out.mkdir(parents=True)
    profile = out / "profile"
    profile.mkdir()
    ext = ".exe" if os.name == "nt" else ""
    target = out / ("engine" + ext)
    baseline = out / ("baseline" + ext)
    final = out / ("N4-Fast-pgo" + ext)
    flags = ["-std=c++20", "-O3", "-DNDEBUG", "-march=znver3", "-flto", "-pthread", "-I"+str(src/"src")]
    if os.name == "nt":
        if a.runtime_dll_dir:
            dlls = list(a.runtime_dll_dir.glob("*.dll"))
            if not dlls:
                p.error("runtime directory contains no DLLs")
            for dll in dlls:
                shutil.copy2(dll, out / dll.name)
        else:
            flags += ["-static"]
    sources = [str(src/"src"/(x+".cpp")) for x in CORE+["main"]]
    commands = []
    def run(args, name):
        commands.append(list(map(str, args)))
        with (out / (name+".log")).open("w", encoding="utf-8") as log:
            subprocess.run(list(map(str,args)), cwd=out, stdout=log, stderr=subprocess.STDOUT, check=True, timeout=1800)
        return (out / (name+".log")).read_text(encoding="utf-8")
    def build(binary, extra, name):
        run([compiler,*flags,*extra,*sources,"-o",binary], name)
    build(baseline, [], "build-baseline")
    gold = trace(run([baseline,"bench",a.bench_depth,net],"bench-baseline"))
    build(target, ["-fprofile-generate="+str(profile)], "build-instrumented")
    run([target,"bench",a.profile_depth,net],"bench-profile")
    if not list(profile.rglob("*.gcda")):
        raise RuntimeError("no GCC profile files generated")
    build(target, ["-fprofile-use="+str(profile), "-fprofile-correction","-Werror=missing-profile","-Werror=coverage-mismatch"],"build-pgo")
    candidate = trace(run([target,"bench",a.bench_depth,net],"bench-pgo"))
    if candidate != gold:
        raise RuntimeError("PGO changed deterministic bench traces; no release artifact")
    if digest(net) != N4_SHA:
        raise RuntimeError("network changed during build")
    shutil.copy2(target, final)
    (out/"report.json").write_text(json.dumps({"net_sha256":N4_SHA,"binary_sha256":digest(final),
        "baseline_sha256":digest(baseline),"bench_nodes":gold[1],"trace":gold[0],
        "compiler":version,"commands":commands,"status":"bench-parity-only; SPRT pending"},indent=2)+"\n")
    print(final)

if __name__ == "__main__":
    main()
