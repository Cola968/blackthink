"""Disagreement pilot, STAGE 1 (selection -> relabel -> label-change analysis). NO training. Everything on existing own data (Gen14 pool pack-auto-14-train-p4, 56.70M rows), no new self-play.
 select : 2,000,000 candidate rows (seed 20261221, uniform over the pool; the pool is QC-clean: hold-out/audit keys, the 50k reference positions and blunder suites are excluded by the pack QC, excluded-keys hash identical
          in all generations). Nets: a10w, a12c0, a13c0, a14c0 (BT-A2) and Mirror AVG3 (BT-A3), QAT forward on GPU (what the engine computes). Disagreement = std of the 5 win probabilities sigmoid(out).
          D = top 200,000 by disagreement; R = 200,000 uniform from the REMAINING candidates (same candidate distribution, disjoint from D).
 relabel: blackthink 0.6.0 (frozen exe) + Gen13 c0 net, 25,000 nodes, 1 thread/engine, Hash 16, ucinewgame per position, FEN from the record (no castling/ep/halfmove info, like the rescore tool). Mate results are NOT stored
          (project rule: mate scores are dropped) -> original label kept and counted. Resumable per chunk.
 analyse: label-change statistics D vs R (see n7_disagree_analysis in this file).
Waits for the benchmark gate; relabel uses cpu_fixed 12 units (daytime only; never 22:20-09:00)."""
import datetime, json, hashlib, subprocess, sys, time, threading
import numpy as np
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
W = Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work'); R = W / 'gen2-run'; sys.path.insert(0, str(W / 'bt-nr/tools'))
from n6_leases import Lease
from bench_gate import wait_for_benchmarks
P = R / 'n7/pilot'; P.mkdir(parents=True, exist_ok=True); POOL = R / 'pack-auto-14-train-p4'
EXE = R / 'release-public-060/Blackthink-0.6.0-Windows-x64/blackthink.exe'; NET = R / 'champions/h512-a13c0.bnn'; NODES = 25000; N_CAND = 2_000_000; N_SEL = 200_000; SEED = 20261221; WORKERS = 12
def log(m): (P / 'stage1.log').open('a').write(time.strftime('%F %T ') + m + '\n')
def pool_rows():
    parts = [np.memmap(POOL / f'p{i}-train.btd', dtype=np.uint8, mode='r').reshape(-1, 32) for i in range(5)]
    return parts, np.cumsum([0] + [len(p) for p in parts])
def get_rows(parts, cum, idx):
    out = np.empty((len(idx), 32), np.uint8); fi = np.searchsorted(cum, idx, side='right') - 1
    for f in range(5):
        m = fi == f
        if m.any(): out[m] = parts[f][idx[m] - cum[f]]
    return out
def score_of(rec):
    s = rec[:, 24].astype(np.int32) | (rec[:, 25].astype(np.int32) << 8); return np.where(s >= 32768, s - 65536, s)
# ---------------------------------------------------------------- select
def select():
    if (P / 'sel_D.npy').exists(): return
    import torch; sys.path.insert(0, str(W / 'bt-nr/tools')); import nnue_train as T
    parts, cum = pool_rows(); total = int(cum[-1]); rng = np.random.RandomState(SEED); cand = np.sort(rng.choice(total, N_CAND, replace=False)); rec = get_rows(parts, cum, cand)
    nets = [('a10w', R / 'champions/h512-a10w-best.pt', 2), ('a12c0', R / 'champions/h512-a12c0-best.pt', 2), ('a13c0', R / 'champions/h512-a13c0-best.pt', 2), ('a14c0', R / 'h512-a14c0/best.pt', 2), ('mirror-avg3', R / 'h512-n7a-g14m/avg3.pt', 3)]
    dev = 'cuda' if torch.cuda.is_available() else 'cpu'; probs = np.zeros((len(nets), N_CAND), np.float32)
    for ni, (name, ck, arch) in enumerate(nets):
        net = T.BTNet(512, 0, qat=True, arch=arch, scheme=1); net.load_state_dict(torch.load(ck, map_location='cpu', weights_only=True)['model']); net.to(dev).eval()
        with torch.no_grad():
            for i in range(0, N_CAND, 65536):
                d = T.decode(torch.from_numpy(rec[i:i + 65536]).to(dev), arch=arch, scheme=1, need_classical=False)
                probs[ni, i:i + 65536] = torch.sigmoid(net(d['f_stm'], d['f_nstm'], d['bucket'], qat=True)).float().cpu().numpy()
        log(f'select: net {name} evaluated')
    dis = probs.std(0); order = np.argsort(-dis, kind='stable'); D = order[:N_SEL]; rest = order[N_SEL:]; Rr = np.sort(np.random.RandomState(SEED + 1).choice(rest, N_SEL, replace=False)); D = np.sort(D)
    np.save(P / 'cand_idx.npy', cand); np.save(P / 'cand_dis.npy', dis); np.save(P / 'cand_probs.npy', probs); np.save(P / 'sel_D.npy', cand[D]); np.save(P / 'sel_R.npy', cand[Rr]); np.save(P / 'sel_D_pos.npy', D); np.save(P / 'sel_R_pos.npy', Rr)
    meta = {'seed': SEED, 'pool': str(POOL), 'candidates': N_CAND, 'selected_each': N_SEL, 'nets': [n[0] for n in nets], 'disagreement': 'std of 5 sigmoid(out)', 'D_dis_min': float(dis[D].min()), 'dis_median_all': float(np.median(dis)), 'net_shas': {n[0]: hashlib.sha256(Path(n[1]).read_bytes()).hexdigest() for n in nets}}
    (P / 'meta.json').write_text(json.dumps(meta, indent=1)); log('select done ' + json.dumps({k: meta[k] for k in ('D_dis_min', 'dis_median_all')}))
