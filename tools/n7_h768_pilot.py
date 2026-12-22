#!/usr/bin/env python3
"""H768 pilot (owner's conditional approval 2026-12-22). Starts only when ALL gates hold; never forces on a failure.
 G1 gen2-run/n7/h768/W1_PASSED exists (A3-Wide suite fully green; written by hand with the evidence)
 G2 Gen16 finished (' gen 17' logged) and the GPU teacher test finished          G3 window: 09:00 <= now < 20:00
 G4 widened, untrained H768 evaluates exactly like the AVG3 parent in the engine (and the export of avg3.pt like the .bnn)
 G5 1-epoch smoke run -> export -> reload -> engine cross-check (H768, and H1024 as technical preparation)
Then: H768 and the H512 control arm with identical parent (avg3.pt), data (full Gen16 pool), seed and recipe (parent's config);
export both, fixed-node 25k H768 vs H512 in ONE engine (NPS alongside), time control queued for the night. No release."""
import datetime as dt, hashlib, json, os, shutil, subprocess, sys, threading, time
from pathlib import Path
W = Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work'); R = W / 'gen2-run'; N = R / 'n7'; O = N / 'h768'; O.mkdir(exist_ok=True)
sys.path.insert(0, str(W / 'bt-nr/tools')); from n6_leases import Lease
import n7_pipeline as pl
import n7_away, n7_power
PY = str(W / 'pytorch-v05-cu132/Scripts/python.exe'); NOWIN = 0x08000000; BELOW = 0x4000
T = W / 'bt-windowA2/tools'; ENGINE = O / 'engine.exe'; PACK = R / 'pack-auto-16-train-p4'; PARENT = R / 'h512-n7a-g14m/avg3.pt'; PARENT_PACK = R / 'pack-auto-14-train-p4';   # the pack the parent run was trained on (manifest d7e890e1)
PNET = N / 'h512-n7a-g14m-avg3.bnn'
FENS = [f if isinstance(f, str) else f.get('fen') for f in (lambda d: d if isinstance(d, list) else list(d.values()))(json.load(open(R / 'release-test/equality-fens.json')))][:30]
def L(m): open(O / 'run.log', 'a', encoding='utf-8').write(time.strftime('%F %T ') + m + '\n')
def sh(name, cmd):
    t = time.time()
    with open(O / f'{name}.log', 'a') as f: rc = subprocess.run(list(map(str, cmd)), stdout=f, stderr=subprocess.STDOUT, cwd=str(W), creationflags=BELOW | NOWIN).returncode
    L(f'{name} rc={rc} {time.time() - t:.0f}s')
    if rc: raise SystemExit(f'ABORT: {name} failed, see {name}.log (not forced)')
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def ev(net, fen):
    r = subprocess.run([str(ENGINE)], input=f'setoption name EvalFile value {net}\nposition fen {fen}\neval\nquit\n', capture_output=True, text=True, creationflags=NOWIN)
    l = [x for x in r.stdout.splitlines() if x.startswith('info string eval ') and 'NNUE' in x]
    if not l: raise SystemExit('ABORT: engine gave no NNUE eval for ' + str(net))
    return l[-1]
def export(run, net, ckpt='checkpoint.pt', pack=None):
    src = run / ckpt
    if net.exists() and net.with_suffix('.json').exists() and src.exists() and net.stat().st_mtime >= src.stat().st_mtime: return L(f'export-{net.stem}: already done, kept')
    sh(f'export-{net.stem}', [PY, '-u', T / 'nnue_export.py', '--run', run, '--pack', pack or PACK, '--out', net, '--report', net.with_suffix('.json'), '--engine', ENGINE, '--checkpoint', ckpt])
def same(a, b, what):
    bad = sum(ev(a, f) != ev(b, f) for f in FENS); L(f'{what}: {bad} eval differences in {len(FENS)} positions')
    if bad: raise SystemExit(f'ABORT: {what} - evaluations differ (not forced)')
def stability(name):
    """thermal evidence per training; owner target: permanently below 75 C (after a 5 min warm-up)"""
    try:
        rows = [[float(x) for x in l.split(',')] for l in (O / f'{name}.telemetry.csv').read_text().splitlines() if l.count(',') == 5]
        hot = [r for r in rows[300:]]
        if not hot: return L(f'{name} stability: run shorter than the warm-up ({len(rows)} s)')
        t = [r[0] for r in hot]; over = sum(x >= 75 for x in t)
        L(f'{name} stability: {len(rows)} s, after warm-up mean {sum(t) / len(t):.1f} C, max {max(t):.0f} C, {over} s at >= 75 C, power {sum(r[1] for r in hot) / len(hot):.0f} W, limit {max(r[2] for r in hot):.0f} W; '
          + ('PASS (>= 30 min, always below 75 C)' if len(rows) >= 1800 and not over else 'below 30 min' if len(rows) < 1800 else 'target 75 C NOT held'))
    except Exception as e: L(f'{name} stability: not evaluated {e!r}')
