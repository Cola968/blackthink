#!/usr/bin/env python3
"""Build and regression-test the baseline and Codex's four isolated candidates (owner 2026-12-23): two CPU units (lease 'export'),
same compiler and flags for all (Release, no PGO), so that speed comparisons are like for like. Sources are not modified."""
import hashlib, json, os, subprocess, sys, time
from pathlib import Path

W = Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work'); R = W / 'gen2-run'; O = R / 'n7/codex'
sys.path.insert(0, str(W / 'bt-nr/tools'))
import n6_leases as nl

SRC = W / 'bt-codex-exp'
TOOLS = W / 'pytorch-v05-cu132/Scripts'
CXX = W / 'llvm-mingw-20261202-ucrt-x86_64/bin/clang++.exe'
CANDIDATES = {'base': '39f631be', 'cpu01-nnue-push': '46d034e2', 'cpu02-see-reuse': '8307a9c4',
              'search01-pawnhist': '7b303a8e', 'search02-capturelmr': 'a44054ad'}
NOWIN = 0x08000000 | 0x4000


def L(m):
    with open(O / 'builds.log', 'a', encoding='utf-8') as f:
        f.write(time.strftime('%F %T ') + m + '\n')


def sh(cmd, log, env=None):
    with open(log, 'a', encoding='utf-8', errors='replace') as f:
        return subprocess.run([str(x) for x in cmd], stdout=f, stderr=subprocess.STDOUT, creationflags=NOWIN, env=env).returncode


def main():
    O.mkdir(parents=True, exist_ok=True); SRC.mkdir(exist_ok=True)
    env = dict(os.environ, PATH=f"{CXX.parent};{TOOLS};{os.environ['PATH']}", CTEST_PARALLEL_LEVEL='1')
    res = json.loads((O / 'builds.json').read_text()) if (O / 'builds.json').exists() else {}
    with nl.Lease(str(R), 'export', units=2, owner='claude-codex-builds', note='build and ctest of Codex candidates', max_hold=3600, timeout=6 * 3600):
        for name, commit in CANDIDATES.items():
            if res.get(name, {}).get('done'):
                continue
            src = SRC / name; build = src / 'build-nopgo'
            if not src.exists():
                sh(['git', '-C', W / 'bt-nr', 'worktree', 'add', '--detach', src, commit], O / f'{name}.log')
            L(f'{name}: configure and build {commit}')
            rc = sh([TOOLS / 'cmake.exe', '-S', src, '-B', build, '-G', 'Ninja', '-DCMAKE_BUILD_TYPE=Release', f'-DCMAKE_CXX_COMPILER={CXX.as_posix()}',
                     f'-DCMAKE_MAKE_PROGRAM={(TOOLS / "ninja.exe").as_posix()}', f'-DPython3_EXECUTABLE={(TOOLS / "python.exe").as_posix()}'], O / f'{name}.log', env)
            rc = rc or sh([TOOLS / 'cmake.exe', '--build', build, '-j', '2'], O / f'{name}.log', env)
            entry = dict(commit=subprocess.run(['git', '-C', str(src), 'rev-parse', 'HEAD'], capture_output=True, text=True).stdout.strip(), build_rc=rc)
            if rc == 0:
                entry['ctest_rc'] = sh([TOOLS / 'ctest.exe', '--test-dir', build, '--output-on-failure', '-j', '1', '--timeout', '600'], O / f'{name}.ctest.log', env)
                entry['ctest_summary'] = [x for x in (O / f'{name}.ctest.log').read_text(errors='replace').splitlines() if 'tests passed' in x or '***' in x or 'FAILED' in x][-12:]
                exe = build / 'blackthink.exe'
                entry.update(exe=str(exe), sha256=hashlib.sha256(exe.read_bytes()).hexdigest())
            entry['done'] = True
            res[name] = entry
            (O / 'builds.json').write_text(json.dumps(res, indent=1))
            L(f"{name}: build rc={rc} ctest rc={entry.get('ctest_rc')} {entry.get('ctest_summary', '')}")
    L('builds ended')


if __name__ == '__main__':
    main()
