#!/usr/bin/env python3
"""Label quality check (owner 2026-12-22): how close are (a) our 2,500-node search labels and (b) static network teachers to DEEP searches?
Sealed set: 20,000 positions from VALIDATION shards of several generations (never training there), no calibration games. Positions where a
king still stands on its home square are skipped (BTDATA1 has no castling rights). Positions also found in the current training pool are
dropped. Reference: 200,000 nodes, net Mirror AVG3 (not fully independent: same engine family - stated in the report).
Strata: endgame (non-pawn material <= 13) / middlegame; tactical = side to move in check or the reference best move is a capture."""
import hashlib, json, subprocess, sys, threading, time
from pathlib import Path
import numpy as np, chess
W = Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work'); R = W / 'gen2-run'; N = R / 'n7'; O = N / 'label-quality'; O.mkdir(exist_ok=True)
sys.path.insert(0, str(W / 'bt-nr/tools')); from n6_leases import Lease
ENGINE = str(R / 'fastcheck/build-MD/blackthink.exe'); NET = str(N / 'h512-n7a-g14m-avg3.bnn'); NODES = 200000; COUNT = 20000; NOWIN = 0x08000000
PACKS = ['pack-auto-12-train', 'pack-auto-13-train', 'pack-auto-14-train', 'pack-auto-16-train']; POOL = 'pack-auto-16-train-p4'
def L(m): open(O / 'run.log', 'a', encoding='utf-8').write(time.strftime('%F %T ') + m + '\n')
def board(r):
    occ = int.from_bytes(bytes(r[:8]), 'little'); b = chess.Board(None); i = 0
    for sq in range(64):
        if occ >> sq & 1:
            code = (r[8 + i // 2] >> (4 * (i & 1))) & 15; i += 1
            b.set_piece_at(sq, chess.Piece(code % 6 + 1, code // 6 == 0))
    b.turn = r[27] == 0
    return b
def keys(a):   # occupancy + pieces + side to move
    k = np.concatenate([a[:, :24], a[:, 27:28]], axis=1)
    return np.frombuffer(np.ascontiguousarray(k).tobytes(), dtype='V25')
def sample():
    out = O / 'set.npy'
    if out.exists(): return np.load(out)
    rng = np.random.default_rng(20261222); cand = []
    for p in PACKS:
        man = R / p / 'manifest.json'
        if not man.exists(): continue
        for f in json.loads(man.read_text()).get('files', []):
            if f['split'] == 'validation':
                a = np.memmap(R / p / f['file'], dtype=np.uint8, mode='r').reshape(-1, 32)
                cand.append(np.array(a[np.sort(rng.choice(len(a), min(len(a), 15000), replace=False))]))
    a = np.concatenate(cand); _, u = np.unique(keys(a), return_index=True); a = a[np.sort(u)]; a = a[rng.permutation(len(a))]
    ok = []
    for r in a:
        b = board([int(x) for x in r])
        if b.is_valid() and b.king(chess.WHITE) != chess.E1 and b.king(chess.BLACK) != chess.E8: ok.append(r)
        if len(ok) >= int(COUNT * 1.1): break
    a = np.array(ok); k = keys(a); hit = np.zeros(len(a), bool)
    for f in json.loads((R / POOL / 'manifest.json').read_text())['files']:
        if f['split'] == 'train':
            t = np.memmap(R / POOL / f['file'], dtype=np.uint8, mode='r').reshape(-1, 32)
            for i in range(0, len(t), 2_000_000): hit |= np.isin(k, keys(np.array(t[i:i + 2_000_000])))
    L(f'candidates {len(a)}, also in the training pool: {int(hit.sum())}'); a = a[~hit][:COUNT]
    np.save(out, a); (O / 'set.sha256').write_text(hashlib.sha256(out.read_bytes()).hexdigest()); return a
def label(a, workers=12):
    out = O / 'reference.jsonl'; done = {json.loads(l)['i'] for l in out.read_text().splitlines()} if out.exists() else set()
    todo = [i for i in range(len(a)) if i not in done]; lock = threading.Lock()
    def work(w):
        p = subprocess.Popen([ENGINE], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1, creationflags=NOWIN | 0x4000)
        def tx(s): p.stdin.write(s + '\n'); p.stdin.flush()
        tx(f'setoption name EvalFile value {NET}'); tx('setoption name Hash value 32')
        for i in todo[w::workers]:
            b = board([int(x) for x in a[i]]); tx('ucinewgame'); tx('position fen ' + b.fen()); tx(f'go nodes {NODES}'); score = None
            while True:
                l = p.stdout.readline()
                if not l or l.startswith('bestmove'): break
                if ' score ' in l:
                    s = l.split(' score ')[1].split(); score = int(s[1]) if s[0] == 'cp' else (30000 if int(s[1]) > 0 else -30000)
            bm = l.split()[1] if l else '0000'
            if score is None or bm == '0000': continue
            with lock: open(out, 'a').write(json.dumps({'i': i, 'cp': score, 'capture': b.is_capture(chess.Move.from_uci(bm)), 'check': b.is_check()}) + '\n')
        tx('quit')
    ts = [threading.Thread(target=work, args=(w,)) for w in range(workers)]; [t.start() for t in ts]; [t.join() for t in ts]
def report(a):
    import torch, nnue_train as nt
    ref = {j['i']: j for j in map(json.loads, (O / 'reference.jsonl').read_text().splitlines())}; idx = np.array(sorted(ref)); rec = a[idx]
    cp = np.array([ref[i]['cp'] for i in idx], float); sig = lambda x: 1 / (1 + np.exp(-np.clip(x, -32000, 32000) / 400))
    label2500 = (rec[:, 24].astype(np.int32) | rec[:, 25].astype(np.int32) << 8); label2500 = np.where(label2500 >= 32768, label2500 - 65536, label2500).astype(float)
    preds = {'search label (2500 nodes, as stored)': label2500}
    for name, ck in (('static a16c0 (H512, A2)', R / 'champions/h512-a16c0-best.pt'),):
        net = nt.BTNet(512, 6, arch=2, scheme=1); net.load_state_dict(torch.load(ck, map_location='cpu', weights_only=False)['model']); net.eval()
        with torch.inference_mode():
            d = nt.decode(torch.from_numpy(np.array(rec)), 2, 1, need_classical=False); preds[name] = (net(d['f_stm'], d['f_nstm'], d['bucket'], qat=False) * 400).numpy().astype(float)
    npm = np.array([sum({2: 3, 3: 3, 4: 5, 5: 9}.get(p.piece_type, 0) for p in board([int(x) for x in r]).piece_map().values()) for r in rec])
    tact = np.array([ref[i]['capture'] or ref[i]['check'] for i in idx])
    md = ['# Label quality vs 200k-node reference', '', f'{len(idx)} positions. Error = mean squared difference of sigmoid(cp/400); lower is closer. Reference shares the engine family.', '', '| predictor | all | endgame | middlegame | tactical | quiet |', '|---|---:|---:|---:|---:|---:|']
    for name, p in preds.items():
        e = (sig(p) - sig(cp)) ** 2
        md.append('| ' + name + ' | ' + ' | '.join(f'{e[m].mean():.5f}' if m.any() else '-' for m in (np.ones(len(e), bool), npm <= 13, npm > 13, tact, ~tact)) + ' |')
    (O / 'REPORT.md').write_text('\n'.join(md), encoding='utf-8')
if __name__ == '__main__':
    with Lease(R, 'cpu_fixed', units=12, owner='claude-label-quality', note='label quality: sealed set + deep reference', max_hold=3600, timeout=24 * 3600):
        a = sample(); L(f'sealed set {len(a)}'); label(a); report(a); L('done')
