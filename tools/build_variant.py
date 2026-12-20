import subprocess, sys, os
from pathlib import Path
W = Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work'); F = W / 'gen2-run/fastcheck'; sys.path.insert(0, str(W / 'bt-nr/tools'))
from n6_leases import Lease
CM = W / 'pytorch-v05-cu132/Lib/site-packages/cmake/data/bin'; env = {**os.environ, 'PATH': str(W / 'llvm-mingw-20261202-ucrt-x86_64/bin') + os.pathsep + str(CM) + os.pathsep + os.environ['PATH']}
def build(src, name, extra_cxx='', extra_ld='', targets=('blackthink', 'test_search', 'test_perft')):
    B = F / f'build-{name}'
    def sh(c): r = subprocess.run(list(map(str, c)), cwd=str(F / src), env=env, capture_output=True, text=True); print(name, r.returncode, (r.stdout + r.stderr)[-200:].replace('\n', ' | ')); return r.returncode
    if sh([CM / 'cmake.exe', '-S', F / src, '-B', B, '-G', 'Ninja', '-DCMAKE_BUILD_TYPE=Release', f'-DCMAKE_CXX_COMPILER={W / "llvm-mingw-20261202-ucrt-x86_64/bin/clang++.exe"}', f'-DCMAKE_MAKE_PROGRAM={W / "pytorch-v05-cu132/Scripts/ninja.exe"}', f'-DPython3_EXECUTABLE={W / "pytorch-v05-cu132/Scripts/python.exe"}',
            f'-DCMAKE_CXX_FLAGS_RELEASE=-O3 -DNDEBUG {extra_cxx}', f'-DCMAKE_EXE_LINKER_FLAGS=-static -Wl,--stack,67108864 {extra_ld}']): return
    sh([CM / 'cmake.exe', '--build', B, '-j', '2', '--target', *targets])
if __name__ == '__main__':
    with Lease(W / 'gen2-run', 'cpu_fixed', units=2, owner='claude-fastcheck', note='FastCheck variant builds A/B', max_hold=1800, timeout=7200):
        build('src-base', 'A'); build('src-fc', 'B')
