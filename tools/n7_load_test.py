#!/usr/bin/env python3
"""Stepwise CPU load test (owner 2026-12-23) with the LibreHardwareMonitor web server on this PC (login from LHM_USER / LHM_PASS,
never printed or stored). Exclusive cpu_tc lease; MAX-A2 engines, one thread each, 500k-node searches (hard limit = exact work).
Ladder 1..16 threads, 60 s each (means without the first 15 s), then a 4 minute soak at the highest step that stayed below 80 C.
Limits: a step ends at >= 85 C (two readings); the ladder ends after a step that reached 82 C; no reading -> everything stops.
No clock, voltage, BIOS, power-plan or fan setting is touched."""
import base64, ctypes, json, os, re, subprocess, sys, threading, time, urllib.request
from pathlib import Path

W = Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work'); R = W / 'gen2-run'; O = R / 'n7/load-test'
sys.path.insert(0, str(W / 'bt-nr/tools'))
ENGINE = str(R / 'fastcheck/build-OD/blackthink.exe'); NET = str(R / 'n7/h512-n7a-g14m-avg3.bnn'); NODES = 500000
ORDER = (0, 2, 4, 6, 8, 10, 12, 14, 1, 3, 5, 7, 9, 11, 13, 15)          # one thread per physical core first
AUTH = 'Basic ' + base64.b64encode(f"{os.environ['LHM_USER']}:{os.environ['LHM_PASS']}".encode()).decode()
WANT = {'/amdcpu/0/temperature/2': 'temp', '/amdcpu/0/power/0': 'watt', '/amdcpu/0/clock/1': 'clock', '/lpc/it8689e/0/fan/0': 'fan',
        '/lpc/it8689e/0/temperature/4': 'vrm'}


def L(m):
    print(time.strftime('%T'), m, flush=True)


def sensors():
    """dict of the wanted values, or None if they cannot be read"""
    try:
        req = urllib.request.Request('http://127.0.0.1:8085/data.json', headers={'Authorization': AUTH})
        tree = json.load(urllib.request.urlopen(req, timeout=4))
    except Exception:
        return None
    out = {}
    stack = [tree]
    while stack:
        n = stack.pop(); stack += n.get('Children', [])
        key = WANT.get(n.get('SensorId'))
        if key:
            m = re.match(r'-?\d+(?:[.,]\d+)?', str(n.get('Value', '')))
            if m:
                out[key] = float(m[0].replace(',', '.'))
    return out if 'temp' in out else None


class Load:
    def __init__(self, n, fens, opts):
        self.n, self.fens, self.done, self.stop, self.procs = n, fens, [0] * n, threading.Event(), []
        mask = sum(1 << c for c in ORDER[:n])
        for i in range(n):
            e = subprocess.Popen([ENGINE], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1, creationflags=0x08000000)
            ctypes.windll.kernel32.SetProcessAffinityMask(ctypes.c_void_p(int(e._handle)), ctypes.c_size_t(mask))
            e.stdin.write(f'setoption name EvalFile value {NET}\nsetoption name Hash value 64\n' +
                          ''.join(f"setoption name {o.split('=')[0]} value {o.split('=')[1]}\n" for o in opts) + 'isready\n'); e.stdin.flush()
            while 'readyok' not in e.stdout.readline():
                pass
            self.procs.append(e)
        for i in range(n):
            threading.Thread(target=self.work, args=(i,), daemon=True).start()

    def work(self, i):
        e, j = self.procs[i], i
        while not self.stop.is_set():
            try:
                e.stdin.write(f'ucinewgame\nposition fen {self.fens[j % len(self.fens)]}\ngo nodes {NODES}\n'); e.stdin.flush()
                while True:
                    line = e.stdout.readline()
                    if not line:
                        return
                    if line.startswith('bestmove'):
                        break
            except OSError:
                return
            self.done[i] += 1; j += self.n

    def close(self):
        self.stop.set()
        for e in self.procs:
            e.kill()


def step(n, seconds, warm, fens, opts, label):
    load = Load(n, fens, opts); t0 = time.time(); hot = 0; samples = []; start = None; aborted = None; peak = 0
    try:
        while time.time() - t0 < seconds:
            time.sleep(2)
            s = sensors()
            if s is None:
                aborted = 'sensor lost'; break
            peak = max(peak, s['temp']); hot = hot + 1 if s['temp'] >= 85 else 0
            with open(O / 'samples.csv', 'a') as f:
                f.write(f"{time.strftime('%T')},{label},{n},{s['temp']},{s.get('watt')},{s.get('clock')},{s.get('fan')},{s.get('vrm')}\n")
            if time.time() - t0 >= warm:
                if start is None:
                    start = (time.time(), sum(load.done))
                samples.append(s)
            if hot >= 2:
                aborted = f"{s['temp']:.0f} C"; break
        end = (time.time(), sum(load.done))
    finally:
        load.close()
    res = dict(step=label, threads=n, seconds=round(time.time() - t0), peak_temp=peak, aborted=aborted)
    if samples and start and end[0] - start[0] >= 10:
        mean = lambda k: round(sum(x.get(k, 0) for x in samples) / len(samples), 1)
        res.update(total_mnps=round((end[1] - start[1]) * NODES / (end[0] - start[0]) / 1e6, 2), temp_mean=mean('temp'), watt=mean('watt'),
                   clock=mean('clock'), fan_rpm=mean('fan'), vrm=mean('vrm'))
    L(json.dumps(res))
    return res


def main():
    import n6_leases as nl, chess
    O.mkdir(parents=True, exist_ok=True)
    if not (O / 'samples.csv').exists(): (O / 'samples.csv').write_text('time,step,threads,cpu_temp,watt,clock,cpu_fan_rpm,vrm\n')
    assert sensors(), 'no CPU temperature from LibreHardwareMonitor'
    opts = json.loads((R / 'pipeline/night.jsonl').read_text(encoding='utf-8').splitlines()[0])['cand_opts']
    fens = []
    for line in (R / 'n7/openings-rand8-6000.txt').read_text().splitlines()[:64]:
        b = chess.Board()
        for m in line.split():
            b.push_uci(m)
        fens.append(b.fen())
    results = [r for r in json.loads((O / 'results.json').read_text()) if r['step'] == 'ladder' and not r['aborted']] if (O / 'results.json').exists() else []   # resume
    with nl.Lease(str(R), 'cpu_tc', owner='claude-load-test', note='stepwise CPU load test (exclusive)', max_hold=1800, timeout=600):
        L(f'idle: {sensors()}')
        for n in [x for x in (1, 2, 4, 6, 8, 10, 12, 16) if x not in {r['threads'] for r in results}]:
            t0 = time.time()
            while (sensors() or {}).get('temp', 100) > 55 and time.time() - t0 < 90:       # comparable start
                time.sleep(3)
            results.append(step(n, 40, 10, fens, opts, 'ladder'))
            (O / 'results.json').write_text(json.dumps(results, indent=1))
            if results[-1]['aborted'] or results[-1]['peak_temp'] >= 82:
                L(f'ladder ends at {n} threads'); break
        cool = [r for r in results if not r['aborted'] and r['peak_temp'] < 80 and 'total_mnps' in r]
        if cool:
            best = max(cool, key=lambda r: r['total_mnps'])
            L(f"soak 2 minutes at {best['threads']} threads")
            results.append(step(best['threads'], 120, 30, fens, opts, 'soak'))
            (O / 'results.json').write_text(json.dumps(results, indent=1))
    L('load test ended')


if __name__ == '__main__':
    main()
