#!/usr/bin/env python3
"""Owner 2026-12-22 ~21:40: hard limit moved to 22:25. Takes over supervision of the RUNNING H768 v2 trainer without interrupting it
(the old runner is stopped alone, the trainer keeps running): temperature guard, 22:25 stop, epoch-20 gate, then export (holding the
exclusive lease so that the night matches wait), extra best-vs-final jobs at the end of the night queue."""
import os
os.environ['OMP_NUM_THREADS'] = os.environ['MKL_NUM_THREADS'] = '4'   # night limit for the export
import ctypes, datetime as dt, json, subprocess, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import n7_h768v2 as v
P, pl, R, W, O = v.P, v.pl, v.R, v.W, v.O
from n6_leases import Lease
import torch
torch.set_num_threads(2)
L = v.L; NOWIN = 0x08000000; STOP = dt.time(22, 25); run = O / 'h768'
def procs(pattern):
    q = f"Get-CimInstance Win32_Process -Filter \"Name like 'python%'\" | Where-Object {{ $_.CommandLine -match '{pattern}' }} | ForEach-Object ProcessId"
    return [int(x) for x in subprocess.run(['powershell', '-NoProfile', '-Command', q], capture_output=True, text=True, creationflags=NOWIN).stdout.split()]
def kill(pid): subprocess.run(['taskkill', '/F', '/PID', str(pid)], capture_output=True, creationflags=NOWIN)
def main():
    trainers = [p for p in procs('nnue_train_fast\\.py.*h768v2') if pl.pid_runs(p)]
    if not trainers: L('adopter: no running trainer found, nothing taken over'); return 1
    old = procs('n7_h768v2\\.py.*--now')
    (O / 'h768v2.pid').write_text(str(os.getpid()))                       # keeps any other starter out
    for p in old: kill(p)                                                 # runner only: not the tree
    time.sleep(3); alive = [p for p in trainers if pl.pid_runs(p)]
    L(f'adopter: old runner stopped {old}, trainer still running {alive}, new hard limit 22:25')
    if not alive: L('adopter: trainer is gone; the checkpoint is kept'); return 1
    child = torch.load(O / 'init/checkpoint.pt', map_location='cpu', weights_only=False)['model']
    with Lease(R, 'gpu_train', owner='claude-h768v2', note='H768 v2 training (adopted)', max_hold=3600, timeout=60):
        frozen = False; blind = 0; stopped = None
        while any(pl.pid_runs(p) for p in alive):
            temp = pl.gpu()[1]; blind = blind + 1 if not 1 <= temp <= 120 else 0
            if temp >= 83 or blind >= 3: stopped = f'GPU {temp:.0f} C'
            elif dt.datetime.now().time() >= STOP: stopped = 'hard limit 22:25'
            if stopped:
                for p in alive: kill(p)
                break
            if temp >= 80 and not frozen:
                for p in alive: pl.suspend(p, True)
                frozen = True; L(f'GPU {temp:.0f} C, suspended')
            elif frozen and blind == 0 and temp < 72:
                for p in alive: pl.suspend(p, False)
                frozen = False; L(f'GPU {temp:.0f} C, resumed')
            time.sleep(3)
    for p in subprocess.run(['powershell', '-NoProfile', '-Command', "Get-CimInstance Win32_Process -Filter \"Name='nvidia-smi.exe'\" | Where-Object { $_.CommandLine -match 'clocks.sm,utilization.gpu' } | ForEach-Object ProcessId"],
                            capture_output=True, text=True, creationflags=NOWIN).stdout.split(): kill(int(p))
    P.stability('train-h768v2')
    log = (O / 'train-h768v2.log').read_text(errors='replace'); done = (run / 'epoch-20.pt').exists() and 'training finished' in log
    L(f'training {"finished" if done else "NOT finished (" + str(stopped) + ")"}')
    if not done:
        (O / 'h768v2.pid').unlink(missing_ok=True)
        subprocess.Popen([str(W / 'pytorch-v05-cu132/Scripts/pythonw.exe'), str(W / 'bt-nr/tools/n7_h768v2.py')], cwd=str(W), creationflags=NOWIN); L('the 09:00 runner continues from the checkpoint'); return 0
    P.ENGINE = O / 'engine.exe'
    with Lease(R, 'cpu_tc', owner='claude-h768v2-export', note='H768 v2 export and validation; night matches wait', max_hold=2400, timeout=600):
        if not v.trained_check(run / 'epoch-20.pt', child, 'epoch20'):
            (O / 'GATE_FAILED').write_text('20'); L('stopped: gate failed at epoch 20'); return 1
        v.same_control(json.loads((run / 'config.json').read_text()))
        v.finish(run)
        C = R / 'n7/h768/h512-control'; P.export(C, O / 'h512-control-best.bnn', 'best.pt')
        q = R / 'pipeline/night.jsonl'; rows = [l for l in q.read_text(encoding='utf-8').splitlines() if l.strip() and '"cmp-' not in l]
        def job(i, a, b, why):
            return json.dumps(dict(id=i, cand=str(P.ENGINE), base=str(P.ENGINE), net=str(a), cand_opts=[], base_opts=[f'EvalFile={b}'], nodes=25000, max_pairs=600, elo0=0, elo1=5, why=why))
        rows += [job('cmp-h768v2best-vs-h512best', O / 'h768v2-best.bnn', O / 'h512-control-best.bnn', 'same selection rule (best validation) for both widths'),
                 job('cmp-h768v2best-vs-final', O / 'h768v2-best.bnn', O / 'h768v2.bnn', 'best-validation against final checkpoint, H768'),
                 job('cmp-h512best-vs-final', O / 'h512-control-best.bnn', v.CTRL, 'best-validation against final checkpoint, H512')]
        q.write_text('\n'.join(rows) + '\n', encoding='utf-8'); L('night queue: ' + ', '.join(json.loads(r)['id'] for r in rows))
    L('adopter done'); return 0
if __name__ == '__main__': sys.exit(main())
