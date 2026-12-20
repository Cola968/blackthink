#!/usr/bin/env python3
"""N7-A SEED 2 chain (all epochs saved; owner priority 1 of 2026-12-20). Starts only after R0/R3 verdict.json exists (exclusive stages keep GPU/CPU). Original docstring: N7-A chain (horizontal king mirroring, BT-A3, H512): train -> export (+engine cross-check) -> fixed-node SPRT vs the Gen13 control.
Controlled comparison: SAME pack (pack-auto-13-train-p4), SAME init checkpoint (a12c0-best.pt, A2->A3 warm start via mirror_init_from_a2), SAME recipe (c0: 20 epochs, lr 2e-4, QAT, seed 6, lambda 0, batch 16384).
Control = Gen13 c0 net h512-a13c0 (trained by the orchestrator). Both nets are played with the SAME engine binary (n7.exe = 0.6.0 source + A3 loader; identical code path for A2 nets).
GPU: waits for the gpu_train lease (FIFO; never preempts the orchestrator). CPU test: cpu_fixed lease. No promotion; result is a measurement only."""
import json, subprocess, sys, time, hashlib, shutil
from pathlib import Path
W = Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work'); R = W / 'gen2-run'; sys.path.insert(0, str(W / 'bt-nr' / 'tools'))
from n6_leases import Lease, WaitReporter
PY = str(W / 'pytorch-v05-cu132' / 'Scripts' / 'python.exe'); N = R / 'n7'; N.mkdir(exist_ok=True); LOG = N / 'chain-s2.log'; ENGINE = str(N / 'build' / 'n7.exe')
RUN = R / 'h512-n7a-g13-s2'; PACK = R / 'pack-auto-13-train-p4'; INIT = R / 'champions' / 'h512-a12c0-best.pt'; OUT = N / 'h512-n7a-g13-s2.bnn'
def L(m): LOG.open('a').write(time.strftime('%F %T ') + m + '\n')
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def run(cmd, log, **kw):
    with open(log, 'a') as f: return subprocess.run(cmd, stdout=f, stderr=subprocess.STDOUT, cwd=str(W), **kw).returncode
def find_control():
    for p in (R / 'h512-a13c0.bnn', R / 'champions' / 'h512-a13c0.bnn'):
        if p.exists(): return p
    return None
def main():
    V = R / 'queue-gen13-rtests' / 'verdict.json'
    while not V.exists() and not (N / 'START_S2_NOW').exists(): time.sleep(60)
    L('gate open (R0/R3 verdict or START_S2_NOW)')
    L('start; engine sha ' + sha(ENGINE)[:16])
    if not (RUN / 'best.pt').exists():
        with Lease(R, 'gpu_train', units=2, owner='n7a_chain', note='N7-A training h512-n7a-g13', max_hold=7200, timeout=4 * 3600, on_wait=WaitReporter(L, who='n7a')):
            L('gpu lease acquired; training')
            if RUN.exists(): RUN.rename(R / f'h512-n7a-g13-s2.old-{int(time.time())}')
            cmd = [PY, '-u', str(W / 'bt-nr/tools/nnue_train.py'), '--pack', str(PACK), '--out', str(RUN), '--hidden', '512', '--arch', '3', '--bucket-scheme', '1', '--qat', '--epochs', '20', '--batch', '16384',
                   '--lr', '0.0002', '--lr-final-ratio', '0.1', '--wdl-lambda', '0.0', '--save-best', '--seed', '7', '--save-every-epoch', '--device', 'cuda', '--owner-approved-gpu', '--stream-chunk-rows', '262144', '--init-checkpoint', str(INIT)]
            rc = run(cmd, N / 'train-s2.log'); L(f'train exit {rc}')
            if rc != 0 or not (RUN / 'best.pt').exists(): L('FAIL train'); return 1
    rep = N / 'export-q3-s2.json'
    if not OUT.exists():
        with Lease(R, 'export', units=1, owner='n7a_chain', note='N7-A export', max_hold=3600, timeout=3600):
            rc = run([PY, '-u', str(W / 'bt-nr/tools/nnue_export.py'), '--run', str(RUN), '--pack', str(PACK), '--checkpoint', 'best.pt', '--out', str(OUT), '--report', str(rep), '--engine', ENGINE, '--fast-validation'], N / 'export.log'); L(f'export exit {rc}')
        if rc != 0 or not OUT.exists(): L('FAIL export'); return 2
    L('exported ' + sha(OUT)); d = json.loads(rep.read_text()); L('engine_cross_check ' + json.dumps(d.get('engine_cross_check')))
    t0 = time.time()
    while not find_control():
        if time.time() - t0 > 6 * 3600: L('control net h512-a13c0.bnn not found within 6 h'); return 3
        time.sleep(120)
    ctl = find_control(); L('control ' + str(ctl) + ' ' + sha(ctl)[:16])
    OPEN = str(W / 'blackthink-n4-rapid-iteration' / 'tools' / 'openings' / 'balanced_8ply.txt')
    cmd = [PY, '-u', str(W / 'bt-nr/tools/sprt.py'), '--candidate', ENGINE, '--baseline', ENGINE, '--concurrency', '5', '--max-pairs', '400', '--elo0', '0', '--elo1', '15', '--nodes', '25000', '--openings', OPEN,
           '--pgn', str(N / 'fixed-n7a-s2-vs-a13c0.pgn'), '--state', str(N / 'fixed-n7a-s2-vs-a13c0.state.jsonl'), '--cand-opt', f'EvalFile={OUT}', '--base-opt', f'EvalFile={ctl}']
    with Lease(R, 'cpu_fixed', units=5, owner='n7a_chain', note='N7-A fixed-node vs control', max_hold=4 * 3600, timeout=6 * 3600, on_wait=WaitReporter(L, who='n7a-fixed')):
        rc = run(cmd, N / 'fixed-s2.log'); L(f'fixed-node SPRT exit {rc}')
    L('done: ' + ' | '.join([l for l in (N / 'fixed-s2.log').read_text().splitlines() if l.startswith(('final', 'verdict'))][-2:]))
    return 0
if __name__ == '__main__': sys.exit(main())
