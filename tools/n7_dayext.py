"""True while the owner's extended day operation (auto/DAY_EXTENDED.json) is valid; expires by itself."""
import json, time
from pathlib import Path
A = Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work\gen2-run\auto')


def active(now=None):
    try:
        until = json.loads((A / 'DAY_EXTENDED.json').read_text())['until']
    except (OSError, ValueError, KeyError):
        return False
    return (now.strftime('%Y-%m-%dT%H:%M') if now else time.strftime('%Y-%m-%dT%H:%M')) < until
