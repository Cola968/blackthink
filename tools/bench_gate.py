"""Gate for diagnostic/background scripts: wait until the exclusive morning measurements are really released: time >= 2026-12-21 09:21, the NPS benchmark result exists
(fastcheck/nps/nps-results.json) and the FastCheck/PGO TC matches have a verdict (fastcheck/tc/D-vs-A.log). Further exclusive tests (release 2+1, AVG3 TC) are serialised by the cpu_tc lease."""
import datetime, time
from pathlib import Path
F = Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work\gen2-run\fastcheck')
def wait_for_benchmarks(poll=120):
    while True:
        tc = F / 'tc/D-vs-A.log'
        if datetime.datetime.now() >= datetime.datetime(2026, 12, 21, 9, 21) and (F / 'nps/nps-results.json').exists() and tc.exists() and 'verdict' in tc.read_text(errors='replace').lower(): return
        time.sleep(poll)
