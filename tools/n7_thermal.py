#!/usr/bin/env python3
"""CPU temperature guard (owner 2026-12-23). Sensor: MSI Afterburner shared memory (read only, no administrator).
Limits the number of logical CPUs of the campaign's own engine and job processes by the measured temperature:
  >= 82 C for 10 s   one step down          < 75 C for 3 min   one step up
  >= 85 C            own processes suspended until < 78 C (fixed-node work and relabels are unaffected by pauses)
  no valid reading   4 logical CPUs: no unattended full load without thermal monitoring
Nothing else on the PC is touched; no clock, power or fan setting is changed. usage: n7_thermal.py [--once]"""
import ctypes, ctypes.wintypes as wt, struct, sys, time
from pathlib import Path

W = Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work')
R = W / 'gen2-run'
STEPS = (4, 6, 8, 10, 12, 14, 16)
ORDER = (0, 2, 4, 6, 8, 10, 12, 14, 1, 3, 5, 7, 9, 11, 13, 15)        # one thread per physical core first
HOT, COOL, PAUSE, RESUME = 82.0, 75.0, 85.0, 78.0       # owner 2026-12-23: target 75-80, reduce from 82, pause from 85
k = ctypes.WinDLL('kernel32', use_last_error=True); nt = ctypes.WinDLL('ntdll')
k.OpenFileMappingW.restype = wt.HANDLE; k.MapViewOfFile.restype = ctypes.c_void_p; k.OpenProcess.restype = wt.HANDLE
k.MapViewOfFile.argtypes = [wt.HANDLE, wt.DWORD, wt.DWORD, wt.DWORD, ctypes.c_size_t]; k.UnmapViewOfFile.argtypes = [ctypes.c_void_p]
k.CloseHandle.argtypes = [wt.HANDLE]


def mask(n):
    return sum(1 << c for c in ORDER[:n])


def lhm_temp():
    """Tctl from the LibreHardwareMonitor web server on this PC; login from the environment, never printed"""
    import base64, json, os, urllib.request
    try:
        auth = base64.b64encode(f"{os.environ['LHM_USER']}:{os.environ['LHM_PASS']}".encode()).decode()
        req = urllib.request.Request('http://127.0.0.1:8085/data.json', headers={'Authorization': 'Basic ' + auth})
        stack = [json.load(urllib.request.urlopen(req, timeout=4))]
        while stack:
            n = stack.pop(); stack += n.get('Children', [])
            if n.get('SensorId') == '/amdcpu/0/temperature/2':
                v = float(str(n['Value']).split()[0].replace(',', '.'))
                return v if 10 < v < 120 else None
    except Exception:
        return None
    return None


def cpu_temp():
    """degrees C, or None if no sensor can be trusted: LibreHardwareMonitor first, MSI Afterburner as the second source"""
    v = lhm_temp()
    return v if v is not None else mahm_temp()


def mahm_temp():
    h = k.OpenFileMappingW(0x0004, False, 'MAHMSharedMemory')
    if not h:
        return None
    p = k.MapViewOfFile(h, 0x0004, 0, 0, 0)
    try:
        if not p:
            return None
        sig, _, head, n, size, stamp = struct.unpack('<5Ii', ctypes.string_at(p, 24))
        if sig != 0x4D41484D or abs(time.time() - stamp) > 15 or not 0 < n < 512:
            return None
        for i in range(n):
            e = p + head + i * size
            if ctypes.string_at(e, 260).split(b'\0')[0] == b'CPU temperature':
                v = struct.unpack('<f', ctypes.string_at(e + 1300, 4))[0]
                return v if 10 < v < 120 else None
        return None
    finally:
        if p:
            k.UnmapViewOfFile(p)
        k.CloseHandle(h)


def processes():
    """[(pid, parent, name)] of all processes"""
    class E(ctypes.Structure):
        _fields_ = [('size', wt.DWORD), ('usage', wt.DWORD), ('pid', wt.DWORD), ('heap', ctypes.c_size_t), ('module', wt.DWORD),
                    ('threads', wt.DWORD), ('parent', wt.DWORD), ('pri', ctypes.c_long), ('flags', wt.DWORD), ('name', ctypes.c_wchar * 260)]
    k.CreateToolhelp32Snapshot.restype = wt.HANDLE
    snap = k.CreateToolhelp32Snapshot(2, 0); e = E(); e.size = ctypes.sizeof(E); out = []
    ok = k.Process32FirstW(snap, ctypes.byref(e))
    while ok:
        out.append((e.pid, e.parent, e.name)); ok = k.Process32NextW(snap, ctypes.byref(e))
    k.CloseHandle(snap)
    return out


