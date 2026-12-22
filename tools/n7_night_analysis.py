#!/usr/bin/env python3
"""Unattended data analyses (owner 2026-12-22): read-only, 1 thread, idle priority, core 7, block-wise (< 2 GB). Pauses while a TIMED test
(cpu_tc for a --tc job) or an export holds the machine; runs beside fixed-node matches. Every task writes its own result file in
gen2-run/n7/data-audit and is skipped when that exists (resumable). No training, no engine, no GPU, no temporary data."""
import os
os.environ['OMP_NUM_THREADS'] = os.environ['MKL_NUM_THREADS'] = os.environ['OPENBLAS_NUM_THREADS'] = '1'
import ctypes, glob, json, sys, time
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).parent))
from n7_data_audit import hashes
W = Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work'); R = W / 'gen2-run'; O = R / 'n7/data-audit'; O.mkdir(exist_ok=True); BLOCK = 1_000_000
def L(m): open(O / 'run.log', 'a', encoding='utf-8').write(time.strftime('%F %T ') + m + '\n')
def timed_test_running():
    """a lease that needs a quiet machine: cpu_tc, unless it is a fixed-node night job"""
    for f in (R / 'leases').glob('cpu_tc.*.json'):
        try: d = json.loads(f.read_text())
        except Exception: return True
        if time.time() - d.get('hb', 0) > 300: continue
        if d.get('owner') == 'night-tc':
            jobs = {j['id']: j for j in (json.loads(l) for l in (R / 'pipeline/night.jsonl').read_text(encoding='utf-8').splitlines() if l.strip())}
            if 'nodes' in jobs.get(d.get('note'), {}): continue
        return True
    return False
def gate():
    told = False
    while timed_test_running() or (O / 'STOP').exists():
        if not told: L('paused (timed test or export running)'); told = True
        time.sleep(30)
    if told: L('resumed')
def quiet_process():
    k = ctypes.windll.kernel32; h = ctypes.c_void_p(-1)
    k.SetPriorityClass(h, 0x40); k.SetProcessAffinityMask(h, ctypes.c_size_t(0xC000))   # idle class, logical 14/15
def neighbours(occ): d = occ[1:] ^ occ[:-1]; return int((np.unpackbits(d.view(np.uint8).reshape(len(d), 8), axis=1).sum(1) <= 6).sum())
def file_stats(path):
    """one shard: all distributions; returns (stats, sorted hashes)"""
    a = np.memmap(path, dtype=np.uint8, mode='r').reshape(-1, 32); n = len(a); H = np.empty(n, dtype=np.uint64)
    pieces = np.zeros(33, np.int64); score = np.zeros(4, np.int64); wdl = np.zeros(4, np.int64); queens = np.zeros(3, np.int64); stm = near = 0
    for s in range(0, n, BLOCK):
        gate(); b = np.array(a[s:s + BLOCK]); occ = b[:, :8].copy().view(np.uint64).reshape(-1)
        cnt = np.unpackbits(b[:, :8], axis=1).sum(1).astype(np.int64); pieces += np.bincount(cnt, minlength=33)[:33]; H[s:s + len(b)] = hashes(b)
        v = b[:, 24].astype(np.int32) | (b[:, 25].astype(np.int32) << 8); v = np.abs(np.where(v >= 32768, v - 65536, v))
        score += np.bincount(np.digitize(v, [51, 201, 601]), minlength=4); wdl += np.bincount(np.minimum(b[:, 26], 3), minlength=4); stm += int(b[:, 27].sum())
        nib = np.stack([b[:, 8:24] & 15, b[:, 8:24] >> 4], axis=-1).reshape(len(b), 32); used = np.arange(32) < cnt[:, None]
        q = (((nib % 6) == 4) & used).sum(1); queens += np.bincount(np.minimum(q, 2), minlength=3)
        near += neighbours(occ)
    boundaries = n - near - 1
    H.sort()
    uniq = int(1 + np.count_nonzero(H[1:] != H[:-1]))
    st = dict(rows=n, unique=uniq, duplicate_share=round(1 - uniq / n, 6), neighbours_related_share=round(near / max(n - 1, 1), 4), estimated_games=boundaries + 1, estimated_samples_per_game=round(n / (boundaries + 1), 1),
              phase_opening_ge26=round(float(pieces[26:].sum() / n), 4), phase_middlegame_14_25=round(float(pieces[14:26].sum() / n), 4), phase_endgame_le13=round(float(pieces[:14].sum() / n), 4),
              queens_0=round(float(queens[0] / n), 4), queens_1=round(float(queens[1] / n), 4), queens_2plus=round(float(queens[2] / n), 4),
              abs_cp_le50=round(float(score[0] / n), 4), abs_cp_51_200=round(float(score[1] / n), 4), abs_cp_201_600=round(float(score[2] / n), 4), abs_cp_gt600=round(float(score[3] / n), 4),
              result_codes=[int(x) for x in wdl], black_to_move=round(stm / n, 4))
    return st, H
