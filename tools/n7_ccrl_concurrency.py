#!/usr/bin/env python3
"""Owner 2026-12-22: can two CCRL-style games (2 x 1 thread) run beside a GPU training if physical cores are separated by process affinity?
Measures the Stockfish 10 bench (CCRL's time-control benchmark; own build, signature 3939338) and Blackthink NPS on the two game cores,
without and with the training, identical CPU assignment. Changes no rule and no policy; the report is a recommendation only.

Layout (Ryzen 7 5700X, core n = logical 2n, 2n+1): game A on logical 12 (core 6), game B on logical 14 (core 7), siblings 13/15 get none of
our processes; trainer and this harness on logical 0-11 (cores 0-5). Other programs (Windows, desktop) are NOT restricted.

PRE-REGISTERED: order A B B A A B B A (A = training suspended, B = training running), 180 s each. Per core and engine: paired loss
1 - median(B)/median(A) for the 4 adjacent pairs, mean and 95 % t interval. PASS only if for BOTH cores and Stockfish 10: mean <= 2 % AND
upper bound <= 2 % AND the four A medians differ by <= 1.5 %. mean <= 2 % but one of the other two violated = INCONCLUSIVE. Otherwise FAIL.
Blackthink is reported beside it and must not exceed 2 % mean loss for a PASS. GPU >= 83 C or unreadable = immediate stop, no retry."""
import ctypes, datetime as dt, json, math, os, re, statistics as st, subprocess, sys, threading, time
from pathlib import Path
W = Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work'); R = W / 'gen2-run'; sys.path.insert(0, str(W / 'bt-nr/tools'))
from n6_leases import Lease
from n7_pipeline import suspend, tree
SMOKE = '--smoke' in sys.argv
O = R / 'n7' / ('ccrl-concurrency-smoke' if SMOKE else 'ccrl-concurrency'); O.mkdir(parents=True, exist_ok=True)
PY = str(W / 'pytorch-v05-cu132/Scripts/python.exe'); NOWIN = 0x08000000
SF = str(W / 'stockfish10/stockfish10-x64-popcnt.exe'); BT = str(R / 'fastcheck/build-MD/blackthink.exe'); NET = str(R / 'n7/h512-n7a-g14m-avg3.bnn')
GAME_CPUS = [12, 14]; REST_MASK = 0x0FFF; ALL_MASK = 0xFFFF
PHASE_S, SETTLE_S, REF_S = (6, 1, 6) if SMOKE else (180, 30, 120); ORDER = 'ABBAABBA'
T4 = {2: 12.71, 3: 4.303, 4: 3.182}
def log(m): open(O / 'run.log', 'a', encoding='utf-8').write(time.strftime('%F %T ') + m + '\n')
def pin(proc, mask): ctypes.windll.kernel32.SetProcessAffinityMask(ctypes.c_void_p(int(proc._handle)), ctypes.c_size_t(mask))
def pin_tree(pid, mask):
    k = ctypes.windll.kernel32
    for p in tree(pid):
        h = k.OpenProcess(0x0200 | 0x0400, False, p)
        if h: k.SetProcessAffinityMask(ctypes.c_void_p(h), ctypes.c_size_t(mask)); k.CloseHandle(ctypes.c_void_p(h))
# ---- telemetry: GPU each second, effective clock of the game CPUs each 5 s
gpu_rows, clk_rows = [], []; stop = threading.Event(); abort = threading.Event(); phase = {'tag': 'setup'}
def gpu_monitor():
    p = subprocess.Popen(['nvidia-smi', '--query-gpu=temperature.gpu,power.draw,utilization.gpu,clocks.sm,fan.speed', '--format=csv,noheader,nounits', '-l', '1'], stdout=subprocess.PIPE, text=True, creationflags=NOWIN)
    last = [time.time()]
    def watchdog():
        while not stop.wait(1):
            if time.time() - last[0] > 6: log('GPU telemetry stopped'); abort.set()
    threading.Thread(target=watchdog, daemon=True).start()
    with open(O / 'gpu.csv', 'a') as f:
        for line in p.stdout:
            try: v = [float(x) for x in line.split(',')]
            except ValueError: continue
            if not (math.isfinite(v[0]) and 1 <= v[0] <= 120): continue
            last[0] = time.time(); gpu_rows.append((phase['tag'], v)); f.write(f"{time.strftime('%T')},{phase['tag']},{line.strip()}\n")
            if v[0] >= 83: log(f'GPU {v[0]:.0f} C >= 83 C: stop'); abort.set()
            if stop.is_set(): break
    p.kill()
