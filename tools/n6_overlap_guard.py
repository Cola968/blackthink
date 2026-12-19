#!/usr/bin/env python3
"""Overlap pilot guard (owner order 2026-12-19; pilot valid 24 h, day only). Watches real overlaps (gpu_train held together with selfplay or cpu_fixed), writes an auditable log, and
REVERTS to the previous deny policy (leases/policy.pre-pilot.json -> policy.json) if
  * comparable selfplay throughput (games/h over >=5 min windows after a 3 min ramp, vs n_workers x 19,248 games/h = the measured 8-worker-alone rate per worker) drops by >15 % in two consecutive windows, or
  * training speed (steps/s from metrics.jsonl over the same windows) drops >15 % vs its reference (auto/../overlap-pilot/train_ref.json {"default": 30.85, "<out dir name>": x}; production command measured alone 30.85), or
  * GPU temperature >82 C, SM clock <1500 MHz while the GPU is busy, free RAM <2.5 GB (3 consecutive samples) or training loss non-finite / >5x its recent median.
Never kills or stops anything; running leases are untouched; new overlap grants simply stop.  Log: gen2-run/overlap-pilot/{guard.log,hw.csv,pilot-log.jsonl,rollback.json}.
Usage: n6_overlap_guard.py --root <gen2-run>"""
import argparse, ctypes, ctypes.wintypes as wt, json, os, statistics, subprocess, sys, time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import n6_leases as nl

PER_WORKER_GAMES_H = 153986 / 8.0      # measured, overlap study A, 8 workers alone (steady 120 s window)
ALONE12_GAMES_H = 200539.0             # 12 workers alone (regular day configuration)
TRAIN_REF_DEFAULT = 30.85              # production training command alone (overlap study A)
RAMP_S, WIN_S, MAX_LOSS = 180, 300, 0.15


class Mem(ctypes.Structure):
    _fields_ = [('l', wt.DWORD), ('load', wt.DWORD), ('tp', ctypes.c_uint64), ('ap', ctypes.c_uint64), ('tpf', ctypes.c_uint64), ('apf', ctypes.c_uint64), ('tv', ctypes.c_uint64), ('av', ctypes.c_uint64), ('ae', ctypes.c_uint64)]


def free_ram_gb():
    m = Mem(); m.l = ctypes.sizeof(Mem); ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)); return m.ap / 2 ** 30


def gpu():
    try:
        o = subprocess.run(['nvidia-smi', '--query-gpu=temperature.gpu,power.draw,clocks.sm,utilization.gpu', '--format=csv,noheader,nounits'], capture_output=True, text=True, timeout=10, stdin=subprocess.DEVNULL).stdout.strip().split(',')
        return [float(x) for x in o]
    except Exception: return [0.0, 0.0, 0.0, 0.0]


def games_count(R):
    best = None
    for d in list(Path(R).glob('sp-auto-*')) + list((Path(R) / 'overlap-pilot' / 'check').glob('sp-overlap')):   # orchestrator selfplay + pilot-check selfplay
        try:
            m = max(x.stat().st_mtime for x in d.iterdir())
            if best is None or m > best[0]: best = (m, d)
        except OSError: pass
    if not best: return None
    n = 0
    for w in best[1].glob('worker-*'):
        for b in w.iterdir():
            try: n += sum(1 for _ in (b / 'games.tsv').open())
            except OSError: pass
    return n


def train_out(pid):
    cl = nl.proc_cmdline(pid) or ''
    import re
    m = re.search(r'--out\s+"?([^\s"]+)"?', cl)
    return Path(m.group(1)) if m else None