def members(sorted_big, probe):
    """how many of the (sorted, possibly repeated) probe values occur in sorted_big; block-wise"""
    c = 0
    for s in range(0, len(probe), BLOCK):
        p = probe[s:s + BLOCK]; i = np.minimum(np.searchsorted(sorted_big, p), len(sorted_big) - 1); c += int((sorted_big[i] == p).sum())
    return c
def audit_pool(name):
    out = O / f'pool-{name}.json'
    if out.exists(): return
    pack = R / name; man = json.loads((pack / 'manifest.json').read_text()); res = {'pack': name, 'files': {}}; train, val = {}, {}
    for f in man['files']:
        L(f"{name}: {f['file']}"); st, H = file_stats(pack / f['file']); res['files'][f['file']] = dict(st, split=f['split']); (train if f['split'] == 'train' else val)[f['file']] = H
    gate(); T = np.concatenate(list(train.values())); T.sort(); uniq = int(1 + np.count_nonzero(T[1:] != T[:-1]))
    res['train_total'] = dict(rows=len(T), unique=uniq, duplicate_share=round(1 - uniq / len(T), 6))
    res['train_cross_file_overlap'] = {f'{a} in {b}': round(members(train[b], train[a]) / len(train[a]), 5) for a in train for b in train if a < b}
    res['validation_rows_also_in_train'] = {k: round(members(T, H) / len(H), 5) for k, H in val.items()}
    out.write_text(json.dumps(res, indent=1)); L(f'{name}: done')
def overfit_history():
    out = O / 'overfit-history.json'
    if out.exists(): return
    res = {}
    for f in sorted(glob.glob(str(R / '*/metrics.jsonl')) + glob.glob(str(R / 'n7/*/*/metrics.jsonl')) + glob.glob(str(R / 'n7/*/metrics.jsonl'))):
        va = {}
        for line in open(f, encoding='utf-8', errors='replace'):
            if '"val_loss"' in line:
                x = json.loads(line); va[x['epoch']] = x['val_loss']
        if len(va) < 3: continue
        best = min(va, key=va.get); last = max(va)
        res[str(Path(f).parent.relative_to(R))] = dict(epochs=last, best_epoch=best, best=va[best], last=va[last], worsening_pct=round(100 * (va[last] / va[best] - 1), 3))
    out.write_text(json.dumps(res, indent=1)); L(f'overfit history: {len(res)} runs')
def main():
    lock = O / 'analysis.pid'
    try:
        h = ctypes.windll.kernel32.OpenProcess(0x1000, False, int(lock.read_text()))
        if h: ctypes.windll.kernel32.CloseHandle(h); return 0
    except (OSError, ValueError): pass
    lock.write_text(str(os.getpid())); quiet_process(); L('start')
    tasks = [('overfit history', overfit_history)] + [(n, lambda n=n: audit_pool(n)) for n in ('pack-auto-16-train-p4', 'pack-auto-16-train-p2', 'pack-auto-14-train-p4', 'pack-auto-13-train-p4', 'pack-auto-12-train-p4')]
    for name, t in tasks:
        try: gate(); t()
        except Exception as e: L(f'{name}: FAILED {e!r}')
    L('all tasks done'); return 0
if __name__ == '__main__': sys.exit(main())
