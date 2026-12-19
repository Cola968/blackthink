#!/usr/bin/env python3
"""Safe idle-recovery guard for the Gen-2 campaign (coordinator tool, one instance via lock dir). Checks every 60 s; every action is logged to <root>/auto/recovery.log.
Actions (all conservative, owner checked):
  1 orphaned/expired HOLD   : remove auto/PAUSE only if it is a TAGGED HOLD (tools/n6_hold.py) with owner 'coordinator' whose owner pid is dead or whose ttl is over (+60 s grace). Untagged/legacy HOLD and other owners: never removed, only reported (every 15 min).
  2 dead starters           : orchestrator (auto/orch.lock) / watchdog (auto/watchdog.lock) not alive for > GRACE_S while no PAUSE/STOP/NIGHT/HARD_LOCK/blocked/halted/paused applies -> start it with the same detached launcher (n6_gen2_auto.spawn_detached; take_lock refuses duplicates).
  3 dead lease holders/tickets : n6_leases.reap (dead pid / stale heartbeat only).
  4 head-of-line stall      : the oldest queued ticket waits > STALL_S with no live lease holder -> alert only (alert file auto/recovery_alert.json).
Never kills anything. Dry run: --dry-run (log only)."""
import argparse, json, os, sys, time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import n6_hold, n6_leases as nl

GRACE_S = 180; HOLD_GRACE_S = 60; STALL_S = 900; REPORT_S = 900


def alive(pid):
    try: return bool(pid) and nl.pid_alive(int(pid))
    except Exception: return False


def read_pid(d):
    try: return int((Path(d) / 'pid.txt').read_text().strip().split()[0])
    except Exception: return None


def decide(snap, now):
    """Pure decision function. snap: {pause_text|None, orch_pid, orch_alive, wd_pid, wd_alive, flags:set of present STOP/NIGHT/HARD_LOCK, state:{paused,blocked,halted}|None,
    live_leases:int, oldest_ticket_age_s|None, dead_since:{'orch':ts|None,'wd':ts|None}} -> list of (action, detail)."""
    acts = []; pt = snap.get('pause_text'); st = snap.get('state') or {}
    if pt is not None:
        h = n6_hold.parse(pt)
        if h is None:
            if pt.strip().startswith('HOLD'): acts.append(('report', 'untagged/legacy HOLD present (owner unknown): not removed: ' + pt.strip()[:120]))
        elif h['owner'] != 'coordinator': acts.append(('report', f"HOLD owned by {h['owner']}: not touched"))
        else:
            expired = now > h['since'] + h['ttl_s'] + HOLD_GRACE_S; opid_dead = bool(h.get('pid')) and not snap.get('hold_owner_alive', True)
            if expired or opid_dead: acts.append(('remove_hold', f"owner coordinator, {'ttl expired' if expired else 'owner pid dead'} (since {int(now - h['since'])}s, ttl {int(h['ttl_s'])}s, reason {h.get('reason','')[:80]})"))
            else: acts.append(('report', f"HOLD of coordinator active ({int(now - h['since'])}s of {int(h['ttl_s'])}s): {h.get('reason','')[:80]}"))
        return acts + _tail(snap, now, hold_blocks=True)
    return acts + _tail(snap, now, hold_blocks=False)


def _tail(snap, now, hold_blocks):
    acts = []; st = snap.get('state') or {}
    blocked_by = [f for f in snap.get('flags', ()) ] + ([] if not hold_blocks else ['PAUSE'])
    if snap.get('pause_text') is not None: blocked_by.append('PAUSE')
    if st.get('paused') or st.get('blocked') or st.get('halted'): blocked_by.append('state-paused/blocked/halted')
    if not blocked_by:
        ds = snap.get('dead_since', {})
        if not snap.get('orch_alive') and ds.get('orch') is not None and now - ds['orch'] > GRACE_S: acts.append(('start_orch', f"orchestrator pid {snap.get('orch_pid')} dead for {int(now - ds['orch'])}s, nothing prevents a start"))
        if not snap.get('wd_alive') and ds.get('wd') is not None and now - ds['wd'] > GRACE_S: acts.append(('start_wd', f"watchdog pid {snap.get('wd_pid')} dead for {int(now - ds['wd'])}s"))
    a = snap.get('oldest_ticket_age_s')
    if a is not None and a > STALL_S and snap.get('live_leases', 0) == 0 and not hold_blocks: acts.append(('alert', f'oldest lease ticket waits {int(a)}s with no live lease holder (head-of-line stall?)'))
    return acts