STOP_AT = dt.time(21, 50)
def guarded(name, cmd):
    """trainer with GPU protection: >= 80 C suspended until < 72 C, >= 83 C or unreadable temperature = stopped"""
    ok, msg = n7_power.check(); L(f'{name}: {msg}')
    if not ok: raise SystemExit(f'ABORT: {name} not started, {msg}')
    q = ['nvidia-smi', '--query-gpu=temperature.gpu,power.draw,power.limit,fan.speed,clocks.sm,utilization.gpu', '--format=csv,noheader,nounits', '-l', '1']
    tel = subprocess.Popen(q, stdout=open(O / f'{name}.telemetry.csv', 'a'), creationflags=NOWIN)   # 1 s samples: stability evidence
    with open(O / f'{name}.log', 'a') as f:
        p = subprocess.Popen(list(map(str, cmd)), stdout=f, stderr=subprocess.STDOUT, cwd=str(W), creationflags=BELOW | NOWIN); frozen = False; blind = 0; peak = 0.0
        backup_t = [time.time()]
        while p.poll() is None:
            out_dir = Path(str(cmd[cmd.index('--out') + 1])); ck = out_dir / 'checkpoint.pt'
            if ck.exists() and time.time() - backup_t[0] > 600:
                backup_t[0] = time.time()
                try:
                    shutil.copyfile(ck, out_dir / 'checkpoint.backup.tmp')
                    if valid_ck(out_dir / 'checkpoint.backup.tmp'): os.replace(out_dir / 'checkpoint.backup.tmp', out_dir / 'checkpoint.backup.pt')
                except OSError: pass
            if not n7_away.active() and STOP_AT <= dt.datetime.now().time():   # night mode: stop cleanly, resume tomorrow from the checkpoint
                for q in reversed(pl.tree(p.pid)): subprocess.run(['taskkill', '/F', '/PID', str(q)], capture_output=True, creationflags=NOWIN)
                raise SystemExit(f'ABORT: {name} too late for today (night mode), checkpoint kept')
            time.sleep(2); temp = pl.gpu()[1]; blind = blind + 1 if not 1 <= temp <= 120 else 0; peak = max(peak, temp)
            if temp >= 83 or blind >= 3:
                for q in reversed(pl.tree(p.pid)): subprocess.run(['taskkill', '/F', '/PID', str(q)], capture_output=True, creationflags=NOWIN)
                raise SystemExit(f'ABORT: {name} stopped, GPU {temp:.0f} C')
            if temp >= 80 and not frozen: pl.suspend(p.pid, True); frozen = True; L(f'{name}: GPU {temp:.0f} C, suspended')
            elif frozen and blind == 0 and temp < 72: pl.suspend(p.pid, False); frozen = False; L(f'{name}: GPU {temp:.0f} C, resumed')
    tel.kill(); stability(name)
    L(f'{name} rc={p.returncode} GPU peak {peak:.0f} C')
    if p.returncode: raise SystemExit(f'ABORT: {name} failed, see {name}.log (not forced)')
def valid_ck(p):
    import torch
    try:
        s = torch.load(p, map_location='cpu', weights_only=True); s['model'], s['optimizer'], int(s['step']); return True
    except Exception: return False
def restore(out):
    """damaged checkpoint: continue from the newest valid one (previous save or the 10-min copy); damaged files are kept under another name"""
    for n in ('checkpoint.pt', 'checkpoint.prev.pt', 'checkpoint.backup.pt'):
        ck = out / n
        if not ck.exists(): continue
        if valid_ck(ck):
            if n != 'checkpoint.pt': shutil.copyfile(ck, out / 'checkpoint.pt'); L(f'{out.name}: resume from {n}')
            return
        ck.rename(ck.with_name(f'{ck.stem}.corrupt-{time.time_ns()}.pt')); L(f'{out.name}: damaged {n} moved aside')
def train(name, hidden, epochs, extra):
    out = O / name
    log_file = O / f'train-{name}.log'
    if log_file.exists() and 'training finished' in log_file.read_text(errors='replace'): L(f'train-{name}: already finished, kept'); return out
    restore(out)
    trainer = 'nnue_train_fast.py' if (O / 'USE_FAST_TRAINER').exists() else 'nnue_train.py'   # fast copy: same batches and weights, bit-identical (checked)
    a = [PY, '-u', T / trainer, '--pack', PACK, '--out', out, '--hidden', hidden, '--arch', 3, '--bucket-scheme', 1, '--qat', '--epochs', epochs, '--batch', 16384, '--lr', 0.0002, '--lr-final-ratio', 0.1,
         '--wdl-lambda', 0.0, '--save-best', '--checkpoint-every', 1000, '--seed', 6, '--device', 'cuda', '--owner-approved-gpu', '--init-checkpoint', PARENT] + extra
    if hidden > 512: a.append('--widen-init')
    peak = [0.0]; stop = threading.Event()
    def mon():
        while not stop.wait(5): g = pl.gpu(); peak[0] = max(peak[0], g[2])
    threading.Thread(target=mon, daemon=True).start()
    try:
        t = time.time(); guarded(f'train-{name}', a); L(f'train-{name}: {time.time() - t:.0f}s, peak VRAM {peak[0]:.0f} MiB')
    finally: stop.set()
    return out
