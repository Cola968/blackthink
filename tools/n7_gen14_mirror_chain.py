#!/usr/bin/env python3
"""N7-A on Gen14 'Gen14 M' chain (horizontal king mirroring, BT-A3, H512): train -> export (+engine cross-check) -> fixed-node SPRT vs the Gen13 control.
Controlled comparison: SAME pack (pack-auto-14-train-p4), SAME init checkpoint (a12c0-best.pt, A2->A3 warm start via mirror_init_from_a2), SAME recipe (c0: 20 epochs, lr 2e-4, QAT, seed 6, lambda 0, batch 16384).
Control = Gen13 c0 net h512-a13c0 (trained by the orchestrator). Both nets are played with the SAME engine binary (n7.exe = 0.6.0 source + A3 loader; identical code path for A2 nets).
GPU: waits for the gpu_train lease (FIFO; never preempts the orchestrator). CPU test: cpu_fixed lease. No promotion; result is a measurement only."""
import json, subprocess, sys, time, hashlib, shutil
from pathlib import Path
W = Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work'); R = W / 'gen2-run'; sys.path.insert(0, str(W / 'bt-nr' / 'tools'))
from n6_leases import Lease, WaitReporter
PY = str(W / 'pytorch-v05-cu132' / 'Scripts' / 'python.exe'); N = R / 'n7'; N.mkdir(exist_ok=True); LOG = N / 'chain-g14m.log'; ENGINE = str(N / 'build' / 'n7.exe')
RUN = R / 'h512-n7a-g14m'; PACK = R / 'pack-auto-14-train-p4'; INIT = R / 'champions' / 'h512-a13c0-best.pt'; OUT = N / 'h512-n7a-g14m.bnn'
def L(m): LOG.open('a').write(time.strftime('%F %T ') + m + '\n')
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def run(cmd, log, **kw):
    with open(log, 'a') as f: return subprocess.run(cmd, stdout=f, stderr=subprocess.STDOUT, cwd=str(W), **kw).returncode
import datetime
DEADLINE = datetime.datetime(2026, 12, 20, 22, 40)   # owner 2026-12-20: one-time GPU training extension until 22:40 at the latest, no further night exception
def run_deadline(cmd, log):
    with open(log, 'a') as f:
        p = subprocess.Popen(cmd, stdout=f, stderr=subprocess.STDOUT, cwd=str(W))
        while True:
            try: return p.wait(timeout=20)
            except subprocess.TimeoutExpired:
                if datetime.datetime.now() >= DEADLINE:
                    L('DEADLINE 22:40 reached: stopping own training process (pid %d), run incomplete' % p.pid); p.kill(); p.wait(); return -9
def find_control14():
    for p in (R / 'h512-a14c0.bnn', R / 'champions' / 'h512-a14c0.bnn'):
        if p.exists(): return p
    return None
def main():
    while not (R / 'h512-a14c0' / 'epoch-20.pt').exists(): time.sleep(60)   # c0 control training finished (GPU free); export/tests of c0 run in parallel on CPU   # Gen14 pack built and the unchanged c0 control trained first (owner order)
    L('gate open: Gen14 c0 control training finished (epoch-20.pt)')
    L('start; engine sha ' + sha(ENGINE)[:16])
    if not (RUN / 'best.pt').exists():
        with Lease(R, 'gpu_train', units=2, owner='n7a_chain', note='N7-A training h512-n7a-g14m', max_hold=7200, timeout=4 * 3600, on_wait=WaitReporter(L, who='n7a')):
            L('gpu lease acquired; training')
            if RUN.exists(): RUN.rename(R / f'h512-n7a-g14m.old-{int(time.time())}')
            cmd = [PY, '-u', str(W / 'bt-nr/tools/nnue_train.py'), '--pack', str(PACK), '--out', str(RUN), '--hidden', '512', '--arch', '3', '--bucket-scheme', '1', '--qat', '--epochs', '20', '--batch', '16384',
                   '--lr', '0.0002', '--lr-final-ratio', '0.1', '--wdl-lambda', '0.0', '--save-best', '--seed', '6', '--save-every-epoch', '--device', 'cuda', '--owner-approved-gpu', '--stream-chunk-rows', '262144', '--init-checkpoint', str(INIT)]
            rc = run_deadline(cmd, N / 'train-g14m.log'); L(f'train exit {rc}')
            if rc != 0 or not (RUN / 'best.pt').exists(): L('FAIL train'); return 1
    rep = N / 'export-q3-g14m.json'
    if not OUT.exists():
        with Lease(R, 'export', units=1, owner='n7a_chain', note='N7-A export', max_hold=3600, timeout=3600):
            rc = run([PY, '-u', str(W / 'bt-nr/tools/nnue_export.py'), '--run', str(RUN), '--pack', str(PACK), '--checkpoint', 'best.pt', '--out', str(OUT), '--report', str(rep), '--engine', ENGINE, '--fast-validation'], N / 'export.log'); L(f'export exit {rc}')
        if rc != 0 or not OUT.exists(): L('FAIL export'); return 2
    L('exported ' + sha(OUT)); d = json.loads(rep.read_text()); L('engine_cross_check ' + json.dumps(d.get('engine_cross_check')))
    t0 = time.time()
    while not find_control14():
        if time.time() - t0 > 6 * 3600: L('control net h512-a14c0.bnn not found within 6 h'); return 3
        time.sleep(120)
    ctl = find_control14(); L('control ' + str(ctl) + ' ' + sha(ctl)[:16])
    OPEN = str(W / 'blackthink-n4-rapid-iteration' / 'tools' / 'openings' / 'balanced_8ply.txt')
    cmd = [PY, '-u', str(W / 'bt-nr/tools/sprt.py'), '--candidate', ENGINE, '--baseline', ENGINE, '--concurrency', '5', '--max-pairs', '400', '--elo0', '0', '--elo1', '15', '--nodes', '25000', '--openings', OPEN,
           '--pgn', str(N / 'fixed-g14m-vs-a14c0.pgn'), '--state', str(N / 'fixed-g14m-vs-a14c0.state.jsonl'), '--cand-opt', f'EvalFile={OUT}', '--base-opt', f'EvalFile={ctl}']
    with Lease(R, 'cpu_fixed', units=5, owner='n7a_chain', note='N7-A fixed-node vs control', max_hold=4 * 3600, timeout=6 * 3600, on_wait=WaitReporter(L, who='n7a-fixed')):
        rc = run(cmd, N / 'fixed-g14m.log'); L(f'fixed-node SPRT exit {rc}')
    L('done: ' + ' | '.join([l for l in (N / 'fixed-g14m.log').read_text().splitlines() if l.startswith(('final', 'verdict'))][-2:]))
    return 0
if __name__ == '__main__': sys.exit(main())