class Guard:
    def __init__(s, root, w, dry): s.R = Path(root); s.A = s.R / 'auto'; s.W = Path(w); s.dry = dry; s.dead = {'orch': None, 'wd': None}; s.last_report = {}
    def L(s, m): open(s.A / 'recovery.log', 'a', encoding='utf-8').write(time.strftime('%Y-%m-%d %H:%M:%S ') + m + '\n')
    def snapshot(s, now):
        A = s.A; pt = None
        try: pt = (A / 'PAUSE').read_text() if (A / 'PAUSE').exists() else None
        except Exception: pt = ''
        try: st = json.loads((A / 'state.json').read_text())
        except Exception: st = None
        op, wp = read_pid(A / 'orch.lock'), read_pid(A / 'watchdog.lock'); oa, wa = alive(op), alive(wp)
        for k, v in (('orch', oa), ('wd', wa)): s.dead[k] = None if v else (s.dead[k] or now)
        h = n6_hold.parse(pt) if pt else None
        try:
            stt = nl.status(str(s.R)); live = sum(1 for d in stt['leases'] if d.get('alive'))
            q = [t for t in stt.get('queue', [])]; age = max([now - t['seq'] / 1e9 for t in q if t.get('seq')], default=None) if q else None
        except Exception: live, age = 0, None
        return {'pause_text': pt, 'state': st, 'orch_pid': op, 'orch_alive': oa, 'wd_pid': wp, 'wd_alive': wa, 'flags': [f for f in ('STOP', 'NIGHT', 'HARD_LOCK') if (A / f).exists()],
                'live_leases': live, 'oldest_ticket_age_s': age, 'dead_since': dict(s.dead), 'hold_owner_alive': alive(h.get('pid')) if h else True}
    def step(s, now=None):
        now = now or time.time(); snap = s.snapshot(now)
        try:
            r = nl.reap(str(s.R))
            if r: s.L(f'lease reap: {r}')
        except Exception as e: s.L(f'reap error {e!r}')
        for act, d in decide(snap, now):
            if act in ('report', 'alert'):
                k = act + d[:40]
                if now - s.last_report.get(k, 0) > REPORT_S:
                    s.last_report[k] = now; s.L(f'{act.upper()}: {d}')
                    if act == 'alert': (s.A / 'recovery_alert.json').write_text(json.dumps({'time': time.strftime('%F %T'), 'alert': d}))
                continue
            s.L(f'{"DRY " if s.dry else ""}ACTION {act}: {d}')
            if s.dry: continue
            if act == 'remove_hold':
                try: (s.A / 'PAUSE').unlink()
                except Exception as e: s.L(f'remove_hold failed {e!r}')
            elif act in ('start_orch', 'start_wd'):
                from n6_gen2_auto import spawn_detached
                py = str(s.W / 'pytorch-v05-cu132/Scripts/python.exe'); sc = 'n6_gen2_auto.py' if act == 'start_orch' else 'n6_gen2_watchdog.py'; sub = 'orch' if act == 'start_orch' else 'watchdog'
                spawn_detached(py, ['-u', str(s.W / 'bt-nr/tools' / sc), '--root', str(s.R), '--w', str(s.W)], str(s.A / sub)); s.dead['orch' if act == 'start_orch' else 'wd'] = None
    def run(s, interval=60):
        lk = s.A / 'recovery.lock'
        try: lk.mkdir()
        except FileExistsError:
            p = read_pid(lk)
            if alive(p): print('another recovery guard runs (pid %s)' % p); return 1
            (lk / 'pid.txt').write_text(str(os.getpid()))
        else: (lk / 'pid.txt').write_text(str(os.getpid()))
        s.L(f'recovery guard start pid {os.getpid()} dry={s.dry}')
        while True:
            try: s.step()
            except Exception as e: s.L(f'step error {e!r}')
            time.sleep(interval)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--root', required=True); ap.add_argument('--w', required=True); ap.add_argument('--dry-run', action='store_true'); ap.add_argument('--once', action='store_true'); a = ap.parse_args()
    g = Guard(a.root, a.w, a.dry_run)
    if a.once: g.step(); return 0
    return g.run()


if __name__ == '__main__': sys.exit(main())
