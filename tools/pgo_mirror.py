"""Variants C (PGO on baseline source) and D (PGO on FastCheck source). Profile training roots are SYNTHETIC (own random 12-ply roots, seed 777, not from audit/benchmark/holdout data); benchmark positions are separate."""
import subprocess, sys, os, random, glob, shutil
from pathlib import Path
import chess
sys.path.insert(0, str(Path(__file__).parent))
from build_variant import F, W, env, CM
from n6_leases import Lease
NET = str(W / 'gen2-run/n7/h512-n7a-g13.bnn'); P = F / 'pgo'; P.mkdir(exist_ok=True)
random.seed(777); roots = []
while len(roots) < 160:
    b = chess.Board()
    for _ in range(random.randint(10, 40)):
        m = list(b.legal_moves)
        if not m: break
        b.push(random.choice(m))
    if not b.is_game_over(): roots.append(b.fen())
(P / 'pgo-roots.txt').write_text('\n'.join(roots))
def sh(cmd, cwd, t=900):
    r = subprocess.run(list(map(str, cmd)), cwd=str(cwd), env=env, capture_output=True, text=True, timeout=t); print(cmd[0].name if hasattr(cmd[0], 'name') else cmd[0], r.returncode, (r.stdout + r.stderr)[-200:].replace('\n', ' | ')); return r.returncode
def cfg(src, B, cxx, ld=''):
    return sh([CM / 'cmake.exe', '-S', F / src, '-B', B, '-G', 'Ninja', '-DCMAKE_BUILD_TYPE=Release', f'-DCMAKE_CXX_COMPILER={W / "llvm-mingw-20261202-ucrt-x86_64/bin/clang++.exe"}', f'-DCMAKE_MAKE_PROGRAM={W / "pytorch-v05-cu132/Scripts/ninja.exe"}', f'-DPython3_EXECUTABLE={W / "pytorch-v05-cu132/Scripts/python.exe"}',
               f'-DCMAKE_CXX_FLAGS_RELEASE=-O3 -DNDEBUG {cxx}', f'-DCMAKE_EXE_LINKER_FLAGS=-static -Wl,--stack,67108864 {ld}'], F)
def pgo(src, name):
    prof = P / f'prof-{name}'; shutil.rmtree(prof, ignore_errors=True); prof.mkdir()
    Bi = F / f'build-{name}-inst'; Bf = F / f'build-{name}'
    if cfg(src, Bi, f'-fprofile-instr-generate={prof}/p%p.profraw', f'-fprofile-instr-generate'): return
    if sh([CM / 'cmake.exe', '--build', Bi, '-j', '2', '--target', 'blackthink'], F, 1200): return
    p = subprocess.Popen([str(Bi / 'blackthink.exe')], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1, env=env)
    tx = lambda s: (p.stdin.write(s + '\n'), p.stdin.flush())
    tx(f'setoption name EvalFile value {NET}'); tx('isready')
    while 'readyok' not in p.stdout.readline(): pass
    for fen in roots:
        tx('position fen ' + fen); tx('go nodes 100000')
        while not p.stdout.readline().startswith('bestmove'): pass
    tx('quit'); p.wait(30)
    raws = glob.glob(str(prof / '*.profraw')); print(name, 'profraw', len(raws))
    if not raws or sh([W / 'llvm-mingw-20261202-ucrt-x86_64/bin/llvm-profdata.exe', 'merge', '-o', prof / 'merged.profdata', *raws], F): return
    if cfg(src, Bf, f'-fprofile-instr-use={prof}/merged.profdata -Wno-profile-instr-unprofiled -Wno-profile-instr-out-of-date'): return
    sh([CM / 'cmake.exe', '--build', Bf, '-j', '2', '--target', 'blackthink'], F, 1200)
with Lease(W / 'gen2-run', 'cpu_fixed', units=2, owner='claude-fastcheck', note='PGO builds MC/MD (mirror source, N7-A net)', max_hold=3000, timeout=7200):
    pgo('src-mbase', 'MC'); pgo('src-mfc', 'MD')
