"""regression test of the whole path of the game result: generator, both merge programs, every trainer, lock. CPU only, about a minute.   test_wdl.py            all parts (each also alone: gen | merge | train)
unknown result, real result, adjudicated result, result made up from the score, and search score 0 are kept apart everywhere"""
import collections, glob, os, shutil, subprocess, sys, tempfile, numpy as np
from pathlib import Path
os.environ['CUDA_VISIBLE_DEVICES'] = '-1'; os.environ.setdefault('THR', '1'); C = Path(__file__).resolve().parent; os.chdir(C); sys.path[:0] = [str(C), str(C / 'xl')]
import wdl_rule as W
raw = lambda f: np.fromfile(f, np.uint8).reshape(-1, 32).copy(); cp = lambda r: r[:, 24:26].copy().view('<i2')[:, 0].astype(int)


def gen(d):
    """a real run of the generator: rows of every kind, compared with the endings in its own log"""
    e = dict(os.environ, GEN_SOFT='300', GEN_WPCT='30', GEN_TREE='30', GEN_FULL='30', GEN_STARTS=str(C / 'night/weak-starts.btd')); subprocess.run([str(C / 'night/bt_gen13.exe'), str(C / 'final/candidate-g3-e04/g3-e04.bnn'), str(C / 'exclude-g4.hex'), str(d), '1000', '1', '0.04'], check=True, env=e, stdout=subprocess.DEVNULL)
    n = collections.Counter()
    for k in 'rsewt':
        for f in glob.glob(f'{d}/*-{k}-*.btd'):
            r = raw(f); w = r[:, 26]; n[k] += len(r); n[k + ' score 0'] += int((cp(r) == 0).sum())
            assert (w == 255).all() if k in 'wt' else set(w.tolist()) <= {0, 1, 2, 16, 17, 18, 33, 255}, f
    seen = collections.Counter()
    for l in open(glob.glob(f'{d}/games-*.txt')[0]):
        k, _, _, res, why, rows = l.rstrip('\n').split('|')
        for x in rows.split():
            _, stm, _, w, *_ = x.split(':'); w = int(w); v = int(res) if stm == '0' else 2 - int(res); seen[(k, why, w)] += 1
            assert w == (255 if k == 'w' or why in ('length', 'cut') else 16 + v if why.startswith('adjudicated') else 33 if why in ('repetition', 'fifty') else v), (k, why, w)
    assert n['r'] and n['s'] and n['w'] and n['t'] and n['r score 0'] + n['s score 0'] + n['t score 0'] and seen; print('generator: ok', dict(n), 'log rows', sum(seen.values()))


