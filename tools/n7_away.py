#!/usr/bin/env python3
"""Owner order 2026-12-22: from 23 to 27 December the PC may be loud at night, so the night restrictions are lifted for that window only.
gen2-run/auto/AWAY_24H = {"from": "YYYY-MM-DD HH:MM", "until": "YYYY-MM-DD HH:MM"}. It expires by itself; a missing or unreadable file
means the normal night mode. Temperature, stability and resource protection are NOT affected by it."""
import datetime as dt, json
from pathlib import Path
F = Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work\gen2-run\auto\AWAY_24H')
def active(now=None, path=F):
    try:
        d = json.loads(Path(path).read_text(encoding='utf-8-sig')); p = lambda s: dt.datetime.strptime(s, '%Y-%m-%d %H:%M')
        a, b = p(d['from']), p(d['until'])
        return b - a <= dt.timedelta(days=7) and a <= (now or dt.datetime.now()) < b      # a longer window is treated as a mistake
    except Exception: return False
