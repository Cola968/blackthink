#!/usr/bin/env python3
"""Owner 2026-12-23 (CPU and GPU released): after the H768 chain ended, train DataForge C and D (guarded GPU lease, 900 MHz / 100 W
guard unchanged), then play B, C, D against A (n7_df_match.py). A and B are not retrained. A safety pause (rc 75) ends the training."""
import json, subprocess, sys, time
from pathlib import Path

W = Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work')
R = W / 'gen2-run'; O = R / 'n7/dataforge'
PY = str(W / 'pytorch-v05-cu132/Scripts/python.exe'); NOWIN = 0x08000000


def L(m):
    with open(O / 'run.log', 'a', encoding='utf-8') as f:
        f.write(time.strftime('%F %T ') + m + '\n')


L('waiting for the H768 chain to end')
while 'chain ended' not in (R / 'n7/h768-priority/chain.log').read_text(encoding='utf-8'):   # exclusive measurements first
    time.sleep(20)
jobs = {j['id']: j for j in map(json.loads, (R / 'autopilot/queue.pending.before-ab-removal.jsonl').read_text(encoding='utf-8').splitlines())}
trained = ['B']
for arm in (('C', 'D') if '--train' in sys.argv else ()):   # GPU training only with the owner's explicit go
    if (O / f'train-{arm}/best.pt').exists():
        L(f'train-{arm} already exists, not touched'); continue
    L(f'train DataForge {arm}')
    with open(O / f'train-{arm}.console.log', 'a') as f:
        rc = subprocess.run(jobs[f'df-train-{arm}']['cmd'], stdout=f, stderr=subprocess.STDOUT, cwd=str(W), creationflags=NOWIN, timeout=6 * 3600).returncode
    L(f'train DataForge {arm}: rc={rc}')
    if rc:
        L('training stopped (rc 75 = GPU safety pause, see gen2-run/n7/gpu-guard/guard.log)'); break
    trained.append(arm)
while '--train' in sys.argv and not (R / 'n7/agents/h768v3/tests-done').exists():   # no CPU tests beside a time-control match
    time.sleep(60)
for arm in trained:
    L(f'match {arm} vs A')
    with open(O / f'match-{arm}.console.log', 'a') as f:
        rc = subprocess.run([PY, '-u', str(W / 'bt-nr/tools/n7_df_match.py'), arm], stdout=f, stderr=subprocess.STDOUT, cwd=str(W), creationflags=NOWIN).returncode
    L(f'match {arm} vs A: rc={rc}')
L('dataforge run ended')
