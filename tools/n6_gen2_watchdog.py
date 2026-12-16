"""Watchdog for n6_gen2_auto.py: every 30 s. Restarts the orchestrator if it is dead, its heartbeat is >5 min old,
or the machine has been idle (CPU<8% and GPU<5%) for 5 minutes while no PAUSE/STOP/blocked state applies.
Kills only the process trees recorded in state.json (own orchestrator + its child). Resumable stages make restart safe."""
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


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--root', required=True); ap.add_argument('--w', required=True); a = ap.parse_args()
    R = Path(a.root); A = R / 'auto'; W = Path(a.w); py = str(W / 'pytorch-v05-cu132/Scripts/python.exe')
    sf = A / 'state.json'; hb = A / 'watchdog.hb'; log = A / 'watchdog.log'
    L = lambda m: log.open('a', encoding='utf-8').write(time.strftime('%Y-%m-%d %H:%M:%S ') + m + '\n')
    import sys; sys.path.insert(0, str(Path(__file__).parent))
    from n6_gen2_auto import take_lock, release_lock
    if not take_lock(A / 'watchdog.lock'): return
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
        why = 'orchestrator dead' if dead else 'heartbeat stale %ds' % age if age > 300 else 'machine idle 5 min' if idle_n >= 10 else None
        if not why: continue
        L(f'restart: {why} (cpu {cpu:.0f}% gpu {g}% stage {st.get("child")})')
        for pid in (st.get('orch_pid'), (st.get('child') or {}).get('pid')):
            if pid and alive(pid): subprocess.run(['taskkill', '/T', '/F', '/PID', str(pid)], capture_output=True)
        time.sleep(5)
        subprocess.Popen([py, '-u', str(W / 'bt-nr/tools/n6_gen2_auto.py'), '--root', str(R), '--w', str(W)], stdout=open(A / 'orch.out', 'ab'),
                         stderr=subprocess.STDOUT, creationflags=BELOW | NEWGRP | NOWIN)
        idle_n = 0; time.sleep(60)


if __name__ == '__main__': main()
