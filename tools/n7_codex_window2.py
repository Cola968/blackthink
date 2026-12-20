import subprocess, sys, time, os
from pathlib import Path
W = Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work'); R = W / 'gen2-run'; sys.path.insert(0, str(W / 'bt-nr' / 'tools'))
from n6_leases import Lease
D = R / 'codex-window' / sys.argv[1]; B = D / 'build'; LOG = R / 'codex-window' / f'result2-{sys.argv[1]}.log'
CM = W / 'pytorch-v05-cu132/Lib/site-packages/cmake/data/bin'; env = {**os.environ, 'PATH': str(W / 'llvm-mingw-20261202-ucrt-x86_64/bin') + os.pathsep + str(CM) + os.pathsep + os.environ['PATH']}
def sh(cmd, to):
    with open(LOG, 'a') as f:
        f.write('\n$ ' + ' '.join(map(str, cmd)) + '\n'); f.flush(); t = time.time()
        try: rc = subprocess.run(list(map(str, cmd)), stdout=f, stderr=subprocess.STDOUT, cwd=str(D), timeout=to, env=env).returncode
        except subprocess.TimeoutExpired: rc = 'TIMEOUT'
        f.write(f'-> rc {rc} in {time.time()-t:.0f}s\n')
with Lease(R, 'cpu_fixed', units=3, owner='codex-reservation', note='CODEX-N7 window B part 2 (keep-going build + ctest, run by Claude)', max_hold=900, timeout=3600):
    sh([CM / 'cmake.exe', '--build', B, '-j', '2', '--', '-k', '0'], 500)
    sh([CM / 'ctest.exe', '--test-dir', B, '-j', '1', '--timeout', '120', '--output-on-failure'], 380)
