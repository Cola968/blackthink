#!/usr/bin/env python3
"""First controlled long overlap of the 24 h pilot (owner order 2026-12-19, items 3-5). Uses REAL leases under the pilot policy (gpu_train + selfplay 8 workers; no cpu_tc).
 A  training alone: production command, seed 6, --stop-after-steps N (default 3000 = ~1 epoch incl. a validation) -> metrics A
 B  same training (same seed/pack/args) + 8-worker selfplay (nodes 2500, teacher A11W, throwaway dir) for the full run (--long-steps, default 18000 ~ 10 min) -> metrics B;
    hardware sampler every 5 s (GPU temp, power, SM clock, free RAM, CPU) over B.
 C  training quality under load: first N steps of B vs A (train_loss per logged step, val_loss at the epoch end): max abs / relative difference, number of differing steps.
 D  selfplay data under load (same seed/index/config): 200 games idle (2 workers) vs while training runs: order-normalised checksums (sorted game rows, multiset of position records) + per-file hashes.
Result: gen2-run/overlap-pilot/pilot-check.json / .md.  Never kills anything it did not start."""
import argparse, hashlib, json, os, shutil, statistics, subprocess, sys, threading, time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import n6_leases as nl
from n6_overlap_guard import free_ram_gb, gpu
from n6_interference_bench import BELOW, NEWGRP, NOWIN


def train_cmd(py, script, pack, out, steps):
    return [py, '-u', script, '--pack', str(pack), '--out', str(out), '--hidden', '512', '--arch', '2', '--bucket-scheme', '1', '--qat', '--epochs', '20', '--batch', '16384', '--lr', '0.0002',
            '--lr-final-ratio', '0.1', '--wdl-lambda', '0.0', '--save-best', '--seed', '6', '--device', 'cuda', '--owner-approved-gpu', '--stream-chunk-rows', '262144', '--stop-after-steps', str(steps)]


def metrics(out):
    r = [json.loads(x) for x in (Path(out) / 'metrics.jsonl').read_text().splitlines() if x.strip()]
    return {x['step']: x['train_loss'] for x in r if 'train_loss' in x}, {x['step']: x['val_loss'] for x in r if 'val_loss' in x}