# ---------------------------------------------------------------- relabel
PIECES = 'PNBRQKpnbrqk'
def fen_of(r):
    occ = int.from_bytes(bytes(r[:8]), 'little'); nib = bytes(r[8:24]); sqs = [s for s in range(64) if occ >> s & 1]; board = {}
    for k, s in enumerate(sqs): c = (nib[k // 2] >> (4 * (k % 2))) & 15; board[s] = PIECES[(c // 6) * 6 + (c % 6)]
    rows = []
    for rk in range(7, -1, -1):
        e = 0; row = ''
        for f in range(8):
            p = board.get(rk * 8 + f)
            if p is None: e += 1
            else: row += (str(e) if e else '') + p; e = 0
        rows.append(row + (str(e) if e else ''))
    return '/'.join(rows) + (' w' if r[27] == 0 else ' b') + ' - - 0 1'
def selfcheck(parts, cum):
    import chess
    rec = get_rows(parts, cum, np.arange(0, 2000) * 1000)
    for r in rec:
        b = chess.Board(fen_of(r)); assert int(b.occupied) == int.from_bytes(bytes(r[:8]), 'little') and b.turn == (r[27] == 0)
class Eng:
    def __init__(s):
        s.p = subprocess.Popen([str(EXE)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, bufsize=1)
        s.tx('uci'); s.wait('uciok'); s.tx(f'setoption name EvalFile value {NET}'); s.tx('setoption name Hash value 16'); s.tx('isready'); s.wait('readyok')
    def tx(s, c): s.p.stdin.write(c + '\n'); s.p.stdin.flush()
    def wait(s, tok):
        while True:
            l = s.p.stdout.readline()
            if not l: raise RuntimeError('engine died')
            if l.startswith(tok): return l
    def label(s, fen):
        s.tx('ucinewgame'); s.tx(f'position fen {fen}'); s.tx(f'go nodes {NODES}'); last = None; nodes = 0
        while True:
            l = s.p.stdout.readline()
            if not l: raise RuntimeError('engine died')
            if l.startswith('info') and ' score ' in l and 'lowerbound' not in l and 'upperbound' not in l: last = l.split()
            if l.startswith('bestmove'): break
        if last is None: return 0, 1, 0, 0
        t = last.index('score'); kind, val = last[t + 1], int(last[t + 2]); dep = int(last[last.index('depth') + 1]); nd = int(last[last.index('nodes') + 1]) if 'nodes' in last else 0
        return (0, 1, dep, nd) if kind == 'mate' else (val, 0, dep, nd)
def relabel(name, parts, cum):
    idx = np.load(P / f'sel_{name}.npy'); CH = 500; chunks = [(i, min(i + CH, len(idx))) for i in range(0, len(idx), CH)]; out = P / f'relabel_{name}'; out.mkdir(exist_ok=True); tl = threading.local(); engs = []
    def work(c):
        f = out / f'c{c[0]:07d}.npy'
        if f.exists(): return 0
        if not hasattr(tl, 'e'): tl.e = Eng(); engs.append(tl.e)
        rec = get_rows(parts, cum, idx[c[0]:c[1]]); res = np.array([tl.e.label(fen_of(r)) for r in rec], dtype=np.int64); np.save(f, res); return len(res)
    t0 = time.time()
    with ThreadPoolExecutor(WORKERS) as ex: done = sum(ex.map(work, chunks))
    for e in engs:
        try: e.tx('quit')
        except Exception: pass
    log(f'relabel {name}: {done} new positions in {time.time() - t0:.0f} s (workers {WORKERS})')
def main():
    wait_for_benchmarks()
    parts, cum = pool_rows(); selfcheck(parts, cum); log('FEN self-check ok (2000 rows)')
    with Lease(R, 'cpu_fixed', owner='claude-pilot-select', note='disagreement selection (GPU forward, 1 CPU unit)', units=1, max_hold=2 * 3600, timeout=48 * 3600): select()
    t0 = time.time()
    with Lease(R, 'cpu_fixed', owner='claude-pilot-relabel', note='disagreement/random relabel 2x200k @25k nodes', units=WORKERS, max_hold=4 * 3600, timeout=48 * 3600):
        for n in ('D', 'R'): relabel(n, parts, cum)
    (P / 'throughput.json').write_text(json.dumps({'wall_seconds': round(time.time() - t0), 'positions': 2 * N_SEL, 'nodes_per_position': NODES, 'nominal_nodes': 2 * N_SEL * NODES, 'workers': WORKERS}))
    subprocess.run([sys.executable, str(W / 'bt-nr/tools/n7_disagree_analysis.py')], check=False)
if __name__ == '__main__': main()
