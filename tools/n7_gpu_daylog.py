#!/usr/bin/env python3
"""Owner 2026-12-23: record GPU state and throughput after 5 and 15 minutes of training load (DataForge C/D), compared with the
900 MHz night runs. Read-only; ends when the DataForge run ends. Output: gen2-run/n7/dataforge/GPU-TAG.md"""
import json, subprocess, time
from pathlib import Path

R = Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work\gen2-run'); O = R / 'n7/dataforge'
OUT = O / 'GPU-TAG.md'; MARK = R / 'auto/GPU_GUARD_RUNNING.json'
NIGHT = 'Nachtlauf bei 900 MHz: A 16,1 und B 16,7 Schritte/s, Temperatur max 61/62 C, Lüfter max 35/38 %.'
STEPS = 12200


def gpu():
    q = 'temperature.gpu,clocks.sm,power.draw,power.limit,fan.speed,memory.used,utilization.gpu'
    s = subprocess.run(['nvidia-smi', '-i', '0', f'--query-gpu={q}', '--format=csv,noheader,nounits'], capture_output=True, text=True,
                       creationflags=0x08000000, timeout=10).stdout
    return [float(x) for x in s.split(',')]


def trainer(arm):
    f = O / f'train-{arm}/metrics.jsonl'
    r = [json.loads(x) for x in f.read_text().splitlines()] if f.exists() else []
    r = [x for x in r if 'step' in x and 'elapsed_s' in x]
    if len(r) < 3:
        return None, 0
    w = r[-20:]
    return (w[-1]['step'] - w[0]['step']) / max(w[-1]['elapsed_s'] - w[0]['elapsed_s'], 1e-9), w[-1]['step']


def write(line):
    with open(OUT, 'a', encoding='utf-8') as f:
        f.write(line + '\n')


write(f'# GPU Tagesbetrieb {time.strftime("%F")}\n\n{NIGHT}\n')
load, last, done, peaks = 0.0, None, set(), [0, 0, 0, 0]
while 'dataforge run ended' not in (O / 'run.log').read_text(encoding='utf-8')[-400:]:
    time.sleep(10)
    now = time.time()
    if not MARK.exists():
        last = None
        continue
    g = gpu()
    if g[6] < 30:      # precheck or start-up, not training load
        last = None
        continue
    load += now - last if last else 0
    last = now
    peaks = [max(peaks[0], g[0]), max(peaks[1], g[1]), max(peaks[2], g[2]), max(peaks[3], g[4])]
    for minutes in (5, 15):
        if minutes not in done and load >= minutes * 60:
            done.add(minutes)
            arm = 'D' if (O / 'train-D/metrics.jsonl').exists() else 'C'
            rate, step = trainer(arm)
            rest = None if not rate else (STEPS - step + (STEPS if arm == 'C' else 0)) / rate / 60
            write(f'## Nach {minutes} Minuten Trainingslast ({time.strftime("%T")}, Arm {arm}, Schritt {step}/{STEPS})\n\n'
                  f'- Temperatur {g[0]:.0f} C, SM-Takt {g[1]:.0f} MHz, Leistung {g[2]:.0f} W (Limit {g[3]:.0f} W), Lüfter {g[4]:.0f} %\n'
                  f'- VRAM {g[5]:.0f} MiB, Auslastung {g[6]:.0f} %\n'
                  f'- Durchsatz {"unbekannt" if not rate else f"{rate:.1f} Schritte/s"}; Rest C und D etwa {"unbekannt" if rest is None else f"{rest:.0f} min"}\n'
                  f'- Höchstwerte bisher: {peaks[0]:.0f} C, {peaks[1]:.0f} MHz, {peaks[2]:.0f} W, {peaks[3]:.0f} %\n')
write(f'\nTraining beendet. Trainingslast gesamt {load / 60:.1f} min; Höchstwerte {peaks[0]:.0f} C, {peaks[1]:.0f} MHz, {peaks[2]:.0f} W, Lüfter {peaks[3]:.0f} %. '
      f'Nicht erreichte Messpunkte: {[m for m in (5, 15) if m not in done]}')
