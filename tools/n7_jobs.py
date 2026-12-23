#!/usr/bin/env python3
"""Restart of the two job groups that were stopped for low memory (owner 2026-12-23), one after the other under the RAM rules:
data audit -> label pilot (CPU lease) -> analysis -> symmetry test (after the DataForge run). All steps keep partial results."""
import sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import n7_ram

W = Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work'); R = W / 'gen2-run'
PY = str(W / 'pytorch-v05-cu132/Scripts/python.exe'); Q = W / 'bt-dfqs/tools/dfqs'; O = R / 'n7/dfqs'; V = R / 'n7/agents/h768v3'


def L(m):
    with open(O / 'jobs.log', 'a', encoding='utf-8') as f:
        f.write(time.strftime('%F %T ') + str(m) + '\n')


def step(name, args, need, out, done):
    if done.exists():
        L(f'{name}: already done'); return True
    L(f'{name}: start')
    rc = n7_ram.run([PY, '-u'] + args, need, log=lambda m: L(f'{name}: {m}'), out=out, cwd=str(W))
    L(f'{name}: rc={rc}')
    return rc == 0


if __name__ == '__main__':
    O.mkdir(parents=True, exist_ok=True)
    step('audit', [str(Q / 'audit.py')], 2.0, O / 'audit.log', O / 'audit.json')
    if step('pilot', [str(Q / 'pilot.py'), '--workers', '10', '--limit', '1500'], 2.0, O / 'pilot.log', O / 'pilot-run.json'):
        step('analyse', [str(Q / 'analyse.py')], 1.0, O / 'analyse.log', O / 'analysis.json')
    while 'dataforge run ended' not in (R / 'n7/dataforge/run.log').read_text(encoding='utf-8'):
        time.sleep(30)
    step('symmetry', [str(W / 'bt-nr/tools/n7_v3_tests.py'), 'symmetry'], 2.0, V / 'symmetry.log', V / 'symmetry-done')
    if 'symmetry: rc=0' in (O / 'jobs.log').read_text(encoding='utf-8'):
        (V / 'symmetry-done').write_text(time.strftime('%F %T'))
    L('jobs ended')
