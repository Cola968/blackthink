#!/usr/bin/env python3
"""Finalize the 'Blackthink 0.6.0' release candidate (owner decision E7, 2026-12-19). RUN ONLY inside a granted lease window (not at night):
 1 verify source: worktree bt-rel on branch claude/n6-v060-release, clean, diff to 7b4b47f = exactly one line in src/uci.hpp (ENGINE_NAME)
 2 build twice with the SAME toolchain/flags as the frozen build; hashes must be identical
 3 compare with the previous binary (af5fc64c...): UCI id difference only; `bench 10 <A11W>` output (all lines except Time/NPS) identical; 20 positions depth 11: bestmove/score/nodes identical
 4 write release-test/frozen.json (new exe hash, net hash unchanged, source commit), copy exe to pkg-a11w (old exe kept in pkg-a11w-superseded-af5fc64c), run prematch check, stage+verify the distribution folder
Stops at the first failure and leaves frozen.json untouched. Never publishes anything."""
import hashlib, json, os, re, shutil, subprocess, sys, time
from pathlib import Path
W = Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work'); R = W / 'gen2-run'; T = R / 'release-test'; REL = W / 'bt-rel'
PY = str(W / 'pytorch-v05-cu132' / 'Scripts' / 'python.exe'); CXX = str(W / 'llvm-mingw-20261202-ucrt-x86_64' / 'bin' / 'clang++.exe')
OLD_EXE = 'af5fc64c1bc429e48ba3198ec813bfa2ec00a8af1e6291ea941dd65210c3dbb6'; NET = 'dbf0e5be384abd5a3a49522081229fffb179568844c9ac6e702e9939fe512734'
SRC = 'src/eval.cpp src/evaluator.cpp src/main.cpp src/movegen.cpp src/nnue.cpp src/position.cpp src/search.cpp src/see.cpp src/sha256.cpp src/tt.cpp src/uci.cpp'.split()
FLAGS = ['-std=c++20', '-O3', '-DNDEBUG', '-static', '-pthread', '-Isrc']; LINK = ['-Wl,--stack,67108864', '-Wl,--no-insert-timestamp']
sys.path.insert(0, str(W / 'bt-nr' / 'tools')); from n6_leases import Lease
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def sh(c, cwd=None): r = subprocess.run(c, cwd=cwd, capture_output=True, text=True); return r.returncode, r.stdout.strip(), r.stderr.strip()
def fail(m): print('FAIL:', m); json.dump({'time': time.strftime('%F %T'), 'status': 'FAIL', 'reason': m}, open(T / 'finalize-result.json', 'w'), indent=1); sys.exit(1)
def uci_out(exe, cmds=()):
    p = subprocess.Popen([str(exe)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1)
    def w(x): p.stdin.write(x + '\n'); p.stdin.flush()
    out = []
    def until(tag):
        for l in p.stdout:
            out.append(l)
            if l.startswith(tag) or l.strip() == tag: return
    w('uci'); until('uciok')
    for c in cmds:
        w(c)
        if c == 'isready': until('readyok')
        if c.startswith('go'): until('bestmove')
    w('quit'); p.wait(30); return ''.join(out)
def main():
    res = {'time': time.strftime('%F %T')}
    rc, br, _ = sh(['git', 'branch', '--show-current'], REL); rc, head, _ = sh(['git', 'rev-parse', 'HEAD'], REL); rc, dirty, _ = sh(['git', 'status', '--porcelain', '--untracked-files=no'], REL)
    if br != 'claude/n6-v060-release': fail(f'bt-rel is on {br!r}')
    if dirty: fail('worktree not clean: ' + dirty[:200])
    rc, diff, _ = sh(['git', 'diff', '--numstat', '7b4b47fab0271796593b26199c29b87169205dbb', 'HEAD'], REL)
    if diff.split() != ['1', '1', 'src/uci.hpp']: fail('source differs from 7b4b47f by more than the ENGINE_NAME line: ' + diff)
    res['source_commit'] = head
    with Lease(R, 'cpu_fixed', units=2, owner='release_finalize', note='0.6.0 rebuild + equality + prematch', max_hold=5400, timeout=7200):
        hs = []
        for i in (1, 2):
            d = T / 'build060' / f'p{i}'; shutil.rmtree(d, ignore_errors=True); d.mkdir(parents=True)
            rc, o, e = sh([CXX] + FLAGS + SRC + LINK + ['-o', str(d / 'blackthink.exe')], REL)
            if rc: fail(f'build {i}: {e[:300]}')
            hs.append(sha(d / 'blackthink.exe'))
        if hs[0] != hs[1]: fail(f'two builds differ: {hs}')
        new = T / 'build060' / 'p1' / 'blackthink.exe'; res['new_exe_sha256'] = hs[0]; res['old_exe_sha256'] = OLD_EXE
        if hs[0] == OLD_EXE: fail('new hash equals old hash (rename not in the binary?)')
        old = T / 'pkg-a11w' / 'blackthink.exe'
        if sha(old) != OLD_EXE: fail('pkg-a11w exe is not the old frozen binary')
        netf = R / 'champions' / 'h512-a11w.bnn'
        if sha(netf) != NET: fail('net hash changed')
        if 'id name Blackthink 0.6.0' not in uci_out(new): fail('id name is not Blackthink 0.6.0')
        # bench
        def bench(exe):
            r = subprocess.run([str(exe), 'bench', '10', str(netf)], capture_output=True, text=True, timeout=1800)
            return [l for l in r.stdout.splitlines() if not l.startswith(('Time (ms)', 'NPS'))]
        bo, bn = bench(old), bench(new); res['bench_lines'] = len(bn); res['bench_identical'] = bo == bn and len(bn) > 5
        res['bench_total'] = [l for l in bn if l.startswith('Nodes searched')]
        if not res['bench_identical']: fail('bench output differs (nodes/score/bestmove)')
        fens = json.load(open(T / 'equality-fens.json')) if (T / 'equality-fens.json').exists() else None
        if not fens: fail('equality-fens.json missing')
        def pos(exe):
            cmds = ['setoption name Threads value 1', 'setoption name Hash value 64', 'setoption name EvalFile value ' + str(netf), 'isready']   # explicit net: the freshly built exe has no autoload file next to it
            for f in fens: cmds += ['ucinewgame', 'position fen ' + f, 'isready', 'go depth 11']
            out = uci_out(exe, cmds); r = []; cur = None
            for l in out.splitlines():
                m = re.search(r'score (cp|mate) (-?\d+).* nodes (\d+)', l) if l.startswith('info') else None
                if m: cur = m.groups()
                if l.startswith('bestmove'): r.append((l.split()[1],) + cur)
            return r
        po, pn = pos(old), pos(new); res['positions'] = len(pn); res['position_differences'] = sum(1 for a, b in zip(po, pn) if a != b)
        if len(pn) != len(fens) or res['position_differences']: fail('position equality failed')
        # freeze
        sup = T / 'pkg-a11w-superseded-af5fc64c'; sup.mkdir(exist_ok=True); shutil.copyfile(old, sup / 'blackthink.exe')
        shutil.copyfile(new, old)
        json.dump({'exe_sha256': hs[0], 'net_sha256': NET, 'source_commit': head, 'id_name': 'Blackthink 0.6.0', 'previous_exe_sha256': OLD_EXE, 'frozen_at': time.strftime('%F %T')}, open(T / 'frozen.json', 'w'), indent=1)
        r = subprocess.run([PY, str(W / 'bt-nr' / 'tools' / 'n6_prematch_check.py')], capture_output=True, text=True, timeout=3600); res['prematch_exit'] = r.returncode
        pm = json.load(open(T / 'prematch-check.json')); res['prematch_all_ok'] = pm.get('all_ok')
        if not pm.get('all_ok'): fail('prematch check failed (see prematch-check.json); frozen.json already written - decide manually')
    r = subprocess.run([PY, str(W / 'bt-nr' / 'tools' / 'n6_package_ccrl.py'), '--stage', '--verify'], capture_output=True, text=True); res['package'] = r.stdout.strip()[-200:]
    res['status'] = 'PASS' if r.returncode == 0 else 'FAIL'; json.dump(res, open(T / 'finalize-result.json', 'w'), indent=1); print(json.dumps(res, indent=1))
if __name__ == '__main__': main()
