#!/usr/bin/env python3
"""Owner 2026-12-22 'autonomous CPU night': waits for DataForge B, runs the real GPU safety test, sets the GPU ban, does the CPU exports and
the NPS measurement while the timed-test slot is held (gate_wait.py), restarts night runner + keeper with four logical CPUs and no CUDA,
then opens the gate. One-shot; log: gen2-run/n7/night-prep/run.log"""
import ctypes, hashlib, json, os, subprocess, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import n7_gpu_guard as g, n6_leases as nl, n7_silent_test as st
W, R = g.W, g.ROOT; D = R / 'n7/night-prep'; DF = R / 'n7/dataforge'; V = R / 'n7/h768v2'
PY = g.PY; PYW = str(W / 'pytorch-v05-cu132/Scripts/pythonw.exe'); NOWIN = 0x08000000
k32 = ctypes.windll.kernel32; k32.OpenProcess.restype = ctypes.c_void_p; k32.GetCurrentProcess.restype = ctypes.c_void_p

def L(m):
    with open(D / 'run.log', 'a', encoding='utf-8') as f: f.write(time.strftime('%F %T ') + m + '\n')
def pin(pid=None):
    h = k32.GetCurrentProcess() if pid is None else k32.OpenProcess(0x0200, False, pid)
    if h: k32.SetProcessAffinityMask(ctypes.c_void_p(h), ctypes.c_size_t(g.CPUS))
def step(name, fn):
    try: fn(); return True
    except Exception as e: L(f'ERROR {name}: {e!r}'); return False

def safety():
    t = time.time()
    while 'silent test done' not in (R / 'n7/silent-test/run.log').read_text() and time.time() - t < 1800: time.sleep(5)
    for l in (R / 'n7/silent-test/run.log').read_text().splitlines()[-3:]: L('silent test: ' + l[20:])
    if any(d['kind'] == 'gpu_train' and nl.pid_alive(d['pid']) for d in nl._leases(nl._dirs(str(R)))): L('ERROR a gpu_train lease is still held, no GPU test'); return
    os.environ['BT_GPU_GUARD'] = '1'
    L('GPU safety test: ' + ('PASSED' if g.selftest(lease=False) else 'FAILED (details in n7/gpu-guard/guard.log)'))

def ban():
    g.latch(R, 'owner ban 2026-12-22: no further GPU jobs until the explicit release of the owner')
    ok, msg = g.gate(R, env={'BT_GPU_GUARD': '1'}); L(f'GPU ban set; lease gate open: {ok} ({msg})')
    r = nl.acquire(str(R), 'gpu_train', owner='claude-banprobe', timeout=5)
    L('GPU ban probe: lease ' + ('GRANTED - ERROR' if r else 'refused'))
    if r: nl.release(str(R), 'gpu_train')
    os.environ['CUDA_VISIBLE_DEVICES'] = '-1'; os.environ['OMP_NUM_THREADS'] = '4'

def exports():
    for arm in ('A', 'B'):
        cmd = [PY, str(W / 'bt-windowA2/tools/nnue_export.py'), '--run', str(DF / f'train-{arm}'), '--pack', str(DF / f'arm-{arm}'), '--checkpoint', 'best.pt',
               '--out', str(DF / f'{arm}.bnn'), '--report', str(DF / f'export-{arm}.json'), '--engine', str(V / 'engine.exe')]
        if (DF / f'{arm}.bnn').exists(): continue
        with open(D / f'export-{arm}.log', 'a') as f: rc = subprocess.run(cmd, stdout=f, stderr=subprocess.STDOUT, cwd=str(W), creationflags=NOWIN, timeout=900).returncode
        L(f'export DataForge {arm} (CPU) rc={rc}' + (f' sha {hashlib.sha256((DF / f"{arm}.bnn").read_bytes()).hexdigest()[:16]}' if rc == 0 else ''))

