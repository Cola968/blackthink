#!/usr/bin/env python3
"""Owner 2026-12-22: the five-day training plan runs at a 100 W power limit; check the ACTUAL limit before every GPU training.
Expected value in gen2-run/auto/POWER_LIMIT.json {"watts": 100}. Read-only: nothing is ever set here (that needs the owner as administrator).
A reboot restores the card's default, then the check blocks GPU trainings until the owner sets the limit again."""
import json, subprocess
from pathlib import Path
F = Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work\gen2-run\auto\POWER_LIMIT.json')
def check(path=F, query=None):
    """(ok, message). No file = no requirement. Unreadable limit or file = not ok."""
    if not Path(path).exists(): return True, 'no power limit requirement'
    try:
        want = float(json.loads(Path(path).read_text(encoding='utf-8-sig'))['watts'])
        s = query() if query else subprocess.run(['nvidia-smi', '--query-gpu=power.limit,enforced.power.limit', '--format=csv,noheader,nounits'], capture_output=True, text=True, timeout=10, creationflags=0x08000000).stdout
        got = [float(x) for x in s.strip().split(',')]
        ok = len(got) == 2 and all(abs(g - want) < 0.5 for g in got)
        return ok, f'power limit set/enforced {got[0]:.0f}/{got[-1]:.0f} W, required {want:.0f} W'
    except Exception as e: return False, f'power limit not readable: {e!r}'