def clock_monitor():
    q = "Get-CimInstance Win32_PerfFormattedData_Counters_ProcessorInformation | ?{$_.Name -in '0,12','0,14'} | %{ \"$($_.Name)=$($_.PercentProcessorPerformance)\" }"
    while not stop.wait(5):
        out = subprocess.run(['powershell', '-NoProfile', '-Command', q], capture_output=True, text=True, creationflags=NOWIN).stdout.split()
        for l in out:
            n, _, v = l.partition('=')
            if v.isdigit(): clk_rows.append((phase['tag'], int(n.split(',')[1]), int(v)))
# ---- benchmarks
def sf_bench(cpu):
    p = subprocess.Popen([SF, 'bench'], stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True, creationflags=NOWIN); pin(p, 1 << cpu)
    err = p.communicate(timeout=120)[1]
    g = lambda k: int(re.search(k + r'\s*:\s*(\d+)', err)[1])
    if g('Nodes searched') != 3939338: raise RuntimeError('Stockfish 10 signature mismatch')
    return g('Nodes/second'), g(r'Total time \(ms\)')
class BT_:
    def __init__(s, cpu):
        s.p = subprocess.Popen([BT], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1, creationflags=NOWIN); pin(s.p, 1 << cpu)
        s.tx(f'setoption name EvalFile value {NET}'); s.tx('setoption name Hash value 64'); s.tx('isready')
        while 'readyok' not in s.p.stdout.readline(): pass
    def tx(s, c): s.p.stdin.write(c + '\n'); s.p.stdin.flush()
    def nps(s):
        s.tx('ucinewgame'); s.tx('position startpos moves e2e4 c7c5 g1f3 d7d6 d2d4 c5d4 f3d4 g8f6 b1c3 a7a6'); s.tx(f"go nodes {200000 if SMOKE else 3000000}"); last = 0
        while True:
            l = s.p.stdout.readline()
            if not l: raise RuntimeError('blackthink died')
            m = re.search(r' nps (\d+)', l)
            if m: last = int(m[1])
            if l.startswith('bestmove'): return last
    def close(s):
        s.tx('quit'); s.p.wait(10)
def measure(tag, seconds):
    phase['tag'] = tag; res = {c: {'sf': [], 'sf_ms': [], 'bt': []} for c in GAME_CPUS}; errors = []
    def loop(cpu):
        try:
            engine = BT_(cpu); end = time.time() + seconds
            while time.time() < end and not abort.is_set():
                n, ms = sf_bench(cpu); res[cpu]['sf'].append(n); res[cpu]['sf_ms'].append(ms); res[cpu]['bt'].append(engine.nps())
            engine.close()
        except Exception as e: errors.append(repr(e)); abort.set()
    t = [threading.Thread(target=loop, args=(c,)) for c in GAME_CPUS]
    for x in t: x.start()
    for x in t: x.join()
    if errors: raise RuntimeError(errors[0])
    if abort.is_set(): raise RuntimeError('aborted (temperature or telemetry)')
    return {str(c): dict(n=len(v['sf']), sf=st.median(v['sf']), sf_ms=st.median(v['sf_ms']), sf_cv=100 * st.pstdev(v['sf']) / st.mean(v['sf']), bt=st.median(v['bt']), bt_cv=100 * st.pstdev(v['bt']) / st.mean(v['bt'])) for c, v in res.items()}
