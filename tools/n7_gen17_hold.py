"""Owner order 2026-12-21 20:2x: no automatic Gen17 with the old strategy. Writes auto/PAUSE as soon as the orchestrator logs 'gen 17'.
Does not stop anything else; Gen16 stages are untouched. Exits after writing."""
import time, pathlib
R = pathlib.Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work\gen2-run')
log = R / 'auto' / 'auto.log'
while True:
    try:
        t = log.read_text(encoding='utf-8', errors='replace')
        if ' gen 17' in t:
            (R / 'auto' / 'PAUSE').write_text('HOLD (owner 2026-12-21): no Gen17 with the old strategy; needs a stated hypothesis and approval'); break
    except Exception: pass
    time.sleep(1)
