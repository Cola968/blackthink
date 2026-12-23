#!/usr/bin/env python3
"""Resume after the restart of 23.12.2026 about 11:15. Nothing starts by itself after the reboot.
  n7_resume.py           check only: GPU power limit, sensor, CPU temperature/power at idle and under a short 1- and 4-thread load
  n7_resume.py --go      after the check: start the guards and the campaign where it stopped (all steps resume from saved state)
  (internal) --late      DataForge C/D matches and the symmetry test after the central experiment"""
import json, subprocess, sys, time
from pathlib import Path

W = Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work'); R = W / 'gen2-run'; T = W / 'bt-nr/tools'
sys.path.insert(0, str(T))
PY = str(W / 'pytorch-v05-cu132/Scripts/python.exe'); NOWIN = 0x08000000


def start(script, out, *args):
    out.parent.mkdir(parents=True, exist_ok=True)
    p = subprocess.Popen([PY, '-u', str(script), *args], cwd=str(W), stdout=open(f'{out}.out', 'a'), stderr=open(f'{out}.err', 'a'),
                         creationflags=NOWIN | 0x00000200)
    print('started', script.name, *args, 'pid', p.pid)


def gpu_limit():
    return float(subprocess.run(['nvidia-smi', '-i', '0', '--query-gpu=power.limit', '--format=csv,noheader,nounits'], capture_output=True, text=True).stdout)


def check():
    import n7_thermal as th, n7_thermal_scale as ts
    limit = gpu_limit()
    print(f'GPU power limit {limit:.0f} W' + ('' if limit <= 100 else '  -> as administrator: nvidia-smi -i 0 -pl 100'))
    if th.cpu_temp() is None:
        print('NO CPU temperature: start MSI Afterburner, then run this again'); return False
    print('idle', ts.sensors())
    exe = str(R / 'fastcheck/build-OD/blackthink.exe'); net = R / 'n7/h512-n7a-g14m-avg3.bnn'
    for n in (1, 4):
        procs = [subprocess.Popen([exe], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, creationflags=NOWIN) for _ in range(n)]
        for e in procs:
            e.stdin.write(f'setoption name EvalFile value {net}\nposition startpos\ngo movetime 20000\n'); e.stdin.flush()
        temps = []; t0 = time.time()
        while time.time() - t0 < 20:
            time.sleep(2); s = ts.sensors(); temps.append(s.get('CPU temperature', 0))
            if temps[-1] >= 85:
                break
        nps = []
        for e in procs:
            try:
                e.stdin.write('stop\n'); e.stdin.flush()
                while True:
                    line = e.stdout.readline()
                    if not line or line.startswith('bestmove'): break
                    if ' nps ' in line: last = int(line.split(' nps ')[1].split()[0])
                nps.append(last)
            finally:
                e.kill()
        print(f'{n} thread(s), 20 s: temperature max {max(temps):.0f} C, {ts.sensors()}, nps per thread {[round(x / 1e6, 2) for x in nps]} M')
    return limit <= 100


def go(thermal=True):
    pyw = W / 'pytorch-v05-cu132/Scripts/pythonw.exe'
    if thermal:
        subprocess.Popen([str(pyw), str(T / 'n7_thermal.py')], cwd=str(W)); print('started thermal guard')
    start(T / 'n7_dayclose.py', R / 'n7/resume/dayclose')
    start(T / 'n7_v3_arms.py', R / 'n7/h768v3/chain')                      # resumes the running arm from its checkpoint
    start(W / 'bt-dfqs/tools/dfqs/relabel.py', R / 'n7/dfqs/relabel-10k-1m/run', '--after-training', '--workers', '14')
    start(T / 'n7_q_campaign.py', R / 'n7/q-campaign/run')
    start(T / 'n7_codex_builds.py', R / 'n7/codex/builds')
    start(Path(__file__), R / 'n7/resume/late', '--late')


def late():
    log = R / 'n7/q-campaign/chain.log'
    while not (log.exists() and ('q campaign ended' in log.read_text(encoding='utf-8'))):
        time.sleep(60)
    for arm in ('C', 'D'):                                                 # resumes from the saved pairs
        with open(R / f'n7/dataforge/match-{arm}.console.log', 'a') as f:
            subprocess.run([PY, '-u', str(T / 'n7_df_match.py'), arm], stdout=f, stderr=subprocess.STDOUT, cwd=str(W), creationflags=NOWIN)
    start(T / 'n7_v3_tests.py', R / 'n7/agents/h768v3/symmetry', 'symmetry')


if __name__ == '__main__':
    if '--late' in sys.argv:
        late()
    else:
        ok = check()
        if '--go' in sys.argv:
            if ok:
                go()
            else:
                print('not started: fix the points above first')
