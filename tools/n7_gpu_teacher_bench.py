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
SMOKE = '--smoke' in sys.argv; O = R / 'n7' / ('gpu-teacher-smoke' if SMOKE else 'gpu-teacher'); O.mkdir(parents=True, exist_ok=True)
DEV = torch.device('cpu' if SMOKE else 'cuda'); NOWIN = 0x08000000; SCALE = 400
def log(m):
    with open(O / 'run.log', 'a', encoding='utf-8') as f: f.write(time.strftime('%F %T ') + m + '\n')
def v2_done():
    """True once Gen16 v2 is completely tested: rejected, or promoted AND its long confirmation has exited."""
    s = (R / 'auto/auto.log').read_text(encoding='utf-8', errors='replace')
    if re.search(r'gen 16: (REJECTED) h512-a16v2', s): return True
    return bool(re.search(r'gen 16: PROMOTED[^\n]*h512-a16v2', s)) and 'long-confirm-h512-a16v2 exit' in s
# ---- GPU telemetry
samples, stop = [], threading.Event(); cur = {'tag': ''}
FIELDS = 'utilization.gpu,memory.used,temperature.gpu,fan.speed,power.draw,clocks.sm'
def monitor():
    while not stop.wait(1.0):
        try:
            v = subprocess.run(['nvidia-smi', f'--query-gpu={FIELDS}', '--format=csv,noheader,nounits'], capture_output=True, text=True, creationflags=NOWIN, timeout=10).stdout.strip().split(', ')
            samples.append([cur['tag']] + [float(x) for x in v])
        except Exception: pass
def stats(tag):
    a = [s[1:] for s in samples if s[0] == tag]
    if not a: return {}
    a = np.array(a); return dict(util=round(a[:, 0].mean(), 1), vram_mib=int(a[:, 1].max()), temp_max=a[:, 2].max(), fan_max=a[:, 3].max(), power_w=round(a[:, 4].mean(), 1), sm_mhz=int(a[:, 5].mean()))
def too_hot(): return bool(samples) and samples[-1][3] >= 83
def cool(limit=65, max_wait=120):
    """idle until the GPU is below `limit` C, so one measurement does not inherit the heat of the previous one; returns seconds waited"""
    a = time.time(); cur['tag'] = 'cooldown'; time.sleep(0 if SMOKE else 1.2)
    while not SMOKE and samples and samples[-1][3] >= limit and time.time() - a < max_wait: time.sleep(1.0)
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
            if t0 is not None and n and too_hot(): LAST['heat_stop_after_s'] = round(now - t0, 1); break   # keep the partial rate, stop loading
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
            if not mode.startswith('e2e') and k % 16 == 0 and not SMOKE: torch.cuda.synchronize()
        if not SMOKE: torch.cuda.synchronize()
    LAST['cpu_cores'] = round((time.process_time() - cpu0) / max(time.time() - wall0, 1e-9), 2)
    return n / (time.time() - t0), xfer_s / max(time.time() - t0, 1e-9)
