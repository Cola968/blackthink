"""Waits until 09:00 (next occurrence), then writes the morning report (n7_night_report.py) and archives a copy with a timestamp. Read-only; touches nothing else."""
import datetime as dt, subprocess, sys, time, shutil
from pathlib import Path
W = Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work')
n = dt.datetime.now(); t = n.replace(hour=9, minute=0, second=5, microsecond=0)
if t <= n: t += dt.timedelta(days=1)
while dt.datetime.now() < t: time.sleep(30)
time.sleep(60)   # let the queue finish its 09:00 stop
subprocess.run([str(W / 'pytorch-v05-cu132/Scripts/python.exe'), str(W / 'bt-nr/tools/n7_night_report.py')])
q = W / 'gen2-run/n7/night'; shutil.copy(q / 'MORNING-REPORT.md', q / f'MORNING-REPORT-{time.strftime("%Y%m%d")}.md')
