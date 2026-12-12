"""Offline acceptance only. Never starts the Lichess bot or external gauntlet."""
import hashlib
from pathlib import Path
import subprocess as sp
import sys
import time

root = Path(__file__).resolve().parents[1]
work = root.parents[1]
shared = work / 'blackthink-n4-rapid-iteration/tools'
out = root / 'build/n5'
exe = out / 'n5.exe'
live = root.parent / 'lichess/engines/n4b-v5a'
net = work / 'n5-experiments/wdl-ablation/wdl-15.bnn'
book = root / 'tools/openings/balanced_8ply_confirm.txt'
pins = {
    exe: '694076e667baa2789d6d9b23a6947d1bd777a626183d79d8e7ca419e105af09e',
    net: '62d46835cd935d89960fbf58a2490d967483f38a3ad76f0128b1fbb92ec0ea19',
    live/'blackthink.exe': '3140311fe04f69dc06d307ea93eaf0735984a55d3817d84a36e63a15a3c6bf73',
    live/'N4b-B1.bnn': '0f7ad3eade462c1653f29bdbb3442bb36fdb9da8e8f82446bbc65d668702de2f',
    book: 'fce7cfa7d44c71b28a00b2458cb55ae27310b324aff7daeb96614541c27d62cf',
    shared/'sprt.py': '7ac2f2cea431c6241be6aa02621dde7d3bdc6e9a3bcb11546791244143691c4c',
    shared/'n5_smp_preflight.py': '24403a793d91725bfdc6db1cac7df80b8ca81d0f1a18870aca864d5f5edde25f',
    shared/'n5_blunder_regress.py': '4119f5bd114e05488a355922f4c831dab6b0fed527e7dd53b2e179decc8eec23',
    shared.parent/'tests/data/n5_blunder_db.json': '534b4b18405b04f457f8c5431bb6241aacfd4b5c79dc1389ce22146e0c1f0f0a',
}


def verify():
    for path, want in pins.items():
        if hashlib.sha256(path.read_bytes()).hexdigest() != want:
            raise RuntimeError(f'Input changed: {path}')


def busy():
    script = r"""
$ErrorActionPreference='Stop'
Get-CimInstance Win32_Process | Where-Object {
  $_.Name -match '^(fastchess|bt_selfplay|clang\+\+|ctest|n5)\.exe$' -or
  ($_.Name -match '^pythonw?\.exe$' -and $_.CommandLine -match 'n4_campaign\.py|nnue_data|nnue_train|nnue_pack|n5_armd_a2_chain|[\\/]sprt\.py|n5_search_sprt|n5_calibration|n5_train_chain')
} | Select-Object -ExpandProperty ProcessId
"""
    return sp.check_output(['powershell.exe','-NoProfile','-Command',script],text=True).split()


def wait_free():
    last = None
    while True:
        jobs = busy()
        if not jobs:
            time.sleep(60)
            if not busy():
                return
            continue
        if jobs != last:
            print(time.ctime(), 'Waiting for', jobs, flush=True)
            last = jobs
        time.sleep(60)


def main():
    verify()
    target = out/'acceptance'
    target.mkdir(exist_ok=False)
    for name, threads, baseline in [('A',1,0), ('B2',2,1), ('B4',4,1),
                                    ('B2-N4b',2,0), ('B4-N4b',4,0)]:
        wait_free()
        verify()
        if baseline or name == 'A':
            sp.run([sys.executable, shared/'n5_smp_preflight.py', exe, net, str(threads),
                    target/f'{name}-workers.json'],check=True)
        args = [sys.executable, '-u', shared/'sprt.py', '--candidate', exe,
                '--baseline', exe if baseline else live/'blackthink.exe',
                '--cand-opt', f'EvalFile={net}', '--cand-opt', f'Threads={threads}',
                '--cand-opt','Hash=128','--cand-opt','OwnBook=false',
                '--base-opt','Hash=128','--base-opt','EvalFile='+str(net if baseline else live/'N4b-B1.bnn'),
                '--tc','3+0.03','--concurrency','1','--elo0','0','--elo1','20',
                '--max-pairs','400','--min-pairs','30','--openings',book,
                '--state',target/f'{name}.jsonl','--pgn',target/f'{name}.pgn']
        if baseline:
            args.extend(['--base-opt','Threads=1','--base-opt','OwnBook=false'])
        wait_free()
        log = target/f'{name}.log'
        print(time.ctime(), name, flush=True)
        with log.open('x') as output:
            sp.run(args, stdout=output, stderr=sp.STDOUT,check=True)
        print(*log.read_text().splitlines()[-5:],sep='\n',flush=True)
    wait_free()
    verify()
    sp.run([sys.executable,root/'tools/n5_regression_suite.py',exe,net,shared],check=True)
    print('Offline stages completed. STOP for owner review.')


if __name__ == '__main__':
    main()
