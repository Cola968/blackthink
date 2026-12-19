"""Watchdog for n6_gen2_auto.py: every 30 s. Restarts the orchestrator if it is dead, its heartbeat is >5 min old,
or the machine has been idle (CPU<8% and GPU<5%) for 5 minutes while no PAUSE/STOP/blocked state applies.
Kills only the process trees recorded in state.json (own orchestrator + its child), each only after its command line was verified. Resumable stages make restart safe.
Lease aware: no idle restart while the orchestrator waits for a lease (state 'waiting_lease') or a foreign lease holder (live pid, fresh heartbeat) occupies the machine."""
import argparse, ctypes, json, os, subprocess, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pathlib import Path
BELOW = 0x00004000; NEWGRP = 0x00000200; NOWIN = 0x08000000


class FT(ctypes.Structure): _fields_ = [('lo', ctypes.c_uint32), ('hi', ctypes.c_uint32)]


def times():
    i, k, u = FT(), FT(), FT(); ctypes.windll.kernel32.GetSystemTimes(ctypes.byref(i), ctypes.byref(k), ctypes.byref(u))
    v = lambda f: (f.hi << 32) | f.lo
    return v(i), v(k) + v(u)  # idle, total (kernel includes idle)


def gpu_util():
    try:
        r = subprocess.run(['nvidia-smi', '--query-gpu=utilization.gpu', '--format=csv,noheader,nounits'], capture_output=True, text=True, timeout=15)
        return int(r.stdout.split()[0])
    except Exception: return 100  # unknown -> do not count as idle


def alive(pid):
    from n6_gen2_auto import pid_alive
    return bool(pid) and pid_alive(pid)


def lease_busy(R, st, now=None):
    """(busy, why): True when an idle-restart must NOT happen because the machine is legitimately occupied: (a) the orchestrator itself is waiting for a lease
    (state 'waiting_lease', live pid, fresh heartbeat) - 'waiting for lease' is busy, not idle; (b) a lease holder with a live pid and a fresh heartbeat exists
    (a TC/fixed queue, a calibration, an orchestrator stage). Never kills anything; any error means 'not busy' (old behaviour)."""
    now = now or time.time()
    try:
        if st.get('waiting_lease') and alive(st.get('orch_pid')) and now - st.get('heartbeat', 0) < 300:
            w = st['waiting_lease']; return True, f"orchestrator waiting for lease {w.get('kind')} ({w.get('stage')}, {w.get('waited_s')}s)"
    except Exception: pass
    try:
        import n6_leases as nl
        for d in nl.status(str(R))['leases']:
            if d.get('owner') == 'orch': continue  # the orchestrator's own stage lease must not hide a hung stage from the idle detector
            hb_ok = (not d.get('hb_ttl')) or (now - d.get('hb', d.get('start', 0)) <= d['hb_ttl'])
            if d.get('alive') and hb_ok: return True, f"lease {d['kind']} held by pid {d['pid']} (owner {d.get('owner')}, note {d.get('note')!r})"
    except Exception: pass
    return False, ''


def child_kill_ok(ch):
    """Only the child recorded in state.json AND only if its command line still matches the signature stored with the record (never by name, never a reused pid)."""
    try:
        from n6_gen2_auto import child_status
        return child_status(ch)[0] == 'match'
    except Exception: return False


def orch_kill_ok(pid):
    """The orchestrator pid from state.json is killed only if that process still looks like the orchestrator (n6_gen2_auto in its command line); unreadable -> yes (old behaviour)."""
    try:
        from n6_gen2_auto import proc_cmdline
        cl = proc_cmdline(pid)
        return cl is None or 'n6_gen2_auto' in cl.lower()
    except Exception: return True


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--root', required=True); ap.add_argument('--w', required=True); a = ap.parse_args()
    R = Path(a.root); A = R / 'auto'; W = Path(a.w); py = str(W / 'pytorch-v05-cu132/Scripts/python.exe')
    sf = A / 'state.json'; hb = A / 'watchdog.hb'; log = A / 'watchdog.log'
    L = lambda m: log.open('a', encoding='utf-8').write(time.strftime('%Y-%m-%d %H:%M:%S ') + m + '\n')
    import sys; sys.path.insert(0, str(Path(__file__).parent))
    from n6_gen2_auto import take_lock, release_lock
    if not take_lock(A / 'watchdog.lock', expect='n6_gen2_watchdog'): return
    import atexit; atexit.register(lambda: release_lock(A / 'watchdog.lock'))
    L(f'watchdog start pid {os.getpid()}')
    i0, t0 = times(); idle_n = 0
    while True:
        time.sleep(30); hb.write_text(str(time.time()))
        i1, t1 = times(); cpu = 100.0 * (1 - (i1 - i0) / max(1, t1 - t0)); i0, t0 = i1, t1
        try: st = json.loads(sf.read_text())
        except Exception: st = None
        if st is None or (A / 'PAUSE').exists() or (A / 'STOP').exists() or st.get('halted') or st.get('blocked') or st.get('paused'):
            idle_n = 0; continue
        g = gpu_util(); idle_n = idle_n + 1 if (cpu < 8 and g < 5) else 0
        age = time.time() - st.get('heartbeat', 0); dead = not alive(st.get('orch_pid'))
        busy, bwhy = lease_busy(R, st)
        if busy and not dead and age <= 300 and idle_n:  # idle-looking machine, but a lease holder / a waiting orchestrator explains it: never restart for idleness
            if idle_n >= 10: L(f'idle restart SKIPPED: {bwhy}')
            idle_n = 0
        why = 'orchestrator dead' if dead else 'heartbeat stale %ds' % age if age > 300 else 'machine idle 5 min' if idle_n >= 10 else None
        if not why: continue
        L(f'restart: {why} (cpu {cpu:.0f}% gpu {g}% stage {st.get("child")})')
        op = st.get('orch_pid'); chd = st.get('child') or {}
        if op and alive(op):
            if orch_kill_ok(op): subprocess.run(['taskkill', '/T', '/F', '/PID', str(op)], capture_output=True)
            else: L(f'orchestrator pid {op} does not look like n6_gen2_auto (pid reused?): NOT killed, starting a new orchestrator')
        if chd.get('pid') and alive(chd['pid']):
            if child_kill_ok(chd): subprocess.run(['taskkill', '/T', '/F', '/PID', str(chd['pid'])], capture_output=True)
            else: L(f'child pid {chd["pid"]} ({chd.get("stage")}) not verified by its command line: NOT killed here (the new orchestrator verifies and reaps it)')
        time.sleep(5)
        from n6_gen2_auto import spawn_detached
        spawn_detached(py, ['-u', str(W / 'bt-nr/tools/n6_gen2_auto.py'), '--root', str(R), '--w', str(W)], str(A / 'orch'))
        idle_n = 0; time.sleep(60)


if __name__ == '__main__': main()