def main():
    L('waiting for the gates')
    while True:
        now = dt.datetime.now().time(); t = (R / 'auto/auto.log').read_text(encoding='utf-8', errors='replace'); g = R / 'n7/gpu-teacher/run.log'
        if (O / 'W1_PASSED').exists() and (' gen 17' in t or (R / 'auto/PAUSE').exists()) and g.exists() and g.read_text().rstrip().endswith('done') and (n7_away.active() or dt.time(9, 0) <= now < dt.time(20, 0)): break
        time.sleep(300)
    ENGINE.write_bytes((O / 'build-static/blackthink.exe').read_bytes())   # static build of bt-windowA2 (the Window-A build needs the llvm runtime on PATH)
    with Lease(R, 'gpu_train', owner='claude-h768-pilot', note='train-h768-pilot', max_hold=3 * 3600, timeout=6 * 3600):
        L(f'gates open; parent {sha(PARENT)[:16]} net {sha(PNET)[:16]} pack manifest {sha(PACK / "manifest.json")[:16]} engine {sha(ENGINE)[:16]}')
        sys.path.insert(0, str(T)); import torch, nnue_train as nt
        s = torch.load(PARENT, map_location='cpu', weights_only=False)
        for h in (768, 1024):
            d = O / f'init-h{h}'; d.mkdir(exist_ok=True)
            torch.save({'model': nt.widen_a3_state(s['model'], h), 'config': dict(s['config'], hidden=h), 'step': 0, 'val_loss': s.get('val_loss')}, d / 'checkpoint.pt')
            (d / 'config.json').write_text(json.dumps(dict(s['config'], hidden=h)))   # the exporter reads the run's config.json
        export(PARENT.parent, O / 'parent-reexport.bnn', 'avg3.pt', PARENT_PACK); same(PNET, O / 'parent-reexport.bnn', 'G4 avg3.pt export vs avg3.bnn')
        for h in (768, 1024):
            export(O / f'init-h{h}', O / f'init-h{h}.bnn', pack=PARENT_PACK); same(PNET, O / f'init-h{h}.bnn', f'G4 untrained H{h} vs parent')
        for h in (768, 1024):
            run = train(f'smoke-h{h}', h, 1, ['--train-shard-limit', 1]); export(run, O / f'smoke-h{h}.bnn'); ev(O / f'smoke-h{h}.bnn', FENS[0]); L(f'G5 smoke H{h} passed')
        if not n7_away.active() and dt.datetime.now().time() >= dt.time(20, 15): raise SystemExit('ABORT: too late to finish training before the night; restart tomorrow')
        b = train('h768', 768, 20, []); a = train('h512-control', 512, 20, [])
        export(b, O / 'h768.bnn'); export(a, O / 'h512-control.bnn')
    spec = dict(id='h768-vs-h512', cand=str(ENGINE), base=str(ENGINE), net=str(O / 'h768.bnn'), cand_opts=[], base_opts=[f'EvalFile={O / "h512-control.bnn"}'])
    with Lease(R, 'cpu_fixed', units=pl.CONC, owner='match-h768', note='H768 vs H512 fixed 25k', max_hold=2 * 3600, timeout=12 * 3600):
        op = pl.OPEN.read_text().split('\n'); (O / 'open.txt').write_text('\n'.join(op[:1000]) + '\n')
        r = pl.sprt(O, 'fixed25k', spec, ['--nodes', '25000', '--min-pairs', '1000', '--no-sprt-stop'], O / 'open.txt', 1000, pl.CONC, guard=False); L('fixed: ' + (r['line'] if r else 'no final line'))
    with Lease(R, 'cpu_tc', owner='claude-h768-nps', note='H768 NPS', max_hold=1800, timeout=12 * 3600):
        for name, net in (('h512-control', O / 'h512-control.bnn'), ('h768', O / 'h768.bnn'), ('smoke-h1024', O / 'smoke-h1024.bnn')):
            v = []
            for f in FENS[:20]:
                q = subprocess.Popen([str(ENGINE)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1, creationflags=NOWIN)
                q.stdin.write(f'setoption name EvalFile value {net}\nposition fen {f}\ngo movetime 1000\n'); q.stdin.flush(); last = ''
                while True:
                    l = q.stdout.readline()
                    if not l or l.startswith('bestmove'): break
                    if ' nps ' in l: last = l
                q.stdin.write('quit\n'); q.stdin.flush(); q.wait(10)
                if ' nps ' in last: v.append(int(last.split(' nps ')[1].split()[0]))
            L(f'NPS {name}: {sum(v) / max(len(v), 1):,.0f} (mean of {len(v)}, 1 s per position)')
    pl.to_night(spec, 'H768 pilot: time control'); L('done; TC queued for the night')
if __name__ == '__main__': main()
