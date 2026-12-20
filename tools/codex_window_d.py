#!/usr/bin/env python3
"""Window D (<=30 min): isolated build (ninja -j2 = max 2 build workers, -k 0) and SERIAL ctest (one engine test process) of a worktree. No GPU, no SPRT/benchmarks.
Usage: codex_window_d.py <worktree> <tag> [--fix-test-names]   Lease cpu_fixed 2 units (owner codex-window-d). Logs: gen2-run/codex-window/<tag>/.
Test executables are linked with a 64 MiB stack (like the release exe); --fix-test-names applies the local-copy-only rename pawn_hist_ -> pawn_history_ in tests/test_search.cpp of the BUILD COPY (the worktree is copied first)."""
import os, shutil, subprocess, sys, time
from pathlib import Path
W = Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work'); sys.path.insert(0, str(W / 'bt-nr/tools'))
from n6_leases import Lease
wt = Path(sys.argv[1]); tag = sys.argv[2]; fix = '--fix-test-names' in sys.argv
OUT = W / 'gen2-run/codex-window' / tag; shutil.rmtree(OUT, ignore_errors=True); OUT.mkdir(parents=True)
CM = W / 'pytorch-v05-cu132/Lib/site-packages/cmake/data/bin'; env = {**os.environ, 'PATH': str(W / 'llvm-mingw-20261202-ucrt-x86_64/bin') + os.pathsep + str(CM) + os.pathsep + os.environ['PATH']}
def sh(c, log, cwd, t):
    with open(OUT / log, 'w', encoding='utf-8') as f:
        try: r = subprocess.run(list(map(str, c)), cwd=str(cwd), env=env, stdout=f, stderr=subprocess.STDOUT, timeout=t); return r.returncode
        except subprocess.TimeoutExpired: f.write('\nTIMEOUT\n'); return -999
with Lease(W / 'gen2-run', 'cpu_fixed', units=2, owner='codex-window-d', note=f'Window D {tag}: build -j2 + serial ctest', max_hold=1900, timeout=3 * 3600):
    t0 = time.time(); src = OUT / 'src'; shutil.copytree(wt, src, ignore=shutil.ignore_patterns('.git', 'build*'))
    if fix:
        p = src / 'tests/test_search.cpp'; p.write_text(p.read_text(encoding='utf-8').replace('.pawn_hist_)', '.pawn_history_)') if False else __import__('re').sub(r'\bpawn_hist_\b', 'pawn_history_', p.read_text(encoding='utf-8')), encoding='utf-8')
    B = OUT / 'build'
    rc = sh([CM / 'cmake.exe', '-S', src, '-B', B, '-G', 'Ninja', '-DCMAKE_BUILD_TYPE=Release', f'-DCMAKE_CXX_COMPILER={W / "llvm-mingw-20261202-ucrt-x86_64/bin/clang++.exe"}', f'-DCMAKE_MAKE_PROGRAM={W / "pytorch-v05-cu132/Scripts/ninja.exe"}',
             f'-DPython3_EXECUTABLE={W / "pytorch-v05-cu132/Scripts/python.exe"}', '-DCMAKE_CXX_FLAGS_RELEASE=-O3 -DNDEBUG', '-DCMAKE_EXE_LINKER_FLAGS=-Wl,--stack,67108864'], 'configure.log', src, 300)
    rb = sh([CM / 'cmake.exe', '--build', B, '-j', '2', '--', '-k', '0'], 'build.log', src, 1200)
    rt = -1 if rb != 0 else sh([CM / 'ctest.exe', '--test-dir', B, '-j', '1', '--timeout', '300', '--output-on-failure'], 'ctest.log', src, 1500)
    (OUT / 'summary.txt').write_text(f'tag {tag} worktree {wt} configure {rc} build {rb} ctest {rt} seconds {time.time() - t0:.0f}\n')
