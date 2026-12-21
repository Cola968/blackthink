"""Release 0.6.0 stability test (R3): packaged release exe vs the previous packaged exe (A11W), TC 120+1 (sprt.py takes seconds: 2+1 would be 2 s + 1 s!), colour-swapped pairs, autoload of the net next to each exe,
Hash 16 (default), 1 thread. Starts only after the FastCheck/PGO TC matches are done (>= 2026-12-21 09:20), exclusive cpu_tc. Logs forfeits, crashes, illegal moves.
Result: gen2-run/release-public-060/stability/2p1.log (+pgn, state)."""
import datetime, subprocess, sys, time
from pathlib import Path
W = Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work'); R = W / 'gen2-run'; sys.path.insert(0, str(W / 'bt-nr/tools')); from n6_leases import Lease
PY = str(W / 'pytorch-v05-cu132/Scripts/python.exe'); S = R / 'release-public-060/stability'; S.mkdir(exist_ok=True)
OPEN = str(W / 'blackthink-n4-rapid-iteration/tools/openings/balanced_8ply_confirm.txt'); TC = R / 'fastcheck/tc/D-vs-A.log'
def done(): return TC.exists() and 'verdict' in TC.read_text(errors='replace').lower()
def avg3_running(): return bool(subprocess.run(['powershell', '-NoProfile', '-Command', "(Get-CimInstance Win32_Process | ?{$_.CommandLine -match 'n7_avg3_confirm_chain' -and $_.Name -match 'python'}).Count"], capture_output=True, text=True).stdout.strip() not in ('', '0'))
while datetime.datetime.now() < datetime.datetime(2026, 12, 21, 9, 20) or not done() or (avg3_running() and datetime.datetime.now() < datetime.datetime(2026, 12, 21, 15, 30)): time.sleep(120)   # 2026-12-21: after AVG3 confirmation, at the latest from 15:30 (must end before the 22:20 night rule)
cmd = [PY, '-u', str(W / 'bt-nr/tools/sprt.py'), '--candidate', str(R / 'release-public-060/Blackthink-0.6.0-Windows-x64/blackthink.exe'), '--baseline', str(R / 'release-test/pkg-a11w/blackthink.exe'),
       '--tc', '120+1', '--concurrency', '8', '--max-pairs', '100', '--min-pairs', '100', '--no-sprt-stop', '--elo0', '0', '--elo1', '10', '--openings', OPEN,
       '--pgn', str(S / '2p1.pgn'), '--state', str(S / '2p1.state.jsonl')]
with Lease(R, 'cpu_tc', owner='claude-release-2p1', note='release 0.6.0 2+1 stability (exclusive)', max_hold=5 * 3600, timeout=24 * 3600):
    with open(S / '2p1.log', 'a') as f: subprocess.run(cmd, stdout=f, stderr=subprocess.STDOUT, cwd=str(W))
