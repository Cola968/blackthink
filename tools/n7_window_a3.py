#!/usr/bin/env python3
"""Window A (owner-approved): technical tests of BTNN v3 / A3-Wide at cb8b483f in an isolated detached worktree.
Lease cpu_fixed 2 units, ninja -j2, tests serial, no GPU, 20 min budget. No NPS or strength claim."""
import os, subprocess, sys, time
from pathlib import Path
W = Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work'); R = W / 'gen2-run'; sys.path.insert(0, str(W / 'bt-nr/tools'))
from n6_leases import Lease
S = W / 'bt-windowA2'; B = R / 'n7/window-a3/build'; O = R / 'n7/window-a3'; O.mkdir(parents=True, exist_ok=True)
LL = W / 'llvm-mingw-20261202-ucrt-x86_64/bin'; PY = str(W / 'pytorch-v05-cu132/Scripts/python.exe'); SC = W / 'pytorch-v05-cu132/Scripts'
env = dict(os.environ, PATH=f'{LL};{SC};' + os.environ['PATH'], CUDA_VISIBLE_DEVICES='-1', OMP_NUM_THREADS='2', MKL_NUM_THREADS='2', PYTHONDONTWRITEBYTECODE='1')
T_END = None
def step(name, cmd):
    t = time.time(); left = max(30, T_END - t)
    with open(O / f'{name}.log', 'w', encoding='utf-8', errors='replace') as f:
        try: rc = subprocess.run(cmd, stdout=f, stderr=subprocess.STDOUT, env=env, cwd=str(O), timeout=left, creationflags=0x4000 | 0x08000000).returncode
        except subprocess.TimeoutExpired: rc = 'TIMEOUT'
    with open(O / 'summary.txt', 'a') as f: f.write(f'{time.strftime("%T")} {name} rc={rc} {time.time() - t:.0f}s\n')
    return rc
with Lease(R, 'cpu_fixed', units=2, owner='claude-window-a3', note='Window A rerun with Codex bench fix bd205108', max_hold=1800, timeout=6 * 3600):
    (O / 'summary.txt').write_text(time.strftime('%F %T') + ' lease granted, head ' + subprocess.run(['git', '-C', str(S), 'rev-parse', 'HEAD'], capture_output=True, text=True).stdout)
    T_END = time.time() + 1200
    ok = step('configure', [str(SC / 'cmake.exe'), '-S', str(S), '-B', str(B), '-G', 'Ninja', f'-DCMAKE_MAKE_PROGRAM={SC / "ninja.exe"}', f'-DCMAKE_CXX_COMPILER={LL / "clang++.exe"}',
                             '-DCMAKE_BUILD_TYPE=Release', f'-DPython3_EXECUTABLE={PY}', f'-DBT_PYTHON={PY}', '-DBT_ENABLE_RESOURCE_TESTS=ON']) == 0
    ok = ok and step('build', [str(SC / 'cmake.exe'), '--build', str(B), '-j', '2']) == 0
    if ok:
        ct = [str(SC / 'ctest.exe'), '--test-dir', str(B), '--output-on-failure', '-j', '1']
        step('tests-nnue', ct + ['-R', '^(nnue|nnue_kb|nnue_mirror|nnue_expand)$'])
        step('tests-core', ct + ['-R', '^(perft|search|uci|tt_halfmove|n6_correctness)$'])
        step('tests-train', ct + ['-R', '^nnue_train$'])
    with open(O / 'summary.txt', 'a') as f: f.write(time.strftime('%T') + ' done\n')
