#!/usr/bin/env python3
"""Codex window B executed by Claude as lease holder (owner codex-reservation, cpu_fixed units=3, max 900 s). Starts after R0/R3 verdict.json.
Isolated: `git archive` of the Codex research branch into gen2-run/codex-window/<sha>; build with <=2 workers; CTest serial; no GPU/SPRT/benchmark. Results -> gen2-run/codex-window/result-<sha>.log (no test logic is written or altered)."""
import subprocess, sys, time, os, shutil, tarfile, io
from pathlib import Path
W = Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work'); R = W / 'gen2-run'; sys.path.insert(0, str(W / 'bt-nr' / 'tools'))
from n6_leases import Lease
BR = sys.argv[1] if len(sys.argv) > 1 else 'origin/codex/n7-advanced-search-20261220'
REPO = W / 'bt-n51'; CM = W / 'pytorch-v05-cu132/Lib/site-packages/cmake/data/bin'; NINJA = W / 'pytorch-v05-cu132/Scripts/ninja.exe'; CXX = W / 'llvm-mingw-20261202-ucrt-x86_64/bin/clang++.exe'; PY = W / 'pytorch-v05-cu132/Scripts/python.exe'
OUT = R / 'codex-window'; OUT.mkdir(exist_ok=True)
def sh(cmd, log, to):
    t = time.time()
    with open(log, 'a') as f:
        f.write('\n$ ' + ' '.join(map(str, cmd)) + '\n'); f.flush()
        try: rc = subprocess.run(list(map(str, cmd)), stdout=f, stderr=subprocess.STDOUT, cwd=str(D), timeout=to, env={**os.environ, 'PATH': str(W / 'llvm-mingw-20261202-ucrt-x86_64/bin') + os.pathsep + str(CM) + os.pathsep + os.environ['PATH']}).returncode
        except subprocess.TimeoutExpired: rc = 'TIMEOUT'
        f.write(f'-> rc {rc} in {time.time()-t:.0f}s\n')
    return rc
V = R / 'queue-gen13-rtests' / 'verdict.json'
while not V.exists() and not (OUT / 'START_NOW').exists(): time.sleep(60)
b_ = BR.split('/', 1)[1]; subprocess.run(['git', '-C', str(REPO), 'fetch', '-q', 'origin', f'+refs/heads/{b_}:refs/remotes/origin/{b_}'], check=True)
sha = subprocess.check_output(['git', '-C', str(REPO), 'rev-parse', BR], text=True).strip(); D = OUT / sha[:12]; LOG = OUT / f'result-{sha[:12]}.log'
if D.exists(): shutil.rmtree(D)
D.mkdir(); data = subprocess.check_output(['git', '-C', str(REPO), 'archive', sha]); tarfile.open(fileobj=io.BytesIO(data)).extractall(D)
LOG.write_text(f'branch {BR} sha {sha} start {time.strftime("%F %T")}\n')
with Lease(R, 'cpu_fixed', units=3, owner='codex-reservation', note='CODEX-N7-20261220-1200-SEARCH-REGRESSIONS window B (run by Claude)', max_hold=900, timeout=7200):
    t0 = time.time(); B = D / 'build'
    rc = sh([CM / 'cmake.exe', '-S', D, '-B', B, '-G', 'Ninja', '-DCMAKE_BUILD_TYPE=Release', f'-DCMAKE_CXX_COMPILER={CXX}', f'-DCMAKE_MAKE_PROGRAM={NINJA}', f'-DPython3_EXECUTABLE={PY}'], LOG, 120)
    if rc == 0: rc = sh([CM / 'cmake.exe', '--build', B, '-j', '2'], LOG, max(60, 600 - (time.time() - t0)))
    if rc == 0: sh([CM / 'ctest.exe', '--test-dir', B, '-j', '1', '--output-on-failure', '--timeout', '120'], LOG, max(60, 840 - (time.time() - t0)))
    sh([CM / 'ctest.exe', '--test-dir', B, '-N'], LOG, 30)
    with open(LOG, 'a') as f: f.write(f'end {time.strftime("%F %T")} total {time.time()-t0:.0f}s\n')
