import subprocess, json, re, sys, time
from pathlib import Path
F = Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work\gen2-run\fastcheck'); NET = r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work\gen2-run\champions\h512-a13c0.bnn'
fens = json.load(open(F.parent / 'release-test/equality-fens.json')); fens = [f if isinstance(f, str) else f.get('fen') for f in (fens if isinstance(fens, list) else list(fens.values()))]
def run(exe, fen, nodes, net=NET):
    p = subprocess.Popen([exe], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1)
    def tx(s): p.stdin.write(s + '\n'); p.stdin.flush()
    tx(f'setoption name EvalFile value {net}'); tx('setoption name Hash value 64'); tx('isready')
    while 'readyok' not in p.stdout.readline(): pass
    tx('position fen ' + fen); t = time.time(); tx(f'go nodes {nodes}'); last = ''; 
    while True:
        l = p.stdout.readline()
        if l.startswith('info') and ' score ' in l and ' pv ' in l: last = l
        if l.startswith('bestmove'): bm = l.split()[1]; break
    dt = time.time() - t; tx('quit'); p.wait(10)
    m = re.search(r'depth (\d+).*?score (cp|mate) (-?\d+).*?nodes (\d+)', last); pv = last.split(' pv ')[1].strip() if ' pv ' in last else ''
    return (bm, m.groups() if m else None, pv), dt
A = str(F / 'build-A/blackthink.exe'); B = str(F / 'build-B/blackthink.exe'); nodes = int(sys.argv[1]) if len(sys.argv) > 1 else 100000
diff = 0; ta = tb = 0
for fen in fens:
    ra, da = run(A, fen, nodes); rb, db = run(B, fen, nodes); ta += da; tb += db
    if ra != rb: diff += 1; print('DIFF', fen, ra, rb)
print(f'positions {len(fens)} nodes {nodes} differences {diff}; wall A {ta:.1f}s B {tb:.1f}s (loaded machine: diagnostic only)')
