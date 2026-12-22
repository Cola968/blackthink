#!/usr/bin/env python3
"""Bounded automatic resume for the H768 pilot: watch the pilot, and after a RECOVERABLE failure start it again (at most 2 restarts; finished
steps are skipped, trainings continue from the last valid checkpoint). Gate failures (evaluation differences, parity, temperature, power
limit) are never retried - they need a person."""
import re, subprocess, sys, time
from pathlib import Path
W = Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work'); O = W / 'gen2-run/n7/h768'
MAX_RESTARTS = 2; NOWIN = 0x08000000
RECOVERABLE = re.compile(r'MemoryError|out of memory|OutOfMemory|bad allocation|paging file|WinError 1455|DefaultCPUAllocator|CUDA error|cudaErrorLaunchFailure|PermissionError|Device or resource busy', re.I)
NEVER = re.compile(r'evaluations differ|differences in|GPU \d+ C|power limit|the pack differs|resume rejected|too late', re.I)
def L(m): open(O / 'keeper.log', 'a', encoding='utf-8').write(time.strftime('%F %T ') + m + '\n')
def pilots():
    q = "Get-CimInstance Win32_Process -Filter \"Name like 'python%'\" | Where-Object { $_.CommandLine -match 'n7_h768_pilot\\.py' } | ForEach-Object ProcessId"
    return subprocess.run(['powershell', '-NoProfile', '-Command', q], capture_output=True, text=True, creationflags=NOWIN).stdout.split()
def verdict(run_log, logs):
    """'done', 'retry' or 'stop' from the pilot's run log and the step logs"""
    last = [l for l in run_log.splitlines() if l.strip()]
    if any('done; TC queued' in l for l in last): return 'done'
    tail = '\n'.join(last[-4:]) + '\n' + '\n'.join(logs)
    if NEVER.search('\n'.join(last[-4:])): return 'stop'
    return 'retry' if RECOVERABLE.search(tail) else 'stop'
def main():
    L('watching'); restarts = 0
    while True:
        while pilots(): time.sleep(60)
        logs = [p.read_text(errors='replace')[-3000:] for p in sorted(O.glob('*.log'), key=lambda p: p.stat().st_mtime)[-3:] if p.name not in ('run.log', 'keeper.log')]
        v = verdict((O / 'run.log').read_text(errors='replace'), logs); L(f'pilot ended: {v}')
        if v != 'retry' or restarts >= MAX_RESTARTS: L('keeper ends' + (' (restart limit)' if v == 'retry' else '')); return 0 if v == 'done' else 1
        restarts += 1; time.sleep(120); L(f'restart {restarts} of {MAX_RESTARTS}')
        subprocess.Popen([str(W / 'pytorch-v05-cu132/Scripts/pythonw.exe'), str(W / 'bt-nr/tools/n7_h768_pilot.py')], cwd=str(W), creationflags=NOWIN); time.sleep(30)
if __name__ == '__main__': sys.exit(main())