# ---- trainer (throwaway copy of the campaign training; reads the pack, writes only to O)
def start_trainer():
    import n7_power
    ok, msg = n7_power.check(); log(msg)
    if not ok: raise RuntimeError(msg)
    out = O / f'train-{time.strftime("%H%M%S")}'
    cmd = [PY, '-u', str(W / 'bt-nr/tools/nnue_train.py'), '--pack', str(R / 'pack-auto-16-train'), '--out', str(out), '--hidden', '512', '--arch', '2', '--bucket-scheme', '1', '--qat', '--epochs', '200',
           '--batch', '16384', '--lr', '0.0003', '--lr-final-ratio', '0.1', '--wdl-lambda', '0.25', '--seed', '6', '--device', 'cuda', '--owner-approved-gpu', '--stream-chunk-rows', '262144',
           '--init-checkpoint', str(R / 'h512-p16/best.pt')]
    p = subprocess.Popen(cmd, stdout=open(O / 'trainer.log', 'a'), stderr=subprocess.STDOUT, cwd=str(W), creationflags=0x4000 | NOWIN)
    return p, out / 'metrics.jsonl'
def step_of(metrics):
    for l in reversed(metrics.read_text().splitlines()):
        x = json.loads(l)
        if 'step' in x: return x['step']
    return 0
def steps_per_s(metrics, seconds):
    a, ta = step_of(metrics), time.time(); time.sleep(seconds); return (step_of(metrics) - a) / (time.time() - ta)
def evaluate(phases):
    out = {}
    for cpu in map(str, GAME_CPUS):
        for eng in ('sf', 'bt'):
            a = [p['res'][cpu][eng] for p in phases if p['kind'] == 'A']; loss = []
            for i in range(0, len(phases) - 1, 2):
                pair = {p['kind']: p['res'][cpu][eng] for p in phases[i:i + 2]}; loss.append(100 * (1 - pair['B'] / pair['A']))
            m = st.mean(loss); half = T4[len(loss)] * st.stdev(loss) / math.sqrt(len(loss))
            out[f'{eng}-{cpu}'] = dict(pair_loss_pct=[round(x, 2) for x in loss], mean_loss_pct=round(m, 2), upper95_pct=round(m + half, 2), lower95_pct=round(m - half, 2), a_spread_pct=round(100 * (max(a) - min(a)) / st.median(a), 2))
    sf = [out[f'sf-{c}'] for c in GAME_CPUS]; bt = [out[f'bt-{c}'] for c in GAME_CPUS]
    if any(x['mean_loss_pct'] > 2 for x in sf + bt): v = 'FAIL'
    elif all(x['upper95_pct'] <= 2 and x['a_spread_pct'] <= 1.5 for x in sf): v = 'PASS'
    else: v = 'INCONCLUSIVE'
    return out, v
