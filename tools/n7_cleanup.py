#!/usr/bin/env python3
"""Safe cleanup (owner 2026-12-22): ONLY unambiguous leftovers inside gen2-run - orphaned atomic-save files (ckpt-tmp-*.pt), raw profile files
already merged (*.profraw) and lease tmp files, all older than 24 h. Never data, checkpoints, nets, packs, logs or PGNs. Dry run unless --apply."""
import fnmatch, sys, time
from pathlib import Path
R = Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work\gen2-run')
def candidates(root=R, min_age=24 * 3600, now=None):
    now = now or time.time(); out = []
    for p in root.rglob('*'):
        n = p.name
        ok = fnmatch.fnmatch(n, 'ckpt-tmp-*.pt') or n.endswith('.profraw') or (p.parent.name in ('leases', 'queue') and n.endswith('.tmp'))
        if ok and p.is_file() and not p.is_symlink() and now - p.stat().st_mtime > min_age: out.append(p)
    return out
def main():
    c = candidates(); size = sum(p.stat().st_size for p in c); n = 0
    if '--apply' in sys.argv:
        for p in c:
            try: p.unlink(); n += 1
            except OSError: pass
    print(f'{len(c)} leftover files, {size / 1e6:.1f} MB' + (f', {n} removed' if '--apply' in sys.argv else ' (dry run, nothing removed)'))
if __name__ == '__main__': main()
