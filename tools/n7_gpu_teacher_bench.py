#!/usr/bin/env python3
"""Isolated GPU-teacher THROUGHPUT test (owner approval 2026-12-22: one GPU hour after Gen16). No training, no labels written to any pack.
Waits until Gen16 is finished, then takes the gpu_train lease (excludes all timed tests and fixed-node runs) for at most 1 h.
H512 = real champion checkpoint; wider nets = random weights (throughput only, NO quality statement).
usage: n7_gpu_teacher_bench.py [--smoke]   (--smoke: tiny CPU run without lease, checks the code path)"""
import datetime as dt, json, os, re, subprocess, sys, threading, time
from pathlib import Path
import numpy as np, torch
W = Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work'); R = W / 'gen2-run'; sys.path.insert(0, str(W / 'bt-nr/tools'))
import nnue_train as nt
from n6_leases import Lease
SMOKE = '--smoke' in sys.argv; SWEEP = '--sweep' in sys.argv; O = R / 'n7' / ('gpu-teacher-smoke' if SMOKE else 'gpu-teacher-sweep' if SWEEP else 'gpu-teacher'); O.mkdir(parents=True, exist_ok=True)
DEV = torch.device('cpu' if SMOKE else 'cuda'); NOWIN = 0x08000000; SCALE = 400
def log(m):
    with open(O / 'run.log', 'a', encoding='utf-8') as f: f.write(time.strftime('%F %T ') + m + '\n')
def v2_done():
    """True once Gen16 v2 is completely tested: rejected, or promoted AND its long confirmation has exited."""
    s = (R / 'auto/auto.log').read_text(encoding='utf-8', errors='replace')
    if re.search(r'gen 16: (REJECTED) h512-a16v2', s): return True
    return bool(re.search(r'gen 16: PROMOTED[^\n]*h512-a16v2', s)) and 'long-confirm-h512-a16v2 exit' in s
# ---- GPU telemetry (one persistent nvidia-smi stream, 1 line per second; hotspot is not exposed by nvidia-smi on this card)
samples, stop = [], threading.Event(); cur = {'tag': ''}
FIELDS = 'utilization.gpu,memory.used,temperature.gpu,fan.speed,power.draw,clocks.sm,clocks.mem,utilization.memory,power.limit,enforced.power.limit,clocks_event_reasons.active'
NAMES = ['util', 'vram_mib', 'temp', 'fan', 'power_w', 'sm_mhz', 'mem_mhz', 'mem_util', 'power_limit_w', 'enforced_limit_w', 'throttle']
WARN_C, ABORT_C = 80.0, 83.0; HOLD_LOW, HOLD_HIGH = 72.0, 75.0; STALE_S = 4.0
class HeatAbort(Exception): pass
class Governor:
    """software duty cycle: after each batch sleep busy*(1-duty)/duty. Holds HOLD_LOW..HOLD_HIGH, cuts hard from WARN_C, aborts at ABORT_C. No driver setting is touched."""
    def __init__(self): self.duty = 0.5; self.temp = 0.0; self.at = time.time(); self.run_dir = None
    def update(self, temp):
        self.temp = temp; self.at = time.time()
        if temp >= WARN_C: self.duty = min(self.duty * 0.5, 0.25)
        elif temp > HOLD_HIGH: self.duty -= 0.02 * min(temp - HOLD_HIGH, 4)
        elif temp < HOLD_LOW: self.duty += 0.02
        self.duty = min(1.0, max(0.10, self.duty))
    def check(self):
        d = self.run_dir   # sweep only: stop on request of the administrator script, or when a script that was there has gone silent
        if d is not None:
            if (d / 'admin-abort').exists(): raise HeatAbort('administrator script requested a stop')
            beat = d / 'admin'
            if beat.exists() and time.time() - beat.stat().st_mtime > 20: raise HeatAbort('administrator script is silent')
        if self.temp >= ABORT_C: raise HeatAbort(f'GPU {self.temp:.0f} C >= {ABORT_C:.0f} C')
        if not SMOKE and time.time() - self.at > STALE_S: raise HeatAbort('temperature telemetry stopped')
    def pace(self, busy):
        self.check()
        if not SMOKE and self.duty < 1.0: time.sleep(min(busy * (1 - self.duty) / self.duty, 0.5))