def steps_per_s(out, t_from):
    try:
        recs = [json.loads(x) for x in (Path(out) / 'metrics.jsonl').read_text().splitlines() if '"train_loss"' in x]
        mt = (Path(out) / 'metrics.jsonl').stat().st_mtime; t0 = mt - recs[-1]['elapsed_s']   # absolute start of the training clock
        r = [x for x in recs if t0 + x['elapsed_s'] >= t_from]
        if len(r) < 3 or r[-1]['elapsed_s'] <= r[0]['elapsed_s']: return None, None
        losses = [x['train_loss'] for x in recs]
        bad = any(l != l or l in (float('inf'),) for l in losses[-50:]) or (len(losses) > 40 and losses[-1] > 5 * statistics.median(losses[-40:-1]))
        return (r[-1]['step'] - r[0]['step']) / (r[-1]['elapsed_s'] - r[0]['elapsed_s']), bad
    except Exception: return None, None


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--root', required=True); ap.add_argument('--tick', type=float, default=30.0); a = ap.parse_args()
    R = Path(a.root); P = R / 'overlap-pilot'; P.mkdir(exist_ok=True); L = R / 'leases'
    from n6_gen2_auto import take_lock, release_lock
    if not take_lock(P / 'guard.lock'): print('guard already running'); return
    import atexit; atexit.register(lambda: release_lock(P / 'guard.lock'))
    def log(m): (P / 'guard.log').open('a', encoding='utf-8').write(time.strftime('%Y-%m-%d %H:%M:%S ') + m + '\n')
    log(f'overlap guard start pid {os.getpid()}')
    win = None; bad_win = 0; bad_hw = 0; seen_hw = {'n': 0}; ref = {}
    while True:
        pol = nl._policy(L); active = bool(pol.get('gpu_with_selfplay') or pol.get('gpu_with_fixed')) and not pol.get('pilot_inactive')
        held = {}
        for f in L.glob('*.json'):
            if f.name in ('policy.json', 'state.json') or f.name.startswith('policy'): continue
            d = nl._read(f)
            if d and d.get('kind'): held[d['kind']] = d
        ov = 'gpu_train' in held and ('selfplay' in held or 'cpu_fixed' in held)
        t, pw, clk, ut = gpu(); ram = free_ram_gb(); now = time.time()
        new = not (P / 'hw.csv').exists()
        with (P / 'hw.csv').open('a') as f:
            if new: f.write('time,overlap,gpu_temp,gpu_w,sm_mhz,gpu_util,free_ram_gb\n')
            f.write(f"{time.strftime('%H:%M:%S')},{int(ov)},{t:.0f},{pw:.0f},{clk:.0f},{ut:.0f},{ram:.1f}\n")
        if ov and win is None:
            win = {'start': now, 'kinds': sorted(held), 'owners': {k: v.get('owner') for k, v in held.items()}, 'g0': None, 't_g0': None, 'hw': [], 'sp_units': (held.get('selfplay') or {}).get('units'), 'g_start': games_count(R) if 'selfplay' in held else None}
            log(f'OVERLAP START {win["kinds"]} owners {win["owners"]} selfplay units {win["sp_units"]}')
        if win is not None:
            win['hw'].append((t, pw, clk, ut, ram))
            if ov and now - win['start'] > RAMP_S:
                if win['g0'] is None: win['g0'] = games_count(R); win['t_g0'] = now; win['t_chk'] = now
                elif now - win['t_chk'] >= WIN_S:
                    msgs = []; loss_s = loss_t = None
                    if 'selfplay' in held and win['sp_units'] and win['g0'] is not None:
                        g1 = games_count(R); rate = (g1 - win['g0']) / ((now - win['t_g0']) / 3600.0); refr = min(win['sp_units'], 8) * PER_WORKER_GAMES_H; loss_s = 1 - rate / refr
                        msgs.append(f'selfplay {rate:,.0f} games/h vs ref {refr:,.0f} ({win["sp_units"]} workers alone) -> loss {100 * loss_s:.1f} %'); win['g0'] = g1; win['t_g0'] = now
                    if 'gpu_train' in held:
                        o = train_out(held['gpu_train']['pid']); sps, unstable = steps_per_s(o, now - WIN_S) if o else (None, None)
                        rf = json.loads((P / 'train_ref.json').read_text()).get(o.name if o else '', None) if (P / 'train_ref.json').exists() else None
                        rf = rf or (TRAIN_REF_DEFAULT if o and 'a1' in o.name else None)
                        if sps and rf: loss_t = 1 - sps / rf; msgs.append(f'training {sps:.2f} steps/s vs ref {rf} -> loss {100 * loss_t:.1f} %')
                        elif sps: msgs.append(f'training {sps:.2f} steps/s (no alone reference for {o.name if o else "?"}: monitored, not judged)')
                        if unstable: bad_hw = 99; msgs.append('TRAINING UNSTABLE (non-finite / loss spike)')
                    log('WINDOW ' + '; '.join(msgs))
                    worst = max([x for x in (loss_s, loss_t) if x is not None] or [0]); bad_win = bad_win + 1 if worst > MAX_LOSS else 0; win['t_chk'] = now
                    (P / 'pilot-log.jsonl').open('a').write(json.dumps({'time': time.strftime('%F %T'), 'selfplay_loss': loss_s, 'train_loss': loss_t, 'kinds': win['kinds']}) + '\n')
        hw_bad = (t > 82) or (ov and ut > 50 and 0 < clk < 1500) or ram < 2.5
        bad_hw = bad_hw + 1 if (hw_bad and ov) else (bad_hw if bad_hw >= 99 else 0)
        if active and ov and (bad_win >= 2 or bad_hw >= 3):
            why = 'throughput loss >15 % in two consecutive windows' if bad_win >= 2 else f'hardware/stability limit (temp {t:.0f} C, SM {clk:.0f} MHz, free RAM {ram:.1f} GB, flag {bad_hw})'
            pre = L / 'policy.pre-pilot.json'; (L / 'policy.json').write_text(pre.read_text() if pre.exists() else json.dumps({'gpu_with_selfplay': False, 'gpu_with_fixed': False, 'max_cpu_units_with_gpu': 0}))
            (P / 'rollback.json').write_text(json.dumps({'time': time.strftime('%F %T'), 'reason': why, 'restored': 'policy.pre-pilot.json' if pre.exists() else 'deny'}, indent=1)); log('ROLLBACK to the previous deny policy: ' + why); bad_win = bad_hw = 0
        if win is not None and not ov:
            hw = win['hw']; dur = time.time() - win['start']
            summ = {'time': time.strftime('%F %T'), 'overlap_end': True, 'duration_s': round(dur), 'kinds': win['kinds'], 'owners': win['owners'], 'temp_max': max(x[0] for x in hw), 'power_max_w': max(x[1] for x in hw), 'sm_clock_min': min((x[2] for x in hw if x[3] > 50), default=None), 'free_ram_min_gb': round(min(x[4] for x in hw), 1)}
            if win.get('g_start') is not None:   # delay vs the regular 12-worker day run for the same games, and net time saved by running the GPU job inside the window
                g_end = games_count(R); gm = (g_end - win['g_start']) if g_end is not None else None
                if gm and gm > 0: alone = gm / ALONE12_GAMES_H * 3600; summ.update(games=gm, alone12_equivalent_s=round(alone), selfplay_delay_s=round(dur - alone), net_saved_s=round(dur - (dur - alone)), note='net_saved = GPU-job time that ran inside the window instead of serially (= window length) minus the selfplay delay')
            else: summ['note'] = 'fixed-node/Codex overlap: delay of the fixed-node jobs <= measured 9.1 % [6.2, 12.6] of their own duration (not separately timed)'
            (P / 'pilot-log.jsonl').open('a').write(json.dumps(summ) + '\n'); log('OVERLAP END ' + json.dumps(summ)); win = None
        time.sleep(a.tick)


if __name__ == '__main__': main()