def made(d):
    """small raw files with known content: every kind, every result byte, scores 0 and others; rows from the validation part of the old corpus, all different"""
    a = raw('pack-g3/v05.btd')[:7000]; F = {}; a[:, 24:26] = np.where(np.arange(len(a)) % 3 == 0, 0, 431).astype('<i2')[:, None].view(np.uint8).reshape(-1, 2); a[:, 28:32] = (np.arange(len(a)) // 7).astype('<u4')[:, None].view(np.uint8).reshape(-1, 4)
    for i, (k, b) in enumerate((('r', None), ('w', 1), ('t', 1), ('d', 2), ('s', 17), ('x', 255), ('m', 2))):
        r = a[i * 1000:(i + 1) * 1000].copy()
        if b is not None: r[:, 26] = b
        if k == 'm': r[:, 31] = 0xC1   # decided rows whose file name was lost
        F[k] = r; r.tofile(d / f'train-{k}-n1.btd')
    return F


def merge(d):
    F = made(d); want = {}
    for k, r in F.items():
        for x in r: want[x[:24].tobytes() + x[27:28].tobytes()] = (k, x[24:26].tobytes(), int(x[26]))
    T = [f'{k}:old:{d}/train-{k}-*.btd' for k in F]
    subprocess.run([sys.executable, 'merge_g4.py', str(d / 'p1'), 'test', '--workers', '1', *T], check=True, stdout=subprocess.DEVNULL); subprocess.run([sys.executable, 'merge_data.py', str(d / 'p2'), *[f'{d}/train-{k}-*.btd' for k in F]], check=True, stdout=subprocess.DEVNULL)
    for p in ('p1', 'p2'):
        r = np.concatenate([raw(f) for f in glob.glob(f'{d}/{p}/*.btd')]); c = collections.Counter(); kn = W.known(r)
        for x, y in zip(r, kn):
            k, s, w = want[x[:24].tobytes() + x[27:28].tobytes()]; c[k] += 1; assert x[24:26].tobytes() == s, 'search score changed'; assert (y and x[26] == w) if k in 'rs' else (not y and x[26] == 255), (k, w, x[26])
        assert min(c[k] for k in F) > 900 and (cp(r[~kn]) == 0).any(), c; print(f'merge {p}: ok, rows kept', dict(c))


def train(d):
    import torch, train_a4 as A, train_thr as T, importlib; torch.set_num_threads(1); torch.manual_seed(1)
    r = torch.from_numpy(raw('pack-g3/v05.btd')[:3000]); dec = torch.from_numpy(raw('pack-g3/v03.btd')[:300]); assert not torch.cuda.is_available() and W.known(r).all() and not W.known(dec).any()
    import xl as X, nnue_train_masked as N, train_pk as K
    def row(sc, w, i=7): z = r[:1].clone(); z[0, 24] = sc & 255; z[0, 25] = (sc >> 8) & 255; z[0, 26] = w; z[0, 28:32] = torch.tensor(list(i.to_bytes(4, 'little')), dtype=torch.uint8); return z
    s = lambda c: 1 / (1 + np.exp(-c / 400)); L = .15
    for sc, w, i, res in ((0, 1, 7, .5), (500, 1, 7, .5), (0, 2, 7, 1.), (0, 0, 7, 0.), (500, 17, 7, .5), (200, 33, 7, .5), (-300, 18, 7, 1.), (0, 255, 7, None), (500, 255, 7, None), (900, 2, 0xC0000005, None), (500, 77, 7, None)):
        z = row(sc, w, i); t = s(sc) if res is None else s(sc) * (1 - L) + res * L; *_, c, v = A.decode(z); a, b, ok = X.target(z); got = [A.mix(c, v, L).item(), torch.where(ok, a * (1 - L) + b * L, a).item(), N.targets(N.decode(z, 1, 0), L).item()]; assert max(abs(g - t) for g in got) < 1e-5, (sc, w, got, t); assert bool(W.known(z)) == (res is not None)
    u = r[:800].clone(); u[:, 26] = 255; v = u.clone(); v[:, 26] = 99; mixed = torch.cat([r[:500], dec, u])
    for n, net, M in (('train_a4', A.Net(64), A), ('train_thr', T.Net(64), T), ('train_pk', K.Net(64), K)):
        f = lambda q, l: M.loss_of(net, q, l).item(); assert f(u, L) == f(u, 0.) == f(v, L) == f(r[:800], 0.) != f(r[:800], L); g = torch.autograd.grad(M.loss_of(net, mixed, L), list(net.parameters()), allow_unused=True); assert all(torch.isfinite(x).all() for x in g if x is not None); print(n + ': ok')
    P = d / 'pk'; P.mkdir(); q = u.numpy().copy(); q.tofile(P / 't0.btd'); q[:, 26] = 1; q[:, 31] = 0xC1; Q = d / 'pd'; Q.mkdir(); q.tofile(Q / 't0.btd')   # same rows, once unknown and once with a made-up result: the trained weights must be equal
    A.R.require = lambda lam: None; W_ = []
    for i, (p, lam) in enumerate(((P, L), (Q, L), (P, 0.))):
        import argparse; torch.set_default_device('cpu'); o = argparse.Namespace(kind='ctl768', out=str(d / f'o{i}'), pack=str(p), exam=[str(P / 't0.btd')], steps=3, batch=128, micro=1, lr=1e-3, reg=0., lam=lam, seed=1); so = sys.stdout; sys.stdout = open(os.devnull, 'w'); X.train(o); sys.stdout = so; W_.append(torch.load(d / f'o{i}/teacher.pt', weights_only=True)['model'])
    assert all(torch.equal(W_[0][k], W_[j][k]) for j in (1, 2) for k in W_[0]); print('xl: ok, made-up results have no influence on the weights'); print('nnue_train_masked: ok')
    if not W.RELEASE.exists():
        for c in (['train_a4.py', '--out', str(d / 'z'), '--lam', '0.1'], ['train_thr.py', '--out', str(d / 'z'), '--lam', '0.1'], ['train_pk.py', '--out', str(d / 'z'), '--lam', '0.1'], ['xl/xl.py', 'train', 'ctl768', str(d / 'z'), '--pack', str(P), '--exam', 'x', '--lam', '0.1'], ['nnue_train_masked.py', '--pack', str(P), '--out', str(d / 'z'), '--wdl-lambda', '0.1']):
            x = subprocess.run([sys.executable, *c], capture_output=True, text=True); assert x.returncode and 'LOCKED' in x.stderr, (c, x.stderr[-300:])
        print('lock: ok, five trainers refuse a result share')


if __name__ == '__main__':
    for n in sys.argv[1:] or ('gen', 'merge', 'train'):
        with tempfile.TemporaryDirectory() as t: dict(gen=gen, merge=merge, train=train)[n](Path(t))
    print('PASSED', *(sys.argv[1:] or ('gen', 'merge', 'train')))
