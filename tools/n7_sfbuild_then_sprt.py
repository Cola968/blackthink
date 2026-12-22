#!/usr/bin/env python3
"""Builds Stockfish 12 and 15 from the official sources at the boundary after the running MAX-A2 match. The file name contains 'sprt.py'
on purpose: the night runner does not start a new match while such a process exists, so the compile never competes with a timed game.
One thread after the other, inside the four night CPUs."""
import ctypes, json, subprocess, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
W = Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work'); D = W / 'ext-engines/bench-20261222'; Q = W / 'gen2-run/pipeline'
CXX = W / 'llvm-mingw-20261202-ucrt-x86_64/bin/clang++.exe'; NOWIN = 0x08000000
NET = {12: 'nn-82215d0fd0df.nnue', 15: 'nn-6877cd24400e.nnue'}

def L(m): open(D / 'build.log', 'a', encoding='utf-8').write(time.strftime('%F %T ') + m + '\n')
def matches():
    q = "@(Get-CimInstance Win32_Process -Filter \"Name like 'python%'\" | Where-Object { $_.CommandLine -match 'tools.sprt\\.py' }).Count"
    return subprocess.run(['powershell', '-NoProfile', '-Command', q], capture_output=True, text=True, creationflags=NOWIN, timeout=60).stdout.strip()

def build(v):
    out = D / f'build/stockfish-{v}.exe'
    if out.exists(): return True
    src = next((D / f'src-stockfish-{v}/x').iterdir()) / 'src'; (src / NET[v]).write_bytes((D / f'net-sf{v}/{NET[v]}').read_bytes())
    cmd = [str(CXX), '-std=c++17', '-O3', '-DNDEBUG', '-DIS_64BIT', '-DUSE_PTHREADS', '-DUSE_POPCNT', '-DUSE_AVX2', '-DUSE_SSE41', '-DUSE_SSSE3', '-DUSE_SSE2', '-DUSE_PEXT',
           '-DARCH=x86-64-bmi2', '-mavx2', '-mbmi2', '-msse4.1', '-mpopcnt', '-march=znver3', '-static', '-pthread', '-Wl,--stack,8388608', '-I.'] + \
          [str(p.relative_to(src)) for p in sorted(src.rglob('*.cpp'))] + ['-o', str(out)]
    out.parent.mkdir(exist_ok=True); t = time.time()
    with open(D / f'build-sf{v}.log', 'w') as f: rc = subprocess.run(cmd, cwd=str(src), stdout=f, stderr=subprocess.STDOUT, creationflags=0x4000 | NOWIN, timeout=900).returncode
    L(f'Stockfish {v}: compiler rc={rc} after {time.time() - t:.0f} s'); return rc == 0

def main():
    k32 = ctypes.windll.kernel32; k32.GetCurrentProcess.restype = ctypes.c_void_p
    k32.SetProcessAffinityMask(ctypes.c_void_p(k32.GetCurrentProcess()), ctypes.c_size_t(0x55))
    L('waiting for the end of the MAX-A2 match')
    end = time.time() + 7 * 3600
    while time.time() < end:
        if (Q / 'max-a2-vs-champion-30p0.3/status.json').exists() and matches() == '0': break
        time.sleep(20)
    else:
        L('gave up: the match did not end in time'); return
    import n7_bench_probe
    for v in (12, 15):
        try:
            if build(v): n7_bench_probe.main([f'stockfish-{v}']); L(f'Stockfish {v}: ' + json.dumps(json.loads((D / 'engines.json').read_text())[f'stockfish-{v}'])[:200])
        except Exception as e: L(f'Stockfish {v} failed: {e!r}')
    L('build done, matches may continue')

if __name__ == '__main__':
    main()
