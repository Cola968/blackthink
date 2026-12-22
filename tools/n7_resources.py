#!/usr/bin/env python3
"""Owner 2026-12-22: record RAM, committed memory, VRAM and SSD space during all longer jobs. One line every 30 s in gen2-run/resources.csv
(light: two Win32 calls and one nvidia-smi). 'leases' names what was running. Read-only; single instance."""
import ctypes, json, os, shutil, subprocess, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import n6_leases as nl
from n7_autopilot import alive
R = Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work\gen2-run'); F = R / 'resources.csv'
class M(ctypes.Structure): _fields_ = [('l', ctypes.c_ulong), ('load', ctypes.c_ulong)] + [(x, ctypes.c_ulonglong) for x in ('tp', 'ap', 'tpf', 'apf', 'tv', 'av', 'ex')]
def sample():
    m = M(); m.l = ctypes.sizeof(M); ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)); G = 2**30
    try: g = subprocess.run(['nvidia-smi', '--query-gpu=memory.used,temperature.gpu,power.draw,power.limit', '--format=csv,noheader,nounits'], capture_output=True, text=True, timeout=10, creationflags=0x08000000).stdout.strip().replace(' ', '')
    except Exception: g = ',,,'
    try: held = '+'.join(sorted(str(d.get('owner', '?')) for d in nl._leases(nl._dirs(str(R))))) or 'idle'
    except Exception: held = '?'
    return f"{time.strftime('%F %T')},{m.ap / G:.1f},{(m.tpf - m.apf) / G:.1f},{m.tpf / G:.1f},{shutil.disk_usage(str(R)).free / G:.1f},{g},{held}"
def main():
    lock = R / 'resources.pid'
    try:
        old = int(lock.read_text())
        if old != os.getpid() and alive(old, Path(__file__).name): return 0
    except Exception: pass
    lock.write_text(str(os.getpid()))
    if not F.exists(): F.write_text('time,ram_free_gb,commit_used_gb,commit_limit_gb,disk_free_gb,vram_mib,gpu_c,gpu_w,gpu_limit_w,leases\n')
    while not (R / 'resources.stop').exists():
        try:
            with open(F, 'a') as f: f.write(sample() + '\n')
        except Exception: pass
        time.sleep(30)
    return 0
if __name__ == '__main__': sys.exit(main())
