#!/usr/bin/env python3
"""Thermal scaling test (owner 2026-12-23): sustained throughput, temperature, clock and power for 8..16 search threads and for
physical-core against SMT placement. Exclusive cpu_tc lease after the DataForge run; MAX-A2 engines, one thread each, searching
500k nodes repeatedly (hard node limit, so completed searches = exact work). Each configuration: 90 s warm-up, 60 s measurement;
aborted at >= 85 C. No clock, voltage, BIOS or fan setting is touched."""
import ctypes, json, struct, subprocess, sys, threading, time
from pathlib import Path

W = Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work'); R = W / 'gen2-run'; O = R / 'n7/thermal-scale'
sys.path.insert(0, str(W / 'bt-nr/tools'))
import n6_leases as nl
import n7_thermal as th

ENGINE = str(R / 'fastcheck/build-OD/blackthink.exe'); NET = str(R / 'n7/h512-n7a-g14m-avg3.bnn'); NODES = 500000
WARM, MEASURE = 90, 60
# logical CPU pairs (2c, 2c+1) share a core
CONFIGS = [('8 threads, one per core', 8, 0x5555), ('8 threads on 4 cores (SMT)', 8, 0x00FF), ('10 threads', 10, th.mask(10)),
           ('12 threads', 12, th.mask(12)), ('14 threads', 14, th.mask(14)), ('16 threads', 16, 0xFFFF)]


def L(m):
    print(time.strftime('%T'), m, flush=True)


def sensors():
    """temperature, clock, power from the Afterburner shared memory"""
    h = th.k.OpenFileMappingW(0x0004, False, 'MAHMSharedMemory')
    if not h:
        return {}
    p = th.k.MapViewOfFile(h, 0x0004, 0, 0, 0); out = {}
    try:
        _, _, head, n, size, stamp = struct.unpack('<5Ii', ctypes.string_at(p, 24))
        if abs(time.time() - stamp) > 15:
            return {}
        for i in range(n):
            e = p + head + i * size
            name = ctypes.string_at(e, 260).split(b'\0')[0].decode('latin1')
            if name in ('CPU temperature', 'CPU clock', 'CPU power'):
                out[name] = struct.unpack('<f', ctypes.string_at(e + 1300, 4))[0]
        return out
    finally:
        th.k.UnmapViewOfFile(p); th.k.CloseHandle(h)


def run_config(name, n, mask, fens, opts):
    stop = threading.Event(); done = [0] * n; procs = []

    def work(i):
        e = procs[i]
        def tx(s):
            e.stdin.write(s + '\n'); e.stdin.flush()
        j = i
        while not stop.is_set():
            tx('ucinewgame'); tx('position fen ' + fens[j % len(fens)]); tx(f'go nodes {NODES}')
            while True:
                line = e.stdout.readline()
                if not line:
                    return
                if line.startswith('bestmove'):
                    break
            done[i] += 1; j += n

    for i in range(n):
        e = subprocess.Popen([ENGINE], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1, creationflags=0x08000000)
        ctypes.windll.kernel32.SetProcessAffinityMask(ctypes.c_void_p(int(e._handle)), ctypes.c_size_t(mask))
        e.stdin.write(f'setoption name EvalFile value {NET}\nsetoption name Hash value 64\n' + ''.join(f"setoption name {o.split('=')[0]} value {o.split('=')[1]}\n" for o in opts) + 'isready\n'); e.stdin.flush()
        while 'readyok' not in e.stdout.readline():
            pass
        procs.append(e)
    threads = [threading.Thread(target=work, args=(i,), daemon=True) for i in range(n)]
    for t in threads:
        t.start()
    t0 = time.time(); samples = []; start = None; aborted = False; hot = 0
    while time.time() - t0 < WARM + MEASURE:
        time.sleep(2)
        s = sensors(); temp = s.get('CPU temperature')
        if temp is None:
            aborted = True; L(f'{name}: sensor lost, aborted'); break
        hot = hot + 1 if temp >= 85 else 0
        if time.time() - t0 >= WARM:
            if start is None:
                start = (time.time(), sum(done))
            samples.append(s)
        if hot >= 3:
            aborted = True; L(f'{name}: {temp:.0f} C for 6 s, aborted after {time.time() - t0:.0f} s'); break
    end = (time.time(), sum(done)); stop.set()
    for e in procs:
        e.kill()
    res = dict(config=name, threads=n, mask=hex(mask), aborted=aborted, seconds=round(time.time() - t0))
    if samples and start and end[0] - start[0] > 10:
        res.update(total_mnps=round((end[1] - start[1]) * NODES / (end[0] - start[0]) / 1e6, 2),
                   temp_mean=round(sum(x['CPU temperature'] for x in samples) / len(samples), 1), temp_max=round(max(x['CPU temperature'] for x in samples), 1),
                   clock_mean=round(sum(x.get('CPU clock', 0) for x in samples) / len(samples)), power_mean=round(sum(x.get('CPU power', 0) for x in samples) / len(samples), 1))
        res['mnps_per_thread'] = round(res['total_mnps'] / n, 3)
    L(json.dumps(res))
    return res


def main():
    O.mkdir(parents=True, exist_ok=True)
    while 'dataforge run ended' not in (R / 'n7/dataforge/run.log').read_text(encoding='utf-8'):
        time.sleep(10)
    opts = json.loads((R / 'pipeline/night.jsonl').read_text(encoding='utf-8').splitlines()[0])['cand_opts']
    import chess
    fens = []
    for line in (R / 'n7/openings-rand8-6000.txt').read_text().splitlines()[:64]:
        b = chess.Board()
        for m in line.split():
            b.push_uci(m)
        fens.append(b.fen())
    with nl.Lease(str(R), 'cpu_tc', owner='claude-thermal-scale', note='thermal scaling 8-16 threads (exclusive)', max_hold=2400, timeout=6 * 3600):
        results = []
        for name, n, mask in CONFIGS:
            t0 = time.time()
            while (th.cpu_temp() or 100) > 70 and time.time() - t0 < 180:      # cool down to a comparable start
                time.sleep(5)
            results.append(run_config(name, n, mask, fens, opts))
            (O / 'results.json').write_text(json.dumps(results, indent=1))
    ok = [r for r in results if not r['aborted'] and r.get('temp_max', 999) < 85]
    best = max(ok, key=lambda r: r['total_mnps']) if ok else None
    (O / 'best.json').write_text(json.dumps(dict(best=best, rule='highest throughput among configurations that stayed below 85 C', finished=time.strftime('%F %T'))))
    L(f'best: {best}')


if __name__ == '__main__':
    main()