def bench():
    if not SMOKE: torch.cuda.set_per_process_memory_fraction(0.85)
    pack = R / 'pack-auto-16-train-p2'; f = sorted(pack.glob('*validation*.btd'))[0]
    a = time.perf_counter(); raw = np.fromfile(f, dtype=np.uint8).reshape(-1, 32); load_s = time.perf_counter() - a
    pool = raw[:min(len(raw), 4096 if SMOKE else 4_000_000)]
    widths = [512] if SMOKE else [512, 1024, 2048, 4096]; batches = [256] if SMOKE else [1024, 4096, 16384, 65536]
    secs = 0.3 if SMOKE else 5.0; results = []; meta = {'start': time.strftime('%F %T'), 'file': f.name, 'rows': len(pool), 'disk_load_rows_per_s': len(raw) / max(load_s, 1e-9), 'torch': torch.__version__,
                                                      'gpu': 'cpu-smoke' if SMOKE else torch.cuda.get_device_name(0)}
    def save(): (O / 'results.json').write_text(json.dumps({'meta': meta, 'results': results}, indent=1, default=float))
    deadline = time.time() + 50 * 60
    for prec in (['fp32'] if SMOKE else ['fp32', 'fp16', 'bf16']):   # every width in fp32 first: a truncated run still covers all net sizes
        for h in widths:
            try: net = make_net(h, prec)
            except Exception as e: results.append({'h': h, 'prec': prec, 'error': repr(e)[:300]}); save(); continue
            if prec != 'fp32':
                try:
                    with torch.inference_mode():
                        x = torch.from_numpy(np.array(pool[:4096])).to(DEV); ref = make_net(h, 'fp32'); dd = (forward(net, x).int() - forward(ref, x).int()).abs().float(); del ref
                    results.append({'h': h, 'prec': prec, 'mode': 'accuracy-vs-fp32', 'batch': len(x), 'per_s_na': None, 'max_abs_cp': float(dd.max()), 'mean_abs_cp': float(dd.mean())})
                except Exception as e: results.append({'h': h, 'prec': prec, 'mode': 'accuracy-vs-fp32', 'error': repr(e)[:300]})
                save()
            for batch in batches:
                for mode in ('forward', 'decode', 'e2e', 'e2e-pipe'):
                    if time.time() > deadline: meta['stopped'] = 'deadline'; save(); return results, meta, pool
                    waited = cool()
                    if too_hot(): meta['stopped'] = 'temperature (no cooldown)'; save(); return results, meta, pool
                    tag = f'{h}-{prec}-{batch}-{mode}'; cur['tag'] = tag; LAST.pop('heat_stop_after_s', None)
                    try:
                        if not SMOKE: torch.cuda.reset_peak_memory_stats()
                        rate, hostfrac = run(net, pool, batch, mode, secs)
                        r = {'h': h, 'prec': prec, 'batch': batch, 'mode': mode, 'per_s': rate, 'host_copy_fraction': hostfrac, 'cpu_cores': LAST.get('cpu_cores'), **stats(tag), 'cooldown_s': round(waited, 1), 'heat_stop_after_s': LAST.get('heat_stop_after_s')}
                        if not SMOKE: r['torch_peak_mib'] = torch.cuda.max_memory_allocated() // 2**20
                    except Exception as e:
                        r = {'h': h, 'prec': prec, 'batch': batch, 'mode': mode, 'error': repr(e)[:300]}
                        if not SMOKE: torch.cuda.empty_cache()
                    results.append(r); save(); log(json.dumps(r, default=float))
            del net
            if not SMOKE: torch.cuda.empty_cache()
    # sustained end-to-end runs for thermals/power: best e2e config of H512 and H2048
    for h in ([] if SMOKE else [512, 2048]):
        c = [r for r in results if r.get('h') == h and r.get('mode') in ('e2e', 'e2e-pipe') and 'per_s' in r]
        if not c or time.time() > deadline: continue
        cool(60, 240); LAST.pop('heat_stop_after_s', None)
        b = max(c, key=lambda r: r['per_s']); tag = f'sustained-{h}'; cur['tag'] = tag
        try:
            rate, hostfrac = run(make_net(h, b['prec']), pool, b['batch'], b['mode'], 180.0)
            results.append({'h': h, 'prec': b['prec'], 'batch': b['batch'], 'mode': 'sustained-e2e-180s', 'per_s': rate, 'host_copy_fraction': hostfrac, 'cpu_cores': LAST.get('cpu_cores'), **stats(tag), 'heat_stop_after_s': LAST.get('heat_stop_after_s')})
        except Exception as e: results.append({'h': h, 'mode': 'sustained-e2e-180s', 'error': repr(e)[:300]})
        save()
    return results, meta, pool