def report(data):
    md = ['# CCRL-style games beside GPU training: affinity test', '', f"{data['start']}. Game CPUs {GAME_CPUS} (cores 6, 7), trainer and harness on CPUs 0-11. Order {ORDER}, {PHASE_S} s per phase.",
          'Parallel operation is a possible DEVIATION from CCRL testing conditions; this test does not show CCRL acceptance. No resource rule was changed.', '']
    if 'verdict' in data:
        md += [f"**Verdict (pre-registered): {data['verdict']}**", '', '| engine, CPU | mean NPS loss % | 95 % interval | pair losses % | spread of A medians % |', '|---|---:|---|---|---:|']
        md += [f"| {'Stockfish 10' if k.startswith('sf') else 'Blackthink'} {k.split('-')[1]} | {v['mean_loss_pct']} | {v['lower95_pct']} .. {v['upper95_pct']} | {v['pair_loss_pct']} | {v['a_spread_pct']} |" for k, v in data['stats'].items()]
    md += ['', '| phase | CPU | SF10 NPS | SF10 bench ms | CV % | Blackthink NPS | CV % | clock % of base | GPU temp max | GPU W |', '|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    for p in data['phases']:
        g = [v for t, v in gpu_rows if t == p['tag']]
        for c in GAME_CPUS:
            r = p['res'][str(c)]; k = [v for t, n, v in clk_rows if t == p['tag'] and n == c]
            md.append(f"| {p['tag']} | {c} | {r['sf']:,.0f} | {r['sf_ms']:.0f} | {r['sf_cv']:.2f} | {r['bt']:,.0f} | {r['bt_cv']:.2f} | {st.mean(k) if k else 0:.0f} | {max((x[0] for x in g), default=0):.0f} | {st.mean(x[1] for x in g) if g else 0:.0f} |")
    md += ['', '## Training throughput (steps/s, batch 16384)', ''] + [f'- {k}: {v:.2f}' for k, v in data['train'].items()]
    ms = [p['res'][str(c)]['sf_ms'] for p in data['phases'] if p['kind'] == 'A' for c in GAME_CPUS]
    if ms: md += ['', f"Median SF10 bench time without training: {st.median(ms):.0f} ms. Time-control factor against a 2054 ms reference (forum figure, NOT verified from CCRL): {st.median(ms) / 2054:.3f}."]
    md += ['', 'Limits: NPS proxy, not games; CPU temperature is not readable without administrator rights (effective clock shown instead); SF10 is an own build, not the CCRL binary.']
    (O / 'REPORT.md').write_text('\n'.join(md), encoding='utf-8')
def body():
    data = {'start': time.strftime('%F %T'), 'phases': [], 'train': {}}
    save = lambda: ((O / 'results.json').write_text(json.dumps(data, indent=1)), report(data))
    threading.Thread(target=gpu_monitor, daemon=True).start(); threading.Thread(target=clock_monitor, daemon=True).start()
    trainer = None; suspended = False
    try:
        if not SMOKE:
            trainer, metrics = start_trainer(); until = time.time() + 600
            while not (metrics.exists() and step_of(metrics) >= 500):
                if time.time() > until or trainer.poll() is not None: raise RuntimeError('trainer did not start')
                time.sleep(5)
            phase['tag'] = 'train-unpinned'; data['train']['unpinned, no benchmarks'] = steps_per_s(metrics, REF_S)
            pin_tree(trainer.pid, REST_MASK); time.sleep(10)
            phase['tag'] = 'train-pinned'; data['train']['pinned to CPUs 0-11, no benchmarks'] = steps_per_s(metrics, REF_S); log(f"train {data['train']}")
        b_rates = []
        for i, kind in enumerate(ORDER):
            tag = f'{i + 1}{kind}'; phase['tag'] = 'settle'
            if trainer and (kind == 'A') != suspended: suspend(trainer.pid, kind == 'A'); suspended = kind == 'A'
            time.sleep(SETTLE_S)
            if trainer and trainer.poll() is not None: raise RuntimeError('trainer ended early')
            s0 = step_of(metrics) if trainer and kind == 'B' else None; t0 = time.time()
            res = measure(tag, PHASE_S)
            if s0 is not None: b_rates.append((step_of(metrics) - s0) / (time.time() - t0))
            data['phases'].append({'tag': tag, 'kind': kind, 'res': res}); log(f'{tag} {res}'); save()
        if b_rates: data['train']['pinned, beside two benchmark streams'] = st.mean(b_rates)
        if not SMOKE: data['stats'], data['verdict'] = evaluate(data['phases']); log('verdict ' + data['verdict'])
        save()
    finally:
        stop.set()
        if trainer:
            if suspended: suspend(trainer.pid, False)
            for q in reversed(tree(trainer.pid)): subprocess.run(['taskkill', '/F', '/PID', str(q)], capture_output=True, creationflags=NOWIN)
def main():
    ctypes.windll.kernel32.SetProcessAffinityMask(ctypes.c_void_p(-1), ctypes.c_size_t(REST_MASK))
    if SMOKE: body(); log('smoke done'); return 0
    log('queueing (exclusive)')
    with Lease(R, 'cpu_tc', owner='claude-ccrl-concurrency', note='affinity test: SF10 bench with and without training (about 35 min)', max_hold=3600, timeout=12 * 3600):
        if dt.datetime.now().time() >= dt.time(21, 20): log('too late today (night protection), not started'); return 1
        try: body()
        except Exception as e: log(f'ABORTED: {e!r}'); return 1
    log('done'); return 0
if __name__ == '__main__': sys.exit(main())
