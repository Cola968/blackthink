#!/usr/bin/env python3
"""Phase 2: pilot relabelling of identical positions at 2.5k / 10k / 40k / 100k / 200k nodes (every 10th also 1M) with the strongest
verified configuration (MAX-A2 build, Mirror AVG3). Sample: uniform over the training rows of the pool (proportional to shard size),
rows with possible castling rights excluded. CPU lease from the resource manager; hard wall-time limit; resumable.
These positions serve label analysis only: never acceptance, never benchmark data."""
import json, subprocess, sys, threading, time
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).parent))
import common as c

W = Path(c.W_DIR); R = W / 'gen2-run'; OUT = R / 'n7/dfqs'; POOL = R / 'pack-auto-16-train-p4'
sys.path.insert(0, str(W / 'bt-nr/tools'))
ENGINE = str(R / 'fastcheck/build-OD/blackthink.exe'); NET = str(R / 'n7/h512-n7a-g14m-avg3.bnn')
BUDGETS = (2500, 10000, 40000, 100000, 200000); DEEP = 1_000_000; N = 20000; NOWIN = 0x08000000


def options():
    return json.loads((R / 'pipeline/night.jsonl').read_text(encoding='utf-8').splitlines()[0])['cand_opts']


def sample(n=N, seed=20261224):
    f = OUT / 'pilot-set.npz'
    if f.exists():
        z = np.load(f); return z['rec'], z['shard'], int(z['excluded']), int(z['drawn'])
    man = [x for x in json.loads((POOL / 'manifest.json').read_text())['files'] if x['split'] == 'train']
    total = sum(x['rows'] for x in man); rng = np.random.default_rng(seed)
    rec, shard = [], []
    for i, x in enumerate(man):
        a = np.memmap(POOL / x['file'], dtype=np.uint8, mode='r').reshape(-1, 32)
        k = int(round(1.4 * n * x['rows'] / total))
        rec.append(np.array(a[np.sort(rng.choice(len(a), k, replace=False))])); shard.append(np.full(k, i))
    rec, shard = np.concatenate(rec), np.concatenate(shard)
    drawn = len(rec)
    ok = ~c.castling_ambiguous(c.boards(rec))
    excluded = int((~ok).sum())
    rec, shard = rec[ok], shard[ok]
    pick = rng.permutation(len(rec))[:n]          # random order: any prefix is a representative sample
    rec, shard = rec[pick], shard[pick]
    OUT.mkdir(parents=True, exist_ok=True)
    np.savez(f, rec=rec, shard=shard, excluded=excluded, drawn=drawn)
    return rec, shard, excluded, drawn


class Engine:
    def __init__(self):
        self.p = subprocess.Popen([ENGINE], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1, creationflags=NOWIN | 0x4000)
        self.send(f'setoption name EvalFile value {NET}'); self.send('setoption name Hash value 16')
        for o in options():
            k, v = o.split('='); self.send(f'setoption name {k} value {v}')
        self.send('isready')
        said = []
        while True:
            line = self.p.stdout.readline(); said.append(line)
            if 'readyok' in line: break
        if not any('EvalFile loaded' in x for x in said):
            raise RuntimeError(f'net not loaded: {said[-3:]}')

    def send(self, s):
        self.p.stdin.write(s + '\n'); self.p.stdin.flush()

    def static(self, fen):
        self.send('position fen ' + fen); self.send('eval')
        value = None
        while True:
            line = self.p.stdout.readline()
            if 'info string eval ' in line and 'NNUE' in line:
                value = int(line.split('info string eval ')[1].split()[0])
            if 'info string eval classical' in line:
                return value

    def search(self, fen, nodes):
        self.send('ucinewgame'); self.send('position fen ' + fen); t0 = time.perf_counter(); self.send(f'go nodes {nodes}')
        score, depth, used = None, 0, 0
        while True:
            line = self.p.stdout.readline()
            if not line: raise RuntimeError('engine died')
            if line.startswith('bestmove'):
                return dict(cp=score, best=line.split()[1], depth=depth, nodes=used, t=round(time.perf_counter() - t0, 4))
            if ' score ' in line:
                t = line.split()
                k = t.index('score')
                score = int(t[k + 2]) if t[k + 1] == 'cp' else (30000 if int(t[k + 2]) > 0 else -30000)
                depth = int(t[t.index('depth') + 1]); used = int(t[t.index('nodes') + 1])


def run(workers, limit_s, name='labels'):
    rec, shard, excluded, drawn = sample()
    b = c.boards(rec)
    out = OUT / f'{name}.jsonl'
    done = {json.loads(x)['i'] for x in out.read_text().splitlines()} if out.exists() else set()
    todo = iter([i for i in range(len(rec)) if i not in done])
    lock = threading.Lock(); t0 = time.time()

    def work():
        e = Engine()
        while time.time() - t0 < limit_s:
            with lock:
                i = next(todo, None)
            if i is None: break
            fen = c.fen(b[i], int(rec[i, 27]))
            row = dict(i=i, static=e.static(fen))
            for nodes in BUDGETS + ((DEEP,) if i % 10 == 0 else ()):
                row[str(nodes)] = e.search(fen, nodes)
            with lock:
                with open(out, 'a') as f: f.write(json.dumps(row) + '\n')
        e.send('quit')

    threads = [threading.Thread(target=work) for _ in range(workers)]
    for t in threads: t.start()
    for t in threads: t.join()
    return time.time() - t0


def main():
    import n6_leases as nl
    workers = int(sys.argv[sys.argv.index('--workers') + 1]) if '--workers' in sys.argv else 10
    limit = int(sys.argv[sys.argv.index('--limit') + 1]) if '--limit' in sys.argv else 1500
    sample()
    with nl.Lease(str(R), 'cpu_fixed', units=12, owner='claude-dfqs', note='quality scaling pilot relabel', max_hold=limit + 120, timeout=8 * 3600):
        wall = run(workers, limit)
    rows = len((OUT / 'labels.jsonl').read_text().splitlines())
    (OUT / 'pilot-run.json').write_text(json.dumps(dict(finished=time.strftime('%F %T'), workers=workers, wall_s=round(wall, 1), rows=rows,
                                                      engine=ENGINE, net=NET, options=options(), note='run alongside a 4-thread CPU test if one was active'), indent=1))
    print('pilot rows', rows, 'wall', round(wall), 's')


if __name__ == '__main__':
    main()
