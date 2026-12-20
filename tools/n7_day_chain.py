#!/usr/bin/env python3
"""Day chain 2026-12-20 (owner orders): audit collect done -> audit analyze (5M recheck, parallel) -> Gen13 c0 external calibration (exclusive) -> R0/R3 for the Gen13 package (exclusive)
-> remove the orchestrator PAUSE so Gen14 selfplay starts immediately.  The PAUSE is also removed on any failure (no idle machine)."""
import subprocess, sys, time, os
from pathlib import Path
W = Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work'); R = W / 'gen2-run'; T = W / 'bt-nr' / 'tools'; PY = str(W / 'pytorch-v05-cu132/Scripts/python.exe'); S = R / 'blunder-audit' / 's300'
def L(m): (R / 'day-chain.log').open('a').write(time.strftime('%F %T ') + m + '\n')
def sh(cmd, log, **kw): return subprocess.call(cmd, cwd=str(W), stdout=open(log, 'a'), stderr=subprocess.STDOUT, creationflags=0x4000, **kw)
try:
    while 'collect done' not in (S / 'collect.log').read_text(errors='ignore'): time.sleep(30)
    L('audit collect done -> analyze')
    L('analyze rc %s' % sh([PY, '-u', str(T / 'n6_lease_run.py'), '--kind', 'cpu_fixed', '--units', '6', '--owner', 'audit_s300_analyze', '--max-hold-min', '90', '--', PY, '-u', str(T / 'n6_blunder_audit.py'), 'analyze', '--out', str(S), '--recheck-nodes', '5000000', '--recheck-workers', '6'], S / 'analysis.log'))
    L('calibration start'); L('calibration rc %s' % sh([PY, '-u', str(T / 'n7_gen13_calib.py')], R / 'calib-gen13c0.driver.log'))
    L('rtests start'); L('rtests rc %s' % sh([PY, '-u', str(T / 'n7_release_rtests.py')], R / 'queue-gen13-rtests.driver.log'))
except Exception as e: L('chain error ' + repr(e))
finally:
    p = R / 'auto' / 'PAUSE'
    if p.exists(): p.unlink(); L('orchestrator PAUSE removed -> Gen14 selfplay can start')
