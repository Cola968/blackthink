#!/usr/bin/env python3
"""Owner-tagged HOLD pause for auto/PAUSE:  n6_hold.py set --root <gen2-run> --owner coordinator --ttl-min 45 --reason "..." | clear --owner coordinator | show
Format (one line): HOLD {"owner":..., "pid":<owner pid>, "since":<epoch>, "ttl_s":..., "reason":...}. The recovery daemon (n6_recovery.py) may remove ONLY a tagged HOLD whose owner is
'coordinator' and whose owner pid is dead or whose ttl has expired. Legacy/untagged HOLD files and every PAUSE of another owner are never touched."""
import argparse, json, os, sys, time
from pathlib import Path


def make(owner, pid, ttl_s, reason): return 'HOLD ' + json.dumps({'owner': owner, 'pid': pid, 'since': time.time(), 'ttl_s': ttl_s, 'reason': reason}) + '\n'


def parse(text):
    """-> dict for a tagged HOLD, else None."""
    t = (text or '').strip()
    if not t.startswith('HOLD'): return None
    try: d = json.loads(t[4:].strip())
    except Exception: return None
    return d if isinstance(d, dict) and 'owner' in d and 'since' in d and 'ttl_s' in d else None


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument('cmd', choices=('set', 'clear', 'show')); ap.add_argument('--root', required=True); ap.add_argument('--owner', default='coordinator')
    ap.add_argument('--ttl-min', type=float, default=45); ap.add_argument('--reason', default=''); ap.add_argument('--pid', type=int, default=os.getppid()); a = ap.parse_args(argv)
    f = Path(a.root) / 'auto' / 'PAUSE'
    if a.cmd == 'show': print(f.read_text() if f.exists() else 'no PAUSE'); return 0
    cur = parse(f.read_text()) if f.exists() else None
    if a.cmd == 'set':
        if f.exists(): print('PAUSE already exists (not overwritten):', f.read_text().strip()[:200]); return 2
        f.write_text(make(a.owner, a.pid, a.ttl_min * 60, a.reason)); print('HOLD set'); return 0
    if not f.exists(): print('no PAUSE'); return 0
    if cur and cur['owner'] == a.owner: f.unlink(); print('HOLD cleared'); return 0
    print('PAUSE is not an owner-tagged HOLD of', a.owner, '- not removed'); return 2


if __name__ == '__main__': sys.exit(main())