def nps():
    import chess, chess.engine
    fens = []
    for line in [x for x in (W / 'blackthink-n4-rapid-iteration/tools/openings/balanced_8ply.txt').read_text().splitlines() if x.strip() and not x.startswith('#')][:16]:
        b = chess.Board()
        for m in line.split(): b.push_uci(m)
        fens.append(b.fen())
    nets = dict(h512=V.parent / 'h768/h512-control.bnn', h768v2=V / 'h768v2.bnn'); tot = {k: [0, 0.0] for k in nets}
    eng = {}
    for k, n in nets.items():
        eng[k] = chess.engine.SimpleEngine.popen_uci(str(V / 'engine.exe'), creationflags=NOWIN); eng[k].configure({'EvalFile': str(n), 'Hash': 64})
    try:
        for i, f in enumerate(fens):
            for k in (list(nets) if i % 2 == 0 else list(nets)[::-1]):
                t = time.perf_counter(); info = eng[k].analyse(chess.Board(f), chess.engine.Limit(nodes=1000000), game=object())
                tot[k][0] += info.get('nodes', 0); tot[k][1] += time.perf_counter() - t
    finally:
        for e in eng.values(): e.quit()
    res = {k: round(n / s) for k, (n, s) in tot.items()}; res['h768v2_vs_h512_pct'] = round(100 * (res['h768v2'] / res['h512'] - 1), 1)
    (D / 'nps.json').write_text(json.dumps(res)); L(f'NPS single thread, 16 positions x 1M nodes: {res}')

def calib():
    import n7_max_calib as c
    out = ['# Externe Kalibrierung MAX-A2: Vorbereitungspruefung ' + time.strftime('%F %T'), '', '| Gegner | Referenzwert im Skript | Binaerdatei vorhanden, Pruefsumme korrekt | eigene Eroeffnungen |', '|---|---:|---|---|']
    e = {}
    for f in ('calib-night500', 'calib-night-b'): e.update(json.loads((R / f / 'engines.json').read_text())['engines'])
    for n, r in c.REF.items():
        ok = n in e and Path(e[n]['path']).exists() and c.sha(e[n]['path']) == e[n]['sha256']
        out.append(f"| {n} | {r} | {'ja' if ok else 'NEIN'} | {'ja' if (R / 'calib-night-b' / f'openings-{n}.txt').exists() else 'Standardbuch'} |")
    out += ['', 'Konfiguration: 10+0.1, Threads 1, Hash 64, 1 Partie gleichzeitig, Ende spaetestens nach 14 h, fortsetzbar ueber die State-Dateien.',
            'Offen: Quelle und Stand der CCRL-Referenzwerte sind nicht im Skript dokumentiert und muessen vor einer Veroeffentlichung geprueft werden.',
            'Hardwarekalibrierung: keine eigene Skalierung auf CCRL-Hardware; das Ergebnis ist eine interne Schaetzung, kein CCRL-Rating.',
            f"Kandidatendateien: Engine {(R / 'fastcheck/build-OD/blackthink.exe').exists()}, Netz {(R / 'n7/h512-n7a-g14m-avg3.bnn').exists()}."]
    (D / 'calib-prep.md').write_text('\n'.join(out) + '\n', encoding='utf-8'); L('calibration pre-check written (calib-prep.md)')

def restart_night():
    (R / 'auto/SILENT').write_text('owner 2026-12-22: at most four CPU threads')
    st.stop_night()
    pin()
    st.L = lambda m: L(m)
    st.start_night()
    q = ("Get-CimInstance Win32_Process -Filter \"Name like 'python%'\" | Where-Object { $_.CommandLine -match 'bt-nr.tools|gen2-run' } | ForEach-Object { $_.ProcessId }")
    ids = [int(x) for x in subprocess.run(['powershell', '-NoProfile', '-Command', q], capture_output=True, text=True, timeout=60, creationflags=NOWIN).stdout.split()]
    for p in ids: pin(p)
    L(f'{len(ids)} Blackthink python processes limited to four logical CPUs')

def verify():
    time.sleep(200)
    q = ("Get-Process blackthink,engine,bt_selfplay -ErrorAction SilentlyContinue | ForEach-Object { \"$($_.ProcessName),$([int64]$_.ProcessorAffinity),$($_.Id)\" }")
    s = subprocess.run(['powershell', '-NoProfile', '-Command', q], capture_output=True, text=True, timeout=60, creationflags=NOWIN).stdout.split()
    L(f'check: {len(s)} engine processes (name,affinity,pid): {s}')
    log = R / 'pipeline/max-a2-vs-champion-30p0.3/tc.log'
    L('check match log: ' + ' | '.join(x[:120] for x in log.read_text(errors='replace').splitlines() if x.startswith(('resumed', 'pairs', 'final'))) [-300:])

def main():
    D.mkdir(parents=True, exist_ok=True); pin(); L('night prep started')
    try:
        step('safety test', safety)
        step('gpu ban', ban)
        for n, f in (('exports', exports), ('nps', nps), ('calibration pre-check', calib), ('night restart', restart_night)): step(n, f)
    finally:
        (D / 'GO').write_text(time.strftime('%F %T')); L('timed-test slot released')
    step('verify', verify); L('night prep done')

if __name__ == '__main__':
    main()
