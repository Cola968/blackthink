#!/usr/bin/env python3
"""Controlled selfplay interrupt/resume test (small, before any production run is interrupted). Same supervisor, engine, seed and arguments as production (n6_native_supervisor.py + gen2-native/build/bt_selfplay.exe, Gen13 c0, 5,000-node style
settings reduced to 300 nodes, 48 games, 2 workers, block-games 8): CONTROL runs uninterrupted; TEST is killed (own process tree only) after >= 2 finished blocks and restarted with the IDENTICAL command.
PASS = same set of blocks, byte-identical games.tsv / train.btd / validation.btd per block (no lost, no duplicated, no altered games) and unique game ids. Lease cpu_fixed 2 units. Output n7/resume-test/result.txt"""
import hashlib, os, shutil, subprocess, sys, time
from pathlib import Path
W = Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work'); R = W / 'gen2-run'; N = R / 'n7'; T = N / 'resume-test'; sys.path.insert(0, str(W / 'bt-nr/tools')); from n6_leases import Lease
PY = str(W / 'pytorch-v05-cu132/Scripts/python.exe'); ENG = str(W / 'gen2-native/build/bt_selfplay.exe'); NET = str(R / 'champions/h512-a13c0.bnn')
def cmd(out): return [PY, '-u', str(W / 'gen2-native/tools/n6_native_supervisor.py'), '--engine', ENG, '--eval-file', NET, '--out', str(out), '--workers', '2', '--games', '48', '--nodes', '300', '--fast-nodes', '300', '--sample-every', '1', '--block-games', '8', '--seed', '20261299']
def run(out, kill_after_blocks=0):
    env = {**os.environ, 'PYTHONPATH': str(W / 'gen2-native/tools')}
    with open(T / (Path(out).name + '.log'), 'a') as f: p = subprocess.Popen(cmd(out), stdout=f, stderr=subprocess.STDOUT, env=env, cwd=str(W / 'gen2-native'))
    t0 = time.time()
    while p.poll() is None:
        time.sleep(0.5)
        if kill_after_blocks and len(list(Path(out).glob('worker-*/block-*/games.tsv'))) >= kill_after_blocks:
            subprocess.run(['taskkill', '/F', '/T', '/PID', str(p.pid)], capture_output=True); time.sleep(3); return 'killed'
        if time.time() - t0 > 900: subprocess.run(['taskkill', '/F', '/T', '/PID', str(p.pid)], capture_output=True); return 'timeout'
    return p.returncode
def digest(out):
    d = {}
    for f in sorted(Path(out).glob('worker-*/block-*/*')):
        if f.name in ('games.tsv', 'train.btd', 'validation.btd'): d[str(f.relative_to(out))] = hashlib.sha256(f.read_bytes()).hexdigest()[:16]
    return d
def ids(out):
    s = []
    for f in Path(out).glob('worker-*/block-*/games.tsv'): s += [l.split('\t')[0] for l in f.read_text().splitlines()[1:] if l.strip()]
    return s
with Lease(R, 'cpu_fixed', units=2, owner='claude-resume-test', note='selfplay interrupt/resume test (small)', max_hold=1800, timeout=24 * 3600):
    T.mkdir(exist_ok=True); C, X = T / 'control', T / 'test'
    for d in (C, X): shutil.rmtree(d, ignore_errors=True)
    a = run(C); b = run(X, kill_after_blocks=2); shutil.rmtree(X / 'owner.lock', ignore_errors=True)   # same as the orchestrator: a stale lock of our own killed supervisor is removed
    c = run(X)
    dc, dx = digest(C), digest(X); ic, ix = ids(C), ids(X)
    ok = a == 0 and b == 'killed' and c == 0 and dc == dx and len(dc) > 0 and sorted(ic) == sorted(ix) and len(set(ix)) == len(ix)
    (T / 'result.txt').write_text(f'control rc {a}; interrupted run {b}; resume rc {c}; files control/test {len(dc)}/{len(dx)} identical {dc == dx}; game ids control/test {len(ic)}/{len(ix)} unique {len(set(ix)) == len(ix)}\n' + ('PASS' if ok else 'FAIL') + '\n')
