#!/usr/bin/env python3
"""Owner 2026-12-23, extended night release until 24.12. 09:00 (all 16 threads). Guard of the campaign:
  every minute  RAM, free disk, CPU load, GPU reading -> n7/health.csv
  every 10 min  Windows hardware errors (WHEA) since the start: any new one stops the campaign's own jobs
  23:59         GPU day profile ends: running trainings are stopped (checkpoints every 1,000 steps); from then on the unchanged night
                GPU limits apply (the guard's precheck refuses without the 900 MHz lock)
  24.12. 09:00  the campaign's own jobs are stopped (match pairs, relabels and checkpoints are resumable)
CPU temperature cannot be read without administrator tools and is therefore NOT monitored."""
import ctypes, datetime as dt, json, shutil, subprocess, sys, time
from pathlib import Path

R = Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work\gen2-run')
OWN = r'n7_jobs|n7_v3_arms|n7_df_after_h768|n7_df_match|n7_gpu_daylog|n7_v3_tests|tools.dfqs|sprt\.py|nnue_train_fast|n7_leased|n7_h768_chain|n7_night_'
GPU_JOBS = r'nnue_train_fast'
arg = lambda name, default: sys.argv[sys.argv.index(name) + 1] if name in sys.argv else default   # test switches
END = dt.datetime.fromisoformat(arg('--at', '2026-12-24T09:00'))
GPU_END = dt.datetime.fromisoformat(arg('--gpu-at', '2026-12-23T23:59'))
OWN = arg('--pattern', OWN); GPU_JOBS = arg('--gpu-pattern', GPU_JOBS)
R = Path(arg('--root', str(R)))
NOWIN = 0x08000000


def L(m):
    with open(R / 'n7/dayclose.log', 'a', encoding='utf-8') as f:
        f.write(time.strftime('%F %T ') + m + '\n')


def ps(q):
    return subprocess.run(['powershell', '-NoProfile', '-Command', q], capture_output=True, text=True, creationflags=NOWIN).stdout.split()


def stop(pattern):
    return ps(("Get-CimInstance Win32_Process | Where-Object { $_.Name -match '^(python|pythonw)' -and $_.CommandLine -match '%s' -and "
               "$_.CommandLine -notmatch 'n7_dayclose' } | ForEach-Object { taskkill /T /F /PID $_.ProcessId | Out-Null; $_.ProcessId }") % pattern)


def whea(since):
    return ps(f"@(Get-WinEvent -FilterHashtable @{{LogName='System'; ProviderName='Microsoft-Windows-WHEA-Logger'; StartTime='{since}'}} -ErrorAction SilentlyContinue).Count")


def health():
    class M(ctypes.Structure):
        _fields_ = [('l', ctypes.c_ulong), ('load', ctypes.c_ulong)] + [(x, ctypes.c_ulonglong) for x in ('tp', 'ap', 'tpf', 'apf', 'tv', 'av', 'ex')]
    m = M(); m.l = ctypes.sizeof(M); ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
    v = [ctypes.c_ulonglong() for _ in range(3)]
    ctypes.windll.kernel32.GetSystemTimes(*map(ctypes.byref, v)); a = (v[0].value, v[1].value + v[2].value); time.sleep(1)
    ctypes.windll.kernel32.GetSystemTimes(*map(ctypes.byref, v)); b = (v[0].value, v[1].value + v[2].value)
    try:
        g = subprocess.run(['nvidia-smi', '-i', '0', '--query-gpu=temperature.gpu,clocks.sm,power.draw,fan.speed', '--format=csv,noheader,nounits'],
                           capture_output=True, text=True, timeout=10, creationflags=NOWIN).stdout.strip().replace(' ', '')
    except Exception:
        g = 'unreadable'
    return m.ap / 2**30, shutil.disk_usage(str(R)).free / 2**30, 100 * (1 - (b[0] - a[0]) / max(b[1] - a[1], 1)), g


def main():
    (R / 'n7').mkdir(parents=True, exist_ok=True)
    since = time.strftime('%Y-%m-%dT%H:%M:%S')
    csv = R / 'n7/health.csv'
    if not csv.exists():
        csv.write_text('time,ram_free_gb,disk_free_gb,cpu_load_pct,gpu_temp,gpu_sm,gpu_watt,gpu_fan\n')
    gpu_done, last_whea, warned = False, 0.0, False
    started = time.time()
    L(f'guard of the campaign started; GPU trainings end {GPU_END}, everything ends {END}')
    while dt.datetime.now() < END:
        ram, disk, load, g = health()
        with open(csv, 'a') as f:
            f.write(f'{time.strftime("%F %T")},{ram:.1f},{disk:.0f},{load:.0f},{g}\n')
        if disk < 75 and not warned:
            warned = True; L(f'WARNING: only {disk:.0f} GB free, start no new data jobs')
        if not gpu_done and dt.datetime.now() >= GPU_END:
            L(f'GPU day profile ended, stopped trainings: {stop(GPU_JOBS)}'); gpu_done = True
        th = R / 'n7/thermal.csv'
        if time.time() - started > 180 and (not th.exists() or time.time() - th.stat().st_mtime > 180):   # owner: temperature watched all the time
            L(f'THERMAL GUARD SILENT; campaign stopped: {stop(OWN)}'); return
        if time.time() - last_whea > 600:
            last_whea = time.time()
            n = whea(since)
            if n and n[0].isdigit() and int(n[0]) > 0:
                L(f'HARDWARE ERROR: {n[0]} WHEA events; campaign stopped: {stop(OWN)}'); return
        time.sleep(min(60, max((END - dt.datetime.now()).total_seconds(), 0)))
    L(f'campaign ended, stopped own jobs: {stop(OWN)}')


if __name__ == '__main__':
    main()
