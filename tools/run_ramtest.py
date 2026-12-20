import subprocess, sys, time
from pathlib import Path
W = Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work'); sys.path.insert(0, str(W / 'bt-nr/tools'))
from n6_leases import Lease
with Lease(W / 'gen2-run', 'cpu_tc', owner='claude-ramtest', note='RAM stability test (exclusive, no productive load) after XMP 3600', max_hold=2400, timeout=6 * 3600):
    open(W / 'gen2-run/ramtest/started.txt', 'w').write(time.strftime('%F %T'))
    r = subprocess.run([str(W / 'gen2-run/ramtest/ramtest.exe'), '14', '25', '8'], capture_output=True, text=True)
    open(W / 'gen2-run/ramtest/result.txt', 'w').write(r.stdout[-3000:] + f'\nrc {r.returncode} finished {time.strftime("%F %T")}\n')