def norm_sum(d):
    rows = []; recs = hashlib.sha256(); n = 0; per = {}
    for w in sorted(Path(d).glob('worker-*')):
        for b in sorted(w.iterdir()):
            if (b / 'games.tsv').exists():
                rows += (b / 'games.tsv').read_text().splitlines()
                for nme in ('train.btd', 'validation.btd'):
                    f = b / nme
                    if f.exists(): per[str(f.relative_to(d))] = hashlib.sha256(f.read_bytes()).hexdigest()[:12]
    allrec = []
    for w in sorted(Path(d).glob('worker-*')):
        for b in sorted(w.iterdir()):
            for nme in ('train.btd', 'validation.btd'):
                f = b / nme
                if f.exists():
                    data = f.read_bytes(); allrec += [data[i:i + 32] for i in range(0, len(data), 32)]
    allrec.sort(); [recs.update(x) for x in allrec]
    return {'games': len(rows), 'game_rows_sha': hashlib.sha256('\n'.join(sorted(rows)).encode()).hexdigest()[:16], 'positions': len(allrec), 'positions_multiset_sha': recs.hexdigest()[:16]}, per


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--root', required=True); ap.add_argument('--w', required=True); ap.add_argument('--python', default=sys.executable); ap.add_argument('--net', required=True)
    ap.add_argument('--pack', required=True); ap.add_argument('--train-script', required=True); ap.add_argument('--alone-steps', type=int, default=3000); ap.add_argument('--long-steps', type=int, default=18000)
    ap.add_argument('--wait-lease', type=int, default=0); a = ap.parse_args()
    R = Path(a.root); W = Path(a.w); P = R / 'overlap-pilot'; P.mkdir(exist_ok=True); T = P / 'check'; shutil.rmtree(T, ignore_errors=True); T.mkdir(); res = {'start': time.strftime('%F %T')}
    sup = str(W / 'bt-nr/tools/n6_native_supervisor.py'); eng = str(W / 'gen2-native/build/bt_selfplay.exe')
    def sp(tag, workers, games):
        d = T / f'sp-{tag}'; cmd = [a.python, '-u', sup, '--engine', eng, '--eval-file', a.net, '--out', str(d), '--workers', str(workers), '--games', str(games), '--nodes', '2500', '--fast-nodes', '2500', '--sample-every', '1', '--block-games', '20', '--seed', '12']
        return subprocess.Popen(cmd, stdout=open(T / f'sp-{tag}.log', 'wb'), stderr=subprocess.STDOUT, creationflags=BELOW | NEWGRP | NOWIN), d
    def kill(p):
        if p is not None and p.poll() is None: subprocess.run(['taskkill', '/T', '/F', '/PID', str(p.pid)], capture_output=True); p.wait(30)
    def run_train(tag, steps, with_sp=False):
        out = T / tag; p = subprocess.Popen(train_cmd(a.python, a.train_script, a.pack, out, steps), stdout=open(T / f'{tag}.log', 'wb'), stderr=subprocess.STDOUT, creationflags=BELOW | NEWGRP | NOWIN)
        s = None; samples = []; t0 = time.time()
        if with_sp: s, d = sp('overlap', 8, 20000)
        while p.poll() is None:
            t, w, c, u = gpu(); samples.append({'t': time.time() - t0, 'temp': t, 'power': w, 'sm': c, 'gpu_util': u, 'free_ram': round(free_ram_gb(), 1)}); time.sleep(5)
        kill(s); return out, samples
    with nl.Lease(R, 'gpu_train', owner='pilot_check', note='pilot check: training', max_hold=3600, timeout=(a.wait_lease or 30)):
        print('gpu_train lease granted', time.strftime('%H:%M:%S'), flush=True)
        # A: training alone
        outA, smpA = run_train('train-alone', a.alone_steps); res['A_alone_seconds'] = round(smpA[-1]['t']) if smpA else None
        # B: same training + 8-worker selfplay (selfplay lease needs the pilot policy; refusal = policy not active -> abort cleanly)
        sl = nl.acquire(R, 'selfplay', units=8, owner='pilot_check', note='pilot check: selfplay 8 workers', timeout=60)
        if sl is None: res['error'] = 'selfplay lease not granted under the pilot policy (policy inactive?)'; (P / 'pilot-check.json').write_text(json.dumps(res, indent=1)); print(res['error']); return 3
        try:
            hb_stop = threading.Event(); threading.Thread(target=lambda: [nl.heartbeat(R, 'selfplay') for _ in iter(lambda: not hb_stop.wait(20), False)], daemon=True).start()
            t0 = time.time(); outB, smpB = run_train('train-overlap', a.long_steps, with_sp=True); res['B_overlap_seconds'] = round(time.time() - t0)
            hb_stop.set()
        finally: nl.release(R, 'selfplay')
    ta, va = metrics(outA); tb, vb = metrics(outB)
    common = sorted(set(ta) & set(tb)); diffs = [abs(ta[k] - tb[k]) for k in common]; rel = [abs(ta[k] - tb[k]) / max(abs(ta[k]), 1e-12) for k in common]
    res['C_training_quality'] = {'common_logged_steps': len(common), 'identical_train_loss_steps': sum(1 for x in diffs if x == 0), 'max_abs_diff': max(diffs, default=None), 'max_rel_diff': max(rel, default=None),
                                 'val_loss_alone': va, 'val_loss_overlap_same_steps': {k: vb.get(k) for k in va}, 'nonfinite_in_overlap': any(v != v for v in tb.values()),
                                 'loss_last_overlap': tb[max(tb)] if tb else None, 'loss_median_last50_overlap': statistics.median([tb[k] for k in sorted(tb)[-50:]]) if tb else None}
    def sm(x): return {'temp_max': max(v['temp'] for v in x), 'power_max_w': max(v['power'] for v in x), 'sm_clock_min_busy': min((v['sm'] for v in x if v['gpu_util'] > 50), default=None), 'free_ram_min_gb': min(v['free_ram'] for v in x),
                       'temp_first_vs_last_minute': [round(statistics.mean(v['temp'] for v in x[:12]), 1), round(statistics.mean(v['temp'] for v in x[-12:]), 1)]}
    res['B_hardware_overlap'] = sm(smpB); res['A_hardware_alone'] = sm(smpA)
    # steps/s from the logs
    def sps(out):
        r = [json.loads(x) for x in (Path(out) / 'metrics.jsonl').read_text().splitlines() if '"train_loss"' in x]; r = r[2:]
        return round((r[-1]['step'] - r[0]['step']) / (r[-1]['elapsed_s'] - r[0]['elapsed_s']), 3) if len(r) > 3 else None
    res['steps_per_s'] = {'alone': sps(outA), 'overlap_8_workers': sps(outB)}
    # D: selfplay data identity idle vs under training load (same seed, indices, config; 2 workers, 200 games)
    ids = {}
    for tag, load in (('idle', False), ('load', True)):
        tp = None
        with nl.Lease(R, 'gpu_train', owner='pilot_check', note='pilot check: selfplay identity', max_hold=1200, timeout=120) if load else nl.Lease(R, 'export', owner='pilot_check', note='pilot check idle selfplay', max_hold=1200, timeout=120):
            if load: tp = subprocess.Popen(train_cmd(a.python, a.train_script, a.pack, T / 'train-ident', 10 ** 6), stdout=open(T / 'train-ident.log', 'wb'), stderr=subprocess.STDOUT, creationflags=BELOW | NEWGRP | NOWIN); time.sleep(40)
            s, d = sp('ident-' + tag, 2, 200); t0 = time.time()
            while s.poll() is None and time.time() - t0 < 300: time.sleep(2)
            kill(s); kill(tp); ids[tag] = norm_sum(d)
    res['D_selfplay_identity'] = {'idle': ids['idle'][0], 'load': ids['load'][0], 'normalized_checksums_equal': ids['idle'][0] == ids['load'][0], 'per_file_hashes_equal': ids['idle'][1] == ids['load'][1], 'seed': 12, 'games': 200, 'workers': 2}
    res['end'] = time.strftime('%F %T'); (P / 'pilot-check.json').write_text(json.dumps(res, indent=1)); print(json.dumps(res, indent=1)[:3000])
    return 0


if __name__ == '__main__': sys.exit(main())
