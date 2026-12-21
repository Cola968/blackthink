#!/usr/bin/env python3
"""Light read-only sampler (every 15 s): GPU util/mem-util/power/SM clock/temp/VRAM/throttle reasons (nvidia-smi query only, never sets anything), system CPU load and CPU seconds of running nnue_train.py processes
(-> CPU % of the trainer = data-feed pressure). CSV: gen2-run/n7/gpu-monitor.csv. Analyse with n7_gpu_monitor.py --summary (mean over rows where trainer=1)."""
import csv, subprocess, sys, time
from pathlib import Path
CSV = Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work\gen2-run\n7\gpu-monitor.csv')
PS = "$t=Get-CimInstance Win32_Process | ?{$_.CommandLine -match 'nnue_train\\.py' -and $_.Name -match 'python'}; $c=0;$n=0; foreach($x in $t){$p=Get-Process -Id $x.ProcessId -ea 0; if($p){$c+=$p.CPU;$n++}}; \"$n $c $((Get-CimInstance Win32_Processor).LoadPercentage)\""
def sample():
    g = subprocess.run(['nvidia-smi', '--query-gpu=utilization.gpu,utilization.memory,power.draw,clocks.sm,temperature.gpu,memory.used,clocks_event_reasons.active,power.limit', '--format=csv,noheader,nounits'], capture_output=True, text=True).stdout.strip().split(', ')
    p = subprocess.run(['powershell', '-NoProfile', '-Command', PS], capture_output=True, text=True).stdout.split()
    return g, p
if '--summary' in sys.argv:
    rows = [r for r in csv.DictReader(CSV.open()) if r['trainer'] == '1']
    if not rows: print('no trainer samples'); sys.exit()
    f = lambda k: (lambda v: sum(v) / max(1, len(v)))([float(r[k]) for r in rows if r[k] != ''])
    print(f"n={len(rows)} samples (15 s): GPU util {f('gpu_util'):.0f} %, power {f('power_w'):.0f} W, SM {f('sm_mhz'):.0f} MHz, temp {f('temp_c'):.0f} C, VRAM max {max(float(r['vram_mib']) for r in rows):.0f} MiB, trainer CPU {f('trainer_cpu_pct'):.0f} % of one core, system CPU {f('sys_cpu_pct'):.0f} %"); sys.exit()
CSV.parent.mkdir(exist_ok=True); new = not CSV.exists(); last = None
with CSV.open('a', newline='') as fh:
    w = csv.writer(fh)
    if new: w.writerow(['time', 'trainer', 'gpu_util', 'mem_util', 'power_w', 'sm_mhz', 'temp_c', 'vram_mib', 'throttle', 'power_limit', 'trainer_cpu_pct', 'sys_cpu_pct']); fh.flush()
    while True:
        try:
            g, p = sample(); n, cpu, load = int(p[0]), float(p[1].replace(',', '.')), p[2]
            pct = '' if last is None or n == 0 else round(100 * max(0.0, cpu - last) / 15, 1); last = cpu if n else None
            w.writerow([time.strftime('%F %T'), 1 if n else 0, g[0], g[1], g[2], g[3], g[4], g[5], g[6], g[7], pct, load]); fh.flush()
        except Exception as e: pass
        time.sleep(15)