GOV = Governor(); TEL = {}
def monitor():
    p = subprocess.Popen(['nvidia-smi', f'--query-gpu={FIELDS}', '--format=csv,noheader,nounits', '-l', '1'], stdout=subprocess.PIPE, text=True, creationflags=NOWIN); TEL['proc'] = p
    with open(O / 'telemetry.csv', 'a', encoding='utf-8') as f:
        f.write('time,tag,duty,' + ','.join(NAMES) + ',hotspot_c\n')
        for line in p.stdout:
            v = [x.strip() for x in line.split(',')]
            if len(v) != len(NAMES): continue
            try: row = dict(zip(NAMES, [float(x) for x in v[:-1]] + [v[-1]]))
            except ValueError: continue
            # empty, N/A, NaN or implausible readings are dropped; without a valid one for STALE_S the run aborts
            if not (1.0 <= row['temp'] <= 120.0 and 30.0 <= row['power_limit_w'] <= 1000.0 and 30.0 <= row['enforced_limit_w'] <= 1000.0): continue
            GOV.update(row['temp']); samples.append((time.time(), cur['tag'], GOV.duty, row))
            f.write(f"{time.strftime('%F %T')},{cur['tag']},{GOV.duty:.2f}," + ','.join(v) + ',n/a\n'); f.flush()
            if stop.is_set(): break
def stats(tag, since=0.0):
    a = [s for s in samples if s[1] == tag and s[0] >= since]
    if not a: return {}
    c = lambda k: np.array([s[3][k] for s in a])
    return dict(util=round(c('util').mean(), 1), vram_mib=int(c('vram_mib').max()), temp_mean=round(c('temp').mean(), 1), temp_max=c('temp').max(), fan_mean=round(c('fan').mean(), 1), fan_max=c('fan').max(),
                power_w=round(c('power_w').mean(), 1), power_limit_w=c('power_limit_w').max(), sm_mhz=int(c('sm_mhz').mean()), mem_mhz=int(c('mem_mhz').mean()), duty_mean=round(float(np.mean([s[2] for s in a])), 2), samples=len(a))
def settle(limit=70, max_wait=60):
    """one bounded pause between measurements; if the card is still above the hold band afterwards the run is aborted (no retry loop)"""
    if SMOKE: return 0.0
    a = time.time(); cur['tag'] = 'pause'; time.sleep(1.5)
    while GOV.temp >= limit and time.time() - a < max_wait: GOV.check(); time.sleep(1.0)
    if GOV.temp > HOLD_HIGH: raise HeatAbort(f'still {GOV.temp:.0f} C after {max_wait} s pause')
    GOV.duty = 0.5
    return time.time() - a
# ---- nets and data
def make_net(h, prec):
    net = nt.BTNet(h, 6, qat=False, arch=2, scheme=1)
    if h == 512:
        net.load_state_dict(torch.load(R / 'champions/h512-a16c0-best.pt', map_location='cpu', weights_only=False)['model'], strict=True)
    net = net.to(DEV).eval()
    return net.half() if prec == 'fp16' else net.bfloat16() if prec == 'bf16' else net
def forward(net, rec):
    d = nt.decode(rec, 2, 1, need_classical=False)
    return (net(d['f_stm'], d['f_nstm'], d['bucket'], qat=False).float() * SCALE).clamp(-32000, 32000).to(torch.int16)
