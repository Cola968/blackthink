"""G4 data, one merge for all arms: g4_build.py [--test]   prepares Ram's rows (held games out, cap on |score|>600, endgame cap), merges, checks, writes pack-g4/ and the arms pack-g4-A..D (hard links). Starts no training.
A ordinary = pack-g3 + night r/s/e | B = A + weak classes (w) | C = A + Ram middlegames x3 | D = B + Ram middlegames x3 + H40 x3 + capped endgames
Ram's rows are few (about 3 %), so they count three times; without that no match could show their effect. Decided 31.12. 08:44, before any G4 result."""
import glob, io, json, os, shutil, subprocess, sys, zipfile, numpy as np
from pathlib import Path
import wdl_rule as W
C = Path(__file__).resolve().parent; os.chdir(C); T = '--test' in sys.argv; R = C / 'ram-g4'; S = C / ('g4-src-test' if T else 'g4-src'); P = C / ('pack-g4-test' if T else 'pack-g4'); Q = Path(str(P) + '.part'); rng = np.random.default_rng(20261231)
CAP, ENDS, REP = .16, 800_000, 3; held = np.array([int(x) for x in (C / 'exclude-extra/held-gids.txt').read_text().split()], np.uint64); assert len(np.unique(held)) == 4237
for d in (S, Q):
    if d.exists(): shutil.rmtree(d)      # only this program's own unfinished output
S.mkdir(); assert not P.exists(), 'pack exists already'
raw = lambda b: np.frombuffer(b, np.uint8).reshape(-1, 32); cp = lambda r: np.abs(r[:, 24:26].copy().view('<i2')[:, 0].astype(int)); gid = lambda r: r[:, 28:32].copy().view('<u4')[:, 0]; rep = {}
def put(name, parts, cap=None, most=None):
    r = np.concatenate(parts); n = len(r); r = r[~np.isin(gid(r), held)]; h = n - len(r); k = np.ones(len(r), bool); hi = np.flatnonzero(cp(r) > 600)
    if cap: m = int(cap / (1 - cap) * (len(r) - len(hi))); k[rng.permutation(hi)[m:]] = False
    if most and k.sum() > most: i = np.flatnonzero(k); k[rng.permutation(i)[most:]] = False
    r[k].tofile(S / name); rep[name] = dict(read=n, held_out=h, set_aside_by_cap=int((~k).sum()), written=int(k.sum()), over_600=round(float((cp(r[k]) > 600).mean()), 4)); print(name, rep[name], flush=True)
F = lambda p: [raw(Path(f).read_bytes()) for f in sorted(glob.glob(str(R / p)))]
z = zipfile.ZipFile(R / 'OP3700-H40-FINAL-MATCHED-AB-QUARANTINE.zip'); put('ram-h40-train.btd', [raw(z.read(n)) for n in sorted(z.namelist()) if '/H40/' in n and n.endswith('.btd')])
for q in ('20000', '10000'):
    put(f'ram-mid-n{q}-train.btd', F(f'*-train-n{q}-mid.btd'), cap=CAP); put(f'ram-end-n{q}-train.btd', F(f'*-train-n{q}-end.btd'), most=ENDS * (595445 if q == '20000' else 1081016) // 1676461); put(f'ram-n{q}-val.btd', F(f'*-val-n{q}-*.btd'))
src = [f'h40:full:{S}/ram-h40-train.btd', f'rammid:full:{S}/ram-mid-n20000-train.btd', f'rammid:full:{S}/ram-mid-n10000-train.btd', f'ramend:full:{S}/ram-end-n20000-train.btd', f'ramend:full:{S}/ram-end-n10000-train.btd', f'ramval:val:{S}/ram-n*-val.btd', 'base:base:pack-g3/t*.btd'] + [f'night:full:data4/train-{k}-*.btd' for k in 'rse'] + ['weak:full:data4/train-w-*.btd', 'tree:full:data4/train-t-*.btd'] + [f'val{k}:val:data4/val-{k}-*.btd' for k in 'rsewt']
subprocess.run([sys.executable, '-u', 'merge_g4.py', str(Q), 'g4-20261231', *src, '--workers', '1' if T else '7', *(['--limit', '20000'] if T else [])], check=True); M = json.load(open(Q / 'manifest.json'))
bad = [m['file'] for m in M['sources'] for w in m['written'].values() if m['source'] in ('weak', 'tree', 'valw', 'valt') and w['result_known']]; assert not bad, ('result known in weak/search rows', bad)
for m in M['sources']:
    if m['source'] in ('weak', 'tree') and m['written']: assert m['results_removed'] == m['read'] or 'n24000' not in m['file'], m['file']
v = subprocess.run([sys.executable, 'verify_pack.py', str(Q), str(Q / 'digests.npy')], capture_output=True, text=True, env=dict(os.environ, WORKERS='1' if T else '7')); print(v.stdout[-400:], v.stderr[-600:], flush=True); assert v.returncode == 0, 'PROTECTED ROWS IN THE PACK'
os.replace(Q, P); by = {}
for m in M['sources']:
    for w in m['written']:
        if w.startswith('t'): by.setdefault(m['source'], []).append(w)
A = dict(A=[('base', 1), ('night', 1)]); A['B'] = A['A'] + [('weak', 1)]; A['C'] = A['A'] + [('rammid', REP)]; A['D'] = A['B'] + [('rammid', REP), ('h40', REP), ('ramend', 1)]; arms = {}
for a, L in A.items():
    d = C / f'{P.name}-{a}'; d.mkdir(); c = {}
    for s, n in L:
        for i in range(n):
            for f in by.get(s, []): os.link(P / f, d / f'{Path(f).stem}-{s}-{i}.btd')
        c[s] = n * sum(M['sources'][int(f[1:-4])]['written'][f]['rows'] for f in by.get(s, []))
    arms[a] = dict(rows=sum(c.values()), **c); print('arm', a, arms[a], flush=True)
(P / 'gate.json').write_text(json.dumps(dict(protected_rows=0, ram=rep, arms=arms, totals=M['totals']), indent=1)); print('GATE PASSED, waiting for the release by hand', flush=True)