def report(results, meta):
    md = ['# GPU teacher throughput test', '', f"{meta['start']}, {meta['gpu']}, torch {meta['torch']}. H512 = champion a16c0; H1024-H4096 = random weights (throughput only, no quality statement).",
          'Positions: validation shard of the Gen16 pack (read only). Single process, no torch.compile, no custom kernels.', '',
          '| H | precision | batch | mode | positions/s | util % | VRAM MiB | temp max C | fan max % | power W | host copy share |', '|---:|---|---:|---|---:|---:|---:|---:|---:|---:|---:|']
    for r in results:
        if 'per_s' in r: md.append(f"| {r['h']} | {r['prec']} | {r['batch']} | {r['mode']} | {r['per_s']:,.0f} | {r.get('util','-')} | {r.get('vram_mib','-')} | {r.get('temp_max','-')} | {r.get('fan_max','-')} | {r.get('power_w','-')} | {r['host_copy_fraction']:.2f} |")
        elif r.get('mode') == 'accuracy-vs-fp32' and 'error' not in r: md.append(f"| {r['h']} | {r['prec']} | {r['batch']} | accuracy vs fp32: max {r['max_abs_cp']:.0f} cp, mean {r['mean_abs_cp']:.2f} cp | | | | | | | |")
        else: md.append(f"| {r['h']} | {r['prec']} | {r.get('batch','-')} | {r.get('mode','-')} | ERROR {r['error'][:80]} | | | | | | |")
    md += ['', '## Projection from the best end-to-end rate per width (labelling only, extrapolated, not measured)', '', '| H | best e2e /s | 1e8 | 1e9 | 1e10 |', '|---:|---:|---:|---:|---:|']
    for h in sorted({r['h'] for r in results}):
        c = [r['per_s'] for r in results if r['h'] == h and r.get('mode') in ('e2e', 'e2e-pipe', 'sustained-e2e-180s') and 'per_s' in r]
        if c:
            s = [r for r in results if r['h'] == h and r.get('mode') == 'sustained-e2e-180s']; best = s[0]['per_s'] if s and 'per_s' in s[0] else max(c)
            md.append(f"| {h} | {best:,.0f} | {1e8/best/3600:.2f} h | {1e9/best/3600:.1f} h | {1e10/best/3600:.1f} h |")
    md += ['', '## DRAM-only reference (arithmetic, NOT an upper bound: H512/H1024 fit in the GPU L2 cache)', '', 'Reading up to 64 active feature rows per position from a 504 GB/s memory (nominal RTX 4070), ignoring cache and all other work:', '', '| H | fp32 /s | 16 bit /s |', '|---:|---:|---:|']
    md += [f"| {h} | {504e9/(64*h*4):,.0f} | {504e9/(64*h*2):,.0f} |" for h in (512, 1024, 2048, 4096)]
    md += ['', '## Terms', '', '- Evaluation: one static network score of one position (measured here).', '- Generated position: a position produced by play or search (not measured here).', '- Accepted training position: generated, filtered and deduplicated, with a label of proven quality. - Selfplay game: a complete game (about 63 accepted positions today). The 30,000-35,000 goal refers to ACCEPTED positions, not evaluations.']
    md += ['', '## Comparison with CPU data generation', '', '- Today (measured): about 3,258 accepted positions/s from selfplay at 2,500 nodes (search produces position AND label). 1e9 = 85 h, 1e10 = 852 h.',
           '- The GPU rates above only RE-LABEL existing positions with a static evaluation; they do not generate positions and are not search labels.',
           f"- Disk read of the pack: {meta['disk_load_rows_per_s']:,.0f} rows/s (may be served from the OS cache)."]
    (O / 'REPORT.md').write_text('\n'.join(md), encoding='utf-8')
def main():
    def go():
        th = threading.Thread(target=monitor, daemon=True)
        if not SMOKE: th.start()
        try: results, meta, _ = bench(); report(results, meta)
        finally: stop.set()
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
if __name__ == '__main__': sys.exit(main())