LAST = {}
def run(net, pool, batch, mode, seconds):
    """mode: forward (decoded features resident on device) | decode (records resident) | e2e (host records -> pinned -> device -> decode -> eval -> int16 back into a record copy)"""
    n, t0 = 0, None; rows = len(pool); pin = not SMOKE
    res = pool[:max(batch * 4, batch)]; res_t = torch.from_numpy(np.array(res)).to(DEV)
    if mode == 'forward': ds = [nt.decode(res_t[i * batch:(i + 1) * batch], 2, 1, need_classical=False) for i in range(len(res_t) // batch)]
    buf = torch.empty((batch, 32), dtype=torch.uint8, pin_memory=pin); out = torch.empty(batch, dtype=torch.int16, pin_memory=pin); sink = np.empty((batch, 32), np.uint8)
    xfer_s = 0.0; k = 0; warm = time.time() + (0.2 if SMOKE else 1.0)
    slots = [[torch.empty((batch, 32), dtype=torch.uint8, pin_memory=pin), torch.empty(batch, dtype=torch.int16, pin_memory=pin), None if SMOKE else torch.cuda.Event(), False] for _ in range(2)] if mode == 'e2e-pipe' else None
    cpu0 = time.process_time(); wall0 = time.time()
    with torch.inference_mode():
        while True:
            now = time.time()
            if t0 is None and now >= warm:
                if not SMOKE: torch.cuda.synchronize()
                t0 = time.time(); n = 0; xfer_s = 0.0
            if t0 is not None and now - t0 >= seconds: break
            b0 = time.perf_counter()
            if mode == 'forward':
                d = ds[k % len(ds)]; net(d['f_stm'], d['f_nstm'], d['bucket'], qat=False)
            elif mode == 'decode':
                i = (k * batch) % (len(res_t) - batch + 1); forward(net, res_t[i:i + batch])
            elif mode == 'e2e-pipe':
                s_ = k % 2; i = (k * batch) % (rows - batch); a = time.perf_counter()
                slots[s_][0].numpy()[:] = pool[i:i + batch]; xfer_s += time.perf_counter() - a
                y = forward(net, slots[s_][0].to(DEV, non_blocking=True)); slots[s_][1].copy_(y, non_blocking=True); slots[s_][3] = True
                if not SMOKE: slots[s_][2].record()
                prev = slots[1 - s_]
                if prev[3]:
                    if not SMOKE: prev[2].synchronize()
                    a = time.perf_counter(); sink[:] = prev[0].numpy(); sink[:, 24:26] = prev[1].numpy().view(np.uint8).reshape(batch, 2); xfer_s += time.perf_counter() - a
            else:
                i = (k * batch) % (rows - batch); a = time.perf_counter()
                chunk = np.array(pool[i:i + batch]); buf.numpy()[:] = chunk
                x = buf.to(DEV, non_blocking=True); xfer_s += time.perf_counter() - a
                out.copy_(forward(net, x))   # synchronising copy back to the host
                a = time.perf_counter(); sink[:] = chunk; sink[:, 24:26] = out.numpy().view(np.uint8).reshape(batch, 2); xfer_s += time.perf_counter() - a
            n += batch; k += 1
            if not SMOKE: torch.cuda.synchronize()   # no queued work may run past the pause or the abort
            GOV.pace(time.perf_counter() - b0)
        if not SMOKE: torch.cuda.synchronize()
    LAST['cpu_cores'] = round((time.process_time() - cpu0) / max(time.time() - wall0, 1e-9), 2)
    return n / (time.time() - t0), xfer_s / max(time.time() - t0, 1e-9)
def bench(results, meta):
    if not SMOKE: torch.cuda.set_per_process_memory_fraction(0.85)
    pack = R / 'pack-auto-16-train-p2'; f = sorted(pack.glob('*validation*.btd'))[0]
    a = time.perf_counter(); raw = np.fromfile(f, dtype=np.uint8).reshape(-1, 32); load_s = time.perf_counter() - a
    pool = raw[:min(len(raw), 4096 if SMOKE else 4_000_000)]
    widths = [512] if SMOKE else [512, 1024, 2048, 4096]; batches = [256] if SMOKE else [4096, 16384, 65536]
    meta.update(file=f.name, rows=len(pool), disk_load_rows_per_s=len(raw) / max(load_s, 1e-9), torch=torch.__version__, gpu='cpu-smoke' if SMOKE else torch.cuda.get_device_name(0),
                hold_band_c=[HOLD_LOW, HOLD_HIGH], reduce_from_c=WARN_C, abort_at_c=ABORT_C)
    def save(): (O / 'results.json').write_text(json.dumps({'meta': meta, 'results': results}, indent=1, default=float))
    deadline = time.time() + 55 * 60
    def measure(h, prec, net, batch, mode, seconds, label, tail):
        tag = f'{h}-{prec}-{batch}-{label}'; cur['tag'] = tag; began = time.time()
        if not SMOKE: torch.cuda.reset_peak_memory_stats()
        rate, hostfrac = run(net, pool, batch, mode, seconds)
        st = stats(tag, began + max(0.0, seconds - tail))
        r = {'h': h, 'prec': prec, 'batch': batch, 'mode': label, 'per_s': rate, 'host_copy_fraction': hostfrac, 'cpu_cores': LAST.get('cpu_cores'), **st}
        if st.get('power_w'): r['per_joule'] = rate / st['power_w']
        if not SMOKE: r['torch_peak_mib'] = torch.cuda.max_memory_allocated() // 2**20
        results.append(r); save(); log(json.dumps(r, default=float)); return r
    # phase 1: short paced screen (end to end); phase 2: 300 s runs of the best configuration per width decide about stability
    for prec in (['fp32'] if SMOKE else ['fp32', 'fp16', 'bf16']):
        for h in widths:
            try:
                net = make_net(h, prec)
                if prec != 'fp32':
                    with torch.inference_mode():
                        x = torch.from_numpy(np.array(pool[:65536])).to(DEV); ref = make_net(h, 'fp32'); dd = (forward(net, x).int() - forward(ref, x).int()).abs().float(); del ref
                    results.append({'h': h, 'prec': prec, 'mode': 'accuracy-vs-fp32', 'batch': len(x), 'max_abs_cp': float(dd.max()), 'mean_abs_cp': float(dd.mean())}); save()
                for batch in batches:
                    if time.time() > deadline: meta['stopped'] = 'deadline'; save(); return pool
                    settle(); measure(h, prec, net, batch, 'e2e-pipe', 0.3 if SMOKE else 10.0, 'screen', 8.0)
                del net
            except HeatAbort: raise
            except Exception as e:
                results.append({'h': h, 'prec': prec, 'error': repr(e)[:300]}); save()
            if not SMOKE: torch.cuda.empty_cache()
    for h in ([] if SMOKE else widths):
        c = [r for r in results if r.get('h') == h and r.get('mode') == 'screen' and r.get('per_joule')]
        if not c or time.time() > deadline - 330: continue
        b = max(c, key=lambda r: r['per_joule'])
        if h == 512 and not SMOKE:
            cur['tag'] = 'pause'; r = {'h': h, 'mode': 'sustained-300s', **hold(make_net(h, b['prec']), pool, f'sustained-{h}', b['prec'], b['batch'], strict=False)}
            results.append(r); save(); log(json.dumps(r, default=float))
        else: settle(); measure(h, b['prec'], make_net(h, b['prec']), b['batch'], 'e2e-pipe', 300.0, 'sustained-300s', 120.0)
        if not SMOKE: torch.cuda.empty_cache()
    return pool
def report(results, meta):
    md = ['# GPU teacher throughput test (temperature governed)', '', f"{meta['start']}, {meta['gpu']}, torch {meta['torch']}. H512 = champion a16c0; wider nets = random weights (throughput only).",
          f"Software pacing holds {meta['hold_band_c'][0]:.0f}-{meta['hold_band_c'][1]:.0f} C, hard cut from {meta['reduce_from_c']:.0f} C, abort at {meta['abort_at_c']:.0f} C. No driver setting changed. Hotspot: not exposed by nvidia-smi.",
          f"Ended: {meta.get('stopped', 'complete')}. Rates are end to end and already include the pacing pauses. 'sustained' statistics = last 120 s of 300 s.", '',
          '| H | precision | batch | run | positions/s | per joule | duty | temp mean/max C | fan mean % | power W | limit W | SM MHz | VRAM MiB |', '|---:|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    for r in results:
        if 'per_s' in r: md.append(f"| {r['h']} | {r['prec']} | {r['batch']} | {r['mode']} | {r['per_s']:,.0f} | {r.get('per_joule', 0):,.0f} | {r.get('duty_mean','-')} | {r.get('temp_mean','-')}/{r.get('temp_max','-')} | {r.get('fan_mean','-')} | {r.get('power_w','-')} | {r.get('power_limit_w','-')} | {r.get('sm_mhz','-')} | {r.get('vram_mib','-')} |")
        elif r.get('mode') == 'accuracy-vs-fp32': md.append(f"| {r['h']} | {r['prec']} | {r['batch']} | accuracy vs fp32: max {r['max_abs_cp']:.0f} cp, mean {r['mean_abs_cp']:.2f} cp | | | | | | | | | |")
        else: md.append(f"| {r['h']} | {r['prec']} | - | ERROR {r['error'][:80]} | | | | | | | | | |")
    md += ['', '## Projection from the sustained rate (extrapolated, labelling only)', '', '| H | sustained /s | 1e8 | 1e9 | 1e10 |', '|---:|---:|---:|---:|---:|']
    for r in results:
        if r.get('mode') == 'sustained-300s': md.append(f"| {r['h']} | {r['per_s']:,.0f} | {1e8/r['per_s']/3600:.2f} h | {1e9/r['per_s']/3600:.1f} h | {1e10/r['per_s']/3600:.1f} h |")
    md += ['', '## Terms', '', '- Evaluation: one static network score of one position (measured here). Not a search label and not a new position.',
           '- Accepted training position: generated, filtered, deduplicated, with a label of proven quality. The 30,000-35,000 goal refers to these.',
           '- CPU selfplay today: about 3,258 accepted positions/s at 2,500 nodes.']
    (O / 'REPORT.md').write_text('\n'.join(md), encoding='utf-8')
LIMITS = [100, 110, 120]; START_C = 52.0; HOLD_S = 300.0; LAST_S = 120.0; METHOD = 'hold-v1'
def cool_to_start(max_wait=600, strict=True):
    """same starting point for every endurance run; one bounded wait, never a retry"""
    a = time.time(); cur['tag'] = 'cooldown'
    while GOV.temp > START_C:
        if time.time() - a > max_wait:
            if strict: raise HeatAbort(f'did not cool to {START_C:.0f} C within {max_wait} s (now {GOV.temp:.0f} C)')
            break
        GOV.check(); time.sleep(1.0)
    GOV.duty = 0.5; return time.time() - a
def trend(tag, since):
    a = [(x[0] - since, x[3]) for x in samples if x[1] == tag and x[0] >= since]
    if len(a) < 10: return {}
    t = np.array([x[0] for x in a]); c = np.array([x[1]['temp'] for x in a])
    return dict(last120_temp_mean=round(float(c.mean()), 1), last120_temp_max=float(c.max()), last120_slope_c_per_min=round(float(np.polyfit(t, c, 1)[0] * 60), 2),
                last120_temp_per_20s=[round(float(c[(t >= k) & (t < k + 20)].mean()), 1) for k in range(0, int(LAST_S), 20) if ((t >= k) & (t < k + 20)).any()])
def hold(net, pool, tag, prec, batch, strict=True):
    """one endurance run, the same code for run 2 and for every power limit"""
    waited = cool_to_start(strict=strict); cur['tag'] = tag; began = time.time(); start_c = GOV.temp; limit = samples[-1][3]['power_limit_w']
    rate, _ = run(net, pool, batch, 'e2e-pipe', HOLD_S); st = stats(tag, began + HOLD_S - LAST_S); whole = stats(tag, began); cur['tag'] = 'idle'
    return {'method': METHOD, 'hold_s': HOLD_S, 'limit_w': limit, 'prec': prec, 'batch': batch, 'per_s': rate, 'start_temp_c': start_c, 'cooldown_s': round(waited), **st,
            'temp_max_whole_run': whole['temp_max'], 'per_joule': rate / whole['power_w'], 'per_s_per_watt': rate / whole['power_w'], **trend(tag, began + HOLD_S - LAST_S)}
def comparable_reference(base, limit):
    return bool(base.get('method') == METHOD and base.get('hold_s') == HOLD_S and base.get('start_temp_c', 99) <= START_C and abs(base.get('limit_w', 0) - limit) < 0.5 and 'per_s_per_watt' in base)
def sweep():
    """power-limit comparison: LIMITS ascending, identical workload, start temperature and duration. The reference is the H512 endurance run of
    run 2 when it is methodically identical, otherwise it is measured first at the current limit. The limits are set by
    tools/n7_power_limit_sweep.ps1 (owner, administrator); this side never changes a GPU setting.
    Handshake per run id: current.json (run id, pid; rewritten every second) and, in run-<id>/: done-<name>, done-abort, admin, admin-abort."""
    prev = json.loads((R / 'n7/gpu-teacher/results.json').read_text())['results']
    c = [r for r in prev if r.get('h') == 512 and r.get('mode') == 'sustained-300s']
    if not c: log('run 2 has no finished H512 sustained result: sweep not started'); return 1
    base = c[0]; prec, batch = base['prec'], base['batch']
    runid = time.strftime('%Y%m%d-%H%M%S') + '-' + os.urandom(3).hex(); D = O / f'run-{runid}'; D.mkdir(parents=True)
    pool = np.fromfile(sorted((R / 'pack-auto-16-train-p2').glob('*validation*.btd'))[0], dtype=np.uint8).reshape(-1, 32)[:4_000_000]
    results = []; over = threading.Event(); info = {'run_id': runid, 'pid': os.getpid()}
    def beat():
        while not over.wait(1.0):
            try: (O / 'current.tmp').write_text(json.dumps(info)); os.replace(O / 'current.tmp', O / 'current.json')
            except OSError: pass   # the reader has the file open; next second
    try:
        with Lease(R, 'cpu_tc', owner='claude-gpu-teacher', note='power limit comparison (about 25 min)', max_hold=4500, timeout=8 * 3600):
            if dt.datetime.now().time() >= dt.time(21, 15): log('too late today (night protection), sweep not started'); return 1
            torch.set_num_threads(2); torch.cuda.set_per_process_memory_fraction(0.85); net = make_net(512, prec)
            threading.Thread(target=monitor, daemon=True).start()
            for _ in range(50):
                if samples: break
                time.sleep(0.2)
            original = samples[-1][3]['power_limit_w']; GOV.run_dir = D
            reuse = comparable_reference(base, original); info.update(need_reference=not reuse, original_w=original)
            log(f'run {runid}: limit {original:.0f} W, {prec} batch {batch}, reference ' + ('taken from run 2' if reuse else 'is measured now'))
            if reuse: results.append({'run': 'reference (run 2)', **base})
            threading.Thread(target=beat, daemon=True).start()
            for name, want in ([] if reuse else [('reference', original)]) + [(str(w), w) for w in LIMITS]:
                until = time.time() + 1800
                while not (abs(samples[-1][3]['power_limit_w'] - want) < 0.5 and abs(samples[-1][3]['enforced_limit_w'] - want) < 0.5):
                    if time.time() > until: log(f'limit {want:.0f} W not active after 1800 s, sweep ends'); return 1
                    GOV.check(); time.sleep(1.0)
                r = hold(net, pool, f'sweep-{name}', prec, batch)
                if abs(samples[-1][3]['enforced_limit_w'] - want) >= 0.5: log(f'limit changed during the {name} run, sweep ends'); return 1
                r = {'run': name, **r}; results.append(r); log(json.dumps(r, default=float))
                (D / 'results.json').write_text(json.dumps({'run_id': runid, 'results': results}, indent=1, default=float)); sweep_report(results, D)
                (D / f'done-{name}').write_text('ok')
        return 0
    except HeatAbort as e:
        log(f'ABORTED: {e} (no automatic retry)'); return 1
    finally:
        over.set(); (D / 'done-abort').write_text('end'); stop.set()
        if TEL.get('proc'): TEL['proc'].kill()
def sweep_report(results, D):
    md = ['# Power limit comparison, H512, end to end, temperature governor active', '', f'Each run {HOLD_S:.0f} s from <= {START_C:.0f} C. Temperature/clock/fan columns: last {LAST_S:.0f} s.', '',
          '| limit W | positions/s | per s per W | duty | power W | temp mean/max C (last 120 s) | slope C/min | max whole run | fan % | SM MHz | mem MHz |', '|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    for r in results:
        md.append(f"| {r['limit_w']:.0f}{' (' + r['run'] + ')' if r['run'].startswith('reference') else ''} | {r['per_s']:,.0f} | {r['per_s_per_watt']:,.0f} | {r.get('duty_mean')} | {r.get('power_w')} | {r.get('last120_temp_mean')}/{r.get('last120_temp_max')} | {r.get('last120_slope_c_per_min')} | {r.get('temp_max_whole_run')} | {r.get('fan_mean')} | {r.get('sm_mhz')} | {r.get('mem_mhz')} |")
    stable = [r for r in results if r.get('last120_temp_max', 99) <= 76 and abs(r.get('last120_slope_c_per_min', 9)) <= 1.0]
    best = max(stable, key=lambda r: r['per_s_per_watt']) if stable else None
    md += ['', f"Candidate for a longer endurance run (stable = max <= 76 C and |slope| <= 1 C/min, then best per watt): {best['limit_w']:.0f} W" if best else 'No run met the stability rule (max <= 76 C and |slope| <= 1 C/min).']
    (D / 'REPORT.md').write_text('\n'.join(md), encoding='utf-8')
def sweep_train():
    """power-limit comparison for the real TRAINING (owner 2026-12-22): the trainer runs inside this process (so the administrator script's
    stop/watchdog applies to it unchanged), reference at the current limit, then 100 W. Run: n7_power_limit_sweep.ps1 -targets 100"""
    runid = time.strftime('%Y%m%d-%H%M%S') + '-' + os.urandom(3).hex(); D = O / f'run-{runid}'; D.mkdir(parents=True)
    out = R / 'n7/power-train' / runid; metrics = out / 'metrics.jsonl'; over = threading.Event(); info = {'run_id': runid, 'pid': os.getpid(), 'need_reference': True}
    def beat():
        while not over.wait(1.0):
            try: (O / 'current.tmp').write_text(json.dumps(info)); os.replace(O / 'current.tmp', O / 'current.json')
            except OSError: pass
    def step():
        for l in reversed(metrics.read_text().splitlines()):
            x = json.loads(l)
            if 'step' in x: return x['step']
        return 0
    def idle(seconds):
        end = time.time() + seconds
        while time.time() < end: GOV.check(); time.sleep(1.0)
    lease = Lease(R, 'cpu_tc', owner='claude-power-train', note='training at 200 W and 100 W (about 20 min)', max_hold=3600, timeout=4 * 3600); lease.__enter__()
    threading.Thread(target=monitor, daemon=True).start()
    for _ in range(50):
        if samples: break
        time.sleep(0.2)
    original = samples[-1][3]['power_limit_w']; info['original_w'] = original; GOV.run_dir = D
    threading.Thread(target=beat, daemon=True).start(); log(f'run {runid}: training test, limit {original:.0f} W')
    def control():
        rc = 1; results = []
        try:
            t0 = time.time()
            while not (metrics.exists() and step() >= 500):
                if time.time() - t0 > 600: raise HeatAbort('trainer did not start')
                GOV.check(); time.sleep(2.0)
            for name, want in (('reference', original), ('100', 100)):
                until = time.time() + 900
                while not (abs(samples[-1][3]['power_limit_w'] - want) < 0.5 and abs(samples[-1][3]['enforced_limit_w'] - want) < 0.5):
                    if time.time() > until: raise HeatAbort(f'limit {want:.0f} W not active after 900 s')
                    GOV.check(); time.sleep(1.0)
                cur['tag'] = 'settle'; idle(90); tag = f'train-{name}'; cur['tag'] = tag; s0, a = step(), time.time(); idle(360); s1, b = step(), time.time(); cur['tag'] = 'idle'
                st = stats(tag); rate = (s1 - s0) * 16384 / (b - a)
                r = {'run': name, 'limit_w': want, 'train_positions_per_s': rate, 'steps_per_s': (s1 - s0) / (b - a), 'per_joule': rate / st['power_w'], **st}
                results.append(r); log(json.dumps(r, default=float))
                (D / 'results.json').write_text(json.dumps({'run_id': runid, 'results': results}, indent=1, default=float)); (D / f'done-{name}').write_text('ok')
            rc = 0
        except Exception as e: log(f'ABORTED: {e!r} (no automatic retry)')
        finally:
            over.set(); (D / 'done-abort').write_text('end'); stop.set()
            if TEL.get('proc'): TEL['proc'].kill()
            try: lease.__exit__(None, None, None)
            finally: os._exit(rc)
    threading.Thread(target=control, daemon=True).start()
    sys.argv = ['nnue_train', '--pack', str(R / 'pack-auto-16-train'), '--out', str(out), '--hidden', '512', '--arch', '2', '--bucket-scheme', '1', '--qat', '--epochs', '200', '--batch', '16384', '--lr', '0.0003',
                '--lr-final-ratio', '0.1', '--wdl-lambda', '0.25', '--seed', '6', '--device', 'cuda', '--owner-approved-gpu', '--stream-chunk-rows', '262144', '--init-checkpoint', str(R / 'h512-p16/best.pt')]
    try: nt.main()
    finally: log('trainer ended'); os._exit(1)
def main():
    def go():
        results, meta = [], {'start': time.strftime('%F %T')}
        if not SMOKE:
            threading.Thread(target=monitor, daemon=True).start()
            for _ in range(50):
                if samples: break
                time.sleep(0.2)
        try: bench(results, meta)
        except HeatAbort as e:
            meta['stopped'] = f'ABORTED: {e}'; log(meta['stopped'] + ' (no automatic retry)')
        finally:
            stop.set()
            if TEL.get('proc'): TEL['proc'].kill()
            (O / 'results.json').write_text(json.dumps({'meta': meta, 'results': results}, indent=1, default=float))
            if 'torch' in meta: report(results, meta)
    if SMOKE: torch.set_num_threads(1); go(); log('smoke done'); return 0
    limit = dt.datetime.now().replace(hour=21, minute=15, second=0)
    # A gpu_train ticket is kept in the FIFO queue so that it sits ahead of the later v3 training request. If it is granted before v2 is
    # completely tested it is released at once and queued again (behind the v2 stage the orchestrator is then already waiting for).
    # Running tests are never touched: the lease manager only grants when nothing conflicting runs.
    log('queueing for gpu_train; runs only after Gen16 v2 is completely tested')
    while True:
        left = (limit - dt.datetime.now()).total_seconds()
        if left < 60: log('approval window of today expired, not run'); return 1
        try:
            with Lease(R, 'cpu_tc', owner='claude-gpu-teacher', note='isolated GPU teacher throughput test (owner: max 1 h)', max_hold=3600, timeout=left):
                if v2_done():
                    log('lease granted, Gen16 v2 complete: benchmark starts'); torch.set_num_threads(2); go(); break
                log('lease granted but Gen16 v2 not complete: releasing')
        except TimeoutError: log('approval window of today expired, not run'); return 1
        time.sleep(5)
    log('done'); return 0
if __name__ == '__main__': sys.exit(sweep_train() if SWEEP and '--train' in sys.argv else sweep() if SWEEP else main())
