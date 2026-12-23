#!/usr/bin/env python3
"""RAM rules of the resource manager (owner 2026-12-23): keep at least RESERVE_GB available.
  gate:  the lease manager grants no compute lease while less than RESERVE_GB is available (n6_leases.acquire)
  jobs:  run() starts a resumable job only with RESERVE_GB + its expected need available, watches it every 5 s, ends it below
         CRITICAL_GB (its saved partial results stay) and starts it again when memory is back."""
import ctypes, subprocess, time

RESERVE_GB, CRITICAL_GB = 6.0, 3.0
NOWIN = 0x08000000


def free_gb():
    class M(ctypes.Structure):
        _fields_ = [('l', ctypes.c_ulong), ('load', ctypes.c_ulong)] + [(x, ctypes.c_ulonglong) for x in ('tp', 'ap', 'tpf', 'apf', 'tv', 'av', 'ex')]
    m = M(); m.l = ctypes.sizeof(M); ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
    return m.ap / 2**30


def wait_for(need_gb=0.0, log=print, free=free_gb, sleep=time.sleep, timeout=None, poll=30.0):
    """wait until RESERVE_GB + need_gb are available; False after timeout seconds"""
    waited, said = 0.0, False
    while free() < RESERVE_GB + need_gb:
        if not said:
            log(f'waiting for memory: {free():.1f} GB available, {RESERVE_GB + need_gb:.1f} GB needed'); said = True
        if timeout is not None and waited >= timeout:
            return False
        sleep(poll); waited += poll
    return True


def kill_tree(pid):
    subprocess.run(['taskkill', '/T', '/F', '/PID', str(pid)], capture_output=True, creationflags=NOWIN)


def run(cmd, need_gb, log=print, out=None, cwd=None, free=free_gb, poll=5.0, restarts=3, kill=kill_tree):
    """run a RESUMABLE job under the memory rules; returns its exit code (or 'memory' after `restarts` interruptions)"""
    for attempt in range(restarts + 1):
        wait_for(need_gb, log, free)
        with open(out, 'a') if out else open('nul', 'w') as f:
            p = subprocess.Popen(cmd, stdout=f, stderr=subprocess.STDOUT, cwd=cwd, creationflags=NOWIN | 0x4000)
            while p.poll() is None:
                time.sleep(poll)
                if free() < CRITICAL_GB:
                    log(f'memory critical ({free():.1f} GB): stopping job, partial results are kept; attempt {attempt + 1}')
                    kill(p.pid); p.wait(60); break
            else:
                return p.returncode
    return 'memory'
