#!/usr/bin/env python3
"""Owner 2026-12-23: at 23:59 stop the day campaign's own jobs (checkpoints are written during training; finished match pairs are in
the state files). The GPU day profile and the day extension expire by themselves; without the 900 MHz lock (needs an administrator)
no GPU training may start afterwards, so a GPU safety latch is set."""
import datetime as dt, json, subprocess, sys, time
from pathlib import Path

R = Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work\gen2-run')
OWN = r'n7_jobs|n7_v3_arms|n7_df_after_h768|n7_df_match|n7_gpu_daylog|n7_v3_tests|tools.dfqs|sprt\.py|nnue_train_fast|n7_leased|n7_h768_chain'
END = dt.datetime(2026, 12, 23, 23, 59)
arg = lambda name, default: sys.argv[sys.argv.index(name) + 1] if name in sys.argv else default   # test switches
END = dt.datetime.fromisoformat(arg('--at', END.isoformat()))
OWN = arg('--pattern', OWN)
R = Path(arg('--root', str(R)))
while dt.datetime.now() < END:
    time.sleep(30)
q = ("Get-CimInstance Win32_Process | Where-Object { $_.Name -match '^(python|pythonw)' -and $_.CommandLine -match '%s' -and $_.CommandLine -notmatch 'n7_dayclose' } | "
     "ForEach-Object { taskkill /T /F /PID $_.ProcessId | Out-Null; $_.ProcessId }") % OWN
stopped = subprocess.run(['powershell', '-NoProfile', '-Command', q], capture_output=True, text=True, creationflags=0x08000000).stdout.split()
latch = R / 'auto/GPU_SAFETY_PAUSE.json'
if not latch.exists():
    latch.write_text(json.dumps(dict(time=time.strftime('%F %T'), reason='day approval ended 23:59; SM clock lock cannot be restored without an administrator',
                                     release='only the owner: delete this file')), encoding='utf-8')
(R / 'n7/dayclose.log').write_text(f'{time.strftime("%F %T")} stopped {stopped}; GPU latch set\n', encoding='utf-8')