def image(pid):
    h = k.OpenProcess(0x1000, False, pid)
    if not h:
        return ''
    buf = ctypes.create_unicode_buffer(1024); n = wt.DWORD(1024)
    ok = k.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(n)); k.CloseHandle(h)
    return buf.value if ok else ''


def own_processes():
    """engines from the run directory and the campaign's venv python processes (the Lichess bot and foreign programs are not included)"""
    if any((R / 'leases').glob('cpu_tc.*.json')) and 'claude-thermal-scale' in ''.join(f.read_text() for f in (R / 'leases').glob('cpu_tc.*.json')):
        return []                                        # the thermal scaling test has its own protection
    venv = str(W / 'pytorch-v05-cu132').lower(); run = str(R).lower(); ours = {}
    rows = processes()
    for pid, parent, name in rows:
        n = name.lower()
        if n in ('blackthink.exe', 'engine.exe', 'bt_selfplay.exe', 'stockfish.exe') and image(pid).lower().startswith((run, str(W / 'ext-engines').lower())):
            ours[pid] = True
        elif n == 'python.exe' and image(pid).lower().startswith(venv):
            ours[pid] = True
    for pid, parent, name in rows:                       # the interpreter started by the venv launcher
        if parent in ours and name.lower() == 'python.exe':
            ours[pid] = True
    ours.pop(k.GetCurrentProcessId(), None)
    return list(ours)


def apply(pids, m=None, suspend=None):
    for pid in pids:
        h = k.OpenProcess(0x0200 | 0x0800 | 0x1000, False, pid)
        if not h:
            continue
        if m is not None:
            k.SetProcessAffinityMask(h, ctypes.c_size_t(m))
        if suspend is True:
            nt.NtSuspendProcess(wt.HANDLE(h))
        elif suspend is False:
            nt.NtResumeProcess(wt.HANDLE(h))
        k.CloseHandle(h)


def decide(level, temp, hot_s, cool_s, paused):
    """(new step index, paused) from one reading; pure function for the tests"""
    if temp is None:
        return 0, True                     # owner 2026-12-23: sensor lost -> compute stops
    if paused:
        return level, temp >= RESUME
    if temp >= PAUSE:
        return max(level - 1, 0), True
    if temp >= HOT and hot_s >= 10:
        return max(level - 1, 0), False
    if temp < COOL and cool_s >= 180:
        return min(level + 1, len(STEPS) - 1), False
    return level, False


def main(once=False):
    log = R / 'n7/thermal.csv'
    log.parent.mkdir(parents=True, exist_ok=True)
    level, paused, hot_s, cool_s, last, last_log, suspended = STEPS.index(8), False, 0.0, 0.0, time.time(), 0.0, []
    if not log.exists():
        log.write_text('time,cpu_temp,logical_cpus,paused\n')
    try:
        while True:
            t = cpu_temp(); now = time.time(); dt = now - last; last = now
            hot_s = hot_s + dt if t is not None and t >= HOT else 0.0
            cool_s = cool_s + dt if t is not None and t < COOL else 0.0
            new, p = decide(level, t, hot_s, cool_s, paused)
            cap = R / 'n7/load-test/cap.json'      # highest thread count the load test found sustainably cool
            if cap.exists():
                import json
                new = min(new, STEPS.index(json.loads(cap.read_text())['threads']))
            if p and not paused and any((R / 'leases').glob('cpu_tc.*.json')):
                import subprocess             # a suspended timed game would be lost on time: end the engines, finished pairs are kept
                for pid in own_processes():
                    if image(pid).lower().endswith(('blackthink.exe', 'engine.exe')):
                        subprocess.run(['taskkill', '/F', '/PID', str(pid)], capture_output=True, creationflags=0x08000000)
            changed = new != level or p != paused
            if new != level:
                hot_s = cool_s = 0.0
            level, pids = new, own_processes()
            if p and not paused:
                suspended = pids; apply(suspended, suspend=True)
            elif paused and not p:
                apply(suspended, suspend=False); suspended = []
            paused = p
            apply(pids, m=mask(STEPS[level]))
            if changed or now - last_log >= 60 or once:
                with open(log, 'a') as f:
                    f.write(f'{time.strftime("%F %T")},{"" if t is None else round(t, 1)},{STEPS[level]},{int(paused)}\n')
                last_log = now
            if once:
                return t, STEPS[level], len(pids)
            time.sleep(5)
    finally:
        apply(suspended, suspend=False)


if __name__ == '__main__':
    r = main('--once' in sys.argv)
    if r:
        print(f'cpu {r[0]} C, {r[1]} logical CPUs, {r[2]} own processes')
