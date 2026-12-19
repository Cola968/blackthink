#!/usr/bin/env python3
"""Controlled interference benchmark: how much does concurrent GPU training slow down CPU engine tests?  (decision basis for lease rules cpu_tc / cpu_fixed vs gpu_train)

Design (alternating blocks, same machine, same engine/net/positions, nothing else running):
  B  idle baseline   : 4 parallel single-thread engines search 12 FENs ('go movetime 3000'), then the same 12 FENs fixed-node ('go nodes N' x reps)
  G  GPU training    : the production training command of the orchestrator (tools/nnue_train.py, same dataloader flags, small --stop-after-steps budget, below-normal
                       like the orchestrator's children) runs on an existing pack while the identical engine block is measured; the training tree is killed after the block
  order  B G B G ... B   (blocks pairs, at least 3 G and 4 B blocks by default 3 pairs)
Measured per search: nps from the engine's last info line (time test) and nodes / wall-seconds (fixed-node test). Sampled every 5 s: CPU %, GPU %, GPU power, GPU temperature.
Statistics: mean / median / SD per condition, relative loss = 1 - stat(G)/stat(B) with a two-level bootstrap (resample blocks, then searches inside a block) 95 % interval.
Verdict rules (owner): TC tests (3+0.03 / 10+0.1) may overlap with GPU training only if median NPS loss < 2 % and CI upper bound < 4 %;
fixed-node tests only if loss < 5 % (median and CI upper bound).  Any invalid G block (training not running / GPU idle) makes the verdict INCONCLUSIVE.

Safety: refuses to run while ANY lease holder (alive pid), legacy ctl9/RUNNING holder or live orchestrator child exists; takes an exclusive cpu_tc lease (+ ctl9 mirror) for its
whole duration; GPU load only with --i-have-owner-approval-for-gpu. It never touches the orchestrator, never kills anything but the training process it started itself (by pid).
Usage: python n6_interference_bench.py --root <gen2-run> --engine <exe> --net <bnn> --pack <existing pack dir> --out-dir <dir> --i-have-owner-approval-for-gpu
       python n6_interference_bench.py --selftest        (statistics on synthetic numbers only; starts nothing)"""
import argparse, ctypes, hashlib, json, math, os, random, re, statistics, subprocess, sys, threading, time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

BELOW = 0x00004000; NEWGRP = 0x00000200; NOWIN = 0x08000000
FENS = [
    'rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1',
    'r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1',
    '8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1',
    'r3k2r/Pppp1ppp/1b3nbN/nP6/BBP1P3/q4N2/Pp1P2PP/R2Q1RK1 w kq - 0 1',
    'rnbq1k1r/pp1Pbppp/2p5/8/2B5/8/PPP1NnPP/RNBQK2R w KQ - 1 8',
    'r4rk1/1pp1qppp/p1np1n2/2b1p1B1/2B1P1b1/P1NP1N2/1PP1QPPP/R4RK1 w - - 0 10',
    'r1bqkb1r/pppp1ppp/2n2n2/4p3/2B1P3/5N2/PPPP1PPP/RNBQK2R w KQkq - 4 4',
    'rnbqkb1r/pp2pppp/3p1n2/8/3NP3/8/PPP2PPP/RNBQKB1R w KQkq - 0 5',
    '8/5pk1/6p1/8/8/6P1/5PK1/8 w - - 0 1',
    'r2q1rk1/pp2bppp/2n1pn2/3p4/2PP4/2N1PN2/PP2BPPP/R1BQ1RK1 w - - 0 9',
    '8/8/4k3/8/2K1P3/8/8/8 w - - 0 1',
    'r1b2rk1/2q1bppp/p2p1n2/np2p3/3PP3/2N1BN2/PPQ1BPPP/R4RK1 w - - 0 12',
]
TC_MEDIAN_MAX, TC_UPPER_MAX = 2.0, 4.0          # % loss, time-control tests
FIXED_MEDIAN_MAX, FIXED_UPPER_MAX = 5.0, 5.0    # % loss, fixed-node tests


# ---------------------------------------------------------------- statistics (pure, unit-tested)
def describe(vals):
    v = [float(x) for x in vals]
    if not v: return {'n': 0, 'mean': None, 'median': None, 'sd': None}
    return {'n': len(v), 'mean': statistics.fmean(v), 'median': statistics.median(v), 'sd': statistics.stdev(v) if len(v) > 1 else 0.0}


def _stat(vals, stat): return statistics.median(vals) if stat == 'median' else statistics.fmean(vals)


def _resample(blocks, rng):
    out = []
    for _ in blocks:
        b = blocks[rng.randrange(len(blocks))]  # level 1: pick a block (with replacement)
        out.extend(b[rng.randrange(len(b))] for _ in b)  # level 2: resample the searches of that block
    return out


def rel_loss(base_blocks, test_blocks, stat='median', n_boot=4000, seed=20261219, conf=0.95):
    """Relative loss in PERCENT of `test` against `base` (positive = test slower): 100*(1 - stat(test)/stat(base)); two-level bootstrap interval."""
    base = [x for b in base_blocks for x in b]; test = [x for b in test_blocks for x in b]
    if not base or not test: return {'loss_pct': None, 'lo_pct': None, 'hi_pct': None, 'n_boot': 0}
    point = 100.0 * (1.0 - _stat(test, stat) / _stat(base, stat))
    rng = random.Random(seed); bs = []
    bb = [b for b in base_blocks if b]; tb = [b for b in test_blocks if b]
    for _ in range(n_boot):
        bs.append(100.0 * (1.0 - _stat(_resample(tb, rng), stat) / _stat(_resample(bb, rng), stat)))
    bs.sort(); a = (1 - conf) / 2
    return {'loss_pct': point, 'lo_pct': bs[int(a * (len(bs) - 1))], 'hi_pct': bs[int(round((1 - a) * (len(bs) - 1)))], 'n_boot': n_boot, 'stat': stat}


def verdict(loss, median_max, upper_max, label):
    """loss = dict from rel_loss (median based). Allowed only if median loss < median_max and the CI upper bound < upper_max."""
    if loss.get('loss_pct') is None: return {'label': label, 'overlap_allowed': None, 'text': 'no data'}
    ok = loss['loss_pct'] < median_max and loss['hi_pct'] < upper_max
    return {'label': label, 'overlap_allowed': ok, 'median_loss_pct': round(loss['loss_pct'], 3), 'ci_upper_pct': round(loss['hi_pct'], 3),
            'rule': f'{label} tests may overlap with GPU training only if median NPS loss < {median_max:g} % and CI upper bound < {upper_max:g} %',
            'text': ('ALLOWED' if ok else 'NOT ALLOWED') + f' (median loss {loss["loss_pct"]:.2f} %, 95 % CI [{loss["lo_pct"]:.2f}, {loss["hi_pct"]:.2f}] %)'}


def analyse(blocks, n_boot=4000, seed=20261219):
    """blocks: [{'cond': 'idle'|'gpu', 'valid': bool, 'nps': [...], 'nodes_per_s': [...]}] -> full result dict (statistics + verdicts)."""
    res = {'conditions': {}, 'loss': {}, 'verdict': {}}
    for cond in ('idle', 'gpu'):
        bl = [b for b in blocks if b['cond'] == cond]
        res['conditions'][cond] = {'blocks': len(bl), 'nps': describe([x for b in bl for x in b['nps']]), 'nodes_per_s': describe([x for b in bl for x in b['nodes_per_s']]),
                                   'block_median_nps': [statistics.median(b['nps']) if b['nps'] else None for b in bl]}
    inval = [i for i, b in enumerate(blocks) if not b.get('valid', True)]
    pick = lambda cond, key: [b[key] for b in blocks if b['cond'] == cond]
    res['loss']['tc_median'] = rel_loss(pick('idle', 'nps'), pick('gpu', 'nps'), 'median', n_boot, seed)
    res['loss']['tc_mean'] = rel_loss(pick('idle', 'nps'), pick('gpu', 'nps'), 'mean', n_boot, seed)
    res['loss']['fixed_median'] = rel_loss(pick('idle', 'nodes_per_s'), pick('gpu', 'nodes_per_s'), 'median', n_boot, seed)
    res['loss']['fixed_mean'] = rel_loss(pick('idle', 'nodes_per_s'), pick('gpu', 'nodes_per_s'), 'mean', n_boot, seed)
    res['verdict']['tc'] = verdict(res['loss']['tc_median'], TC_MEDIAN_MAX, TC_UPPER_MAX, 'TC')
    res['verdict']['fixed'] = verdict(res['loss']['fixed_median'], FIXED_MEDIAN_MAX, FIXED_UPPER_MAX, 'fixed-node')
    sg = [b['train_steps_per_s'] for b in blocks if b['cond'] == 'gpu' and b.get('train_steps_per_s')]; so = [b['train_steps_per_s'] for b in blocks if b['cond'] == 'tonly' and b.get('train_steps_per_s')]
    res['train'] = {'steps_per_s_with_engines': sg, 'steps_per_s_alone': so,
                    'median_with': statistics.median(sg) if sg else None, 'median_alone': statistics.median(so) if so else None,
                    'loss_pct': (100.0 * (1 - statistics.median(sg) / statistics.median(so))) if sg and so else None}
    res['invalid_blocks'] = inval
    if inval or res['conditions']['gpu']['blocks'] < 3 or res['conditions']['idle']['blocks'] < 3:
        for v in res['verdict'].values(): v['overlap_allowed'] = None; v['text'] = 'INCONCLUSIVE (invalid GPU-load block(s) or fewer than 3 blocks per condition); raw: ' + v.get('text', '')
    return res


def markdown(result):
    A = result['args']; c = result['analysis']['conditions']; L = result['analysis']['loss']; V = result['analysis']['verdict']
    f = lambda x: 'n/a' if x is None else f'{x:,.1f}'
    t = ['# Interference benchmark: GPU training vs CPU engine tests', '', f'- started {result["started"]}, engine `{A["engine"]}` (sha256 {result.get("engine_sha256", "?")[:16]}), net `{A["net"]}`',
         f'- {A.get("parallel", 4)} parallel single-thread engines x {len(FENS)} FENs, movetime {A["movetime"]} ms, fixed nodes {A["fixed_nodes"]} x {A["fixed_reps"]} reps; blocks: {" ".join(b["cond"][0].upper() for b in result["blocks"])}',
         f'- GPU load: `{A.get("pack")}` stop-after-steps {A.get("steps")}; engine priority {A.get("engine_priority")}', '',
         '| condition | blocks | n | NPS mean | NPS median | NPS SD | nodes/s median |', '|---|---|---|---|---|---|---|']
    for k, nm in (('idle', 'idle (B)'), ('gpu', 'GPU training (G)')):
        d = c[k]; t.append(f'| {nm} | {d["blocks"]} | {d["nps"]["n"]} | {f(d["nps"]["mean"])} | {f(d["nps"]["median"])} | {f(d["nps"]["sd"])} | {f(d["nodes_per_s"]["median"])} |')
    t += ['', '| test | metric | loss % | 95 % CI % |', '|---|---|---|---|']
    for k, nm in (('tc_median', 'NPS median'), ('tc_mean', 'NPS mean'), ('fixed_median', 'nodes/s median'), ('fixed_mean', 'nodes/s mean')):
        d = L[k]; t.append(f'| {"TC" if k.startswith("tc") else "fixed-node"} | {nm} | {f(d["loss_pct"])} | [{f(d["lo_pct"])}, {f(d["hi_pct"])}] |')
    t += ['', '## Verdict', '', f'- **TC (3+0.03 / 10+0.1)**: {V["tc"]["text"]}', f'  - rule: {V["tc"].get("rule", "")}',
          f'- **fixed-node SPRT**: {V["fixed"]["text"]}', f'  - rule: {V["fixed"].get("rule", "")}', '',
          '## Per block (sampler every 5 s)', '', '| # | cond | valid | CPU % mean | GPU % mean | GPU W mean | GPU C max | NPS median | note |', '|---|---|---|---|---|---|---|---|---|']
    for i, b in enumerate(result['blocks']):
        s = b.get('sampler', {}); t.append(f'| {i} | {b["cond"]} | {b.get("valid")} | {f(s.get("cpu_mean"))} | {f(s.get("gpu_mean"))} | {f(s.get("power_mean"))} | {f(s.get("temp_max"))} | {f(statistics.median(b["nps"]) if b["nps"] else None)} | {b.get("note", "")} |')
    tr_ = result['analysis'].get('train', {})
    t += ['', f'Training throughput (optimizer steps/s): with {A.get("parallel", 4)} engines {f(tr_.get("median_with"))} vs training alone {f(tr_.get("median_alone"))} -> training loss {f(tr_.get("loss_pct"))} % (blocks: {tr_.get("steps_per_s_with_engines")} / {tr_.get("steps_per_s_alone")})', '']
    t += ['', 'Notes: relative loss = 1 - stat(G)/stat(B); two-level bootstrap (blocks, then searches) with ' + str(result['analysis']['loss']['tc_median'].get('n_boot')) + ' resamples; with few blocks the interval is coarse - '
          'use >= 5 block pairs before relying on a borderline verdict.']
    return '\n'.join(t) + '\n'


# ---------------------------------------------------------------- engine driving
def parse_info(lines):
    """Last info line with an nps (or nodes+time) -> {'nps','nodes','time_ms'} (None values if absent)."""
    nps = nodes = tms = None
    for ln in lines:
        if not ln.startswith('info'): continue
        m = re.search(r'\bnps (\d+)', ln); n = re.search(r'\bnodes (\d+)', ln); tm = re.search(r'\btime (\d+)', ln)
        if n: nodes = int(n.group(1))
        if tm: tms = int(tm.group(1))
        if m: nps = int(m.group(1))
    if nps is None and nodes and tms: nps = int(nodes * 1000 / max(1, tms))
    return {'nps': nps, 'nodes': nodes, 'time_ms': tms}


class Engine:
    def __init__(s, exe, net, hash_mb, priority='below'):
        fl = (BELOW if priority == 'below' else 0) | NOWIN
        s.p = subprocess.Popen(exe if isinstance(exe, (list, tuple)) else [exe], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, bufsize=1, creationflags=fl)
        s.send('uci'); s.wait('uciok', 30)
        for o in (f'Hash value {hash_mb}', 'Threads value 1') + ((f'EvalFile value {net}',) if net else ()): s.send(f'setoption name {o}')
        s.send('isready'); s.wait('readyok', 120)

    def send(s, c): s.p.stdin.write(c + '\n'); s.p.stdin.flush()

    def wait(s, token, timeout):
        lines = []; t0 = time.time()
        while time.time() - t0 < timeout:
            ln = s.p.stdout.readline()
            if not ln: raise RuntimeError('engine closed its output')
            ln = ln.strip(); lines.append(ln)
            if ln.startswith(token): return lines
        raise TimeoutError(f'engine: no {token} within {timeout}s')

    def search(s, fen, go, timeout):
        s.send('ucinewgame'); s.send('isready'); s.wait('readyok', 60); s.send('position fen ' + fen)
        t0 = time.perf_counter(); s.send(go); lines = s.wait('bestmove', timeout); wall = time.perf_counter() - t0
        r = parse_info(lines); r['wall_s'] = wall; return r

    def close(s):
        try: s.send('quit'); s.p.wait(5)
        except Exception: s.p.kill()
        for f in (s.p.stdin, s.p.stdout):
            try: f.close()
            except Exception: pass


def search_phase(engines, go, reps, timeout, fens=FENS):
    """All engines search all FENs `reps` times in parallel threads (one thread per engine). Returns a list of result dicts."""
    out = []; lock = threading.Lock(); err = []
    def work(i, e):
        try:
            for _ in range(reps):
                for fi, fen in enumerate(fens):
                    r = e.search(fen, go, timeout); r.update(worker=i, fen=fi)
                    with lock: out.append(r)
        except Exception as ex: err.append(repr(ex))
    ts = [threading.Thread(target=work, args=(i, e)) for i, e in enumerate(engines)]
    [t.start() for t in ts]; [t.join() for t in ts]
    if err: raise RuntimeError('; '.join(err))
    return out


# ---------------------------------------------------------------- system sampling
class FT(ctypes.Structure): _fields_ = [('lo', ctypes.c_uint32), ('hi', ctypes.c_uint32)]


def _times():
    i, k, u = FT(), FT(), FT(); ctypes.windll.kernel32.GetSystemTimes(ctypes.byref(i), ctypes.byref(k), ctypes.byref(u))
    v = lambda f: (f.hi << 32) | f.lo
    return v(i), v(k) + v(u)


def gpu_sample():
    try:
        r = subprocess.run(['nvidia-smi', '--query-gpu=utilization.gpu,power.draw,temperature.gpu', '--format=csv,noheader,nounits'], capture_output=True, text=True, timeout=15)
        u, p, t = [float(x) for x in r.stdout.split('\n')[0].split(',')]; return u, p, t
    except Exception: return None, None, None


class Sampler(threading.Thread):
    def __init__(s, every=5.0): super().__init__(daemon=True); s.every = every; s.stop_ev = threading.Event(); s.tag = None; s.rows = []; s.lock = threading.Lock()
    def run(s):
        i0, t0 = _times()
        while not s.stop_ev.wait(s.every):
            i1, t1 = _times(); cpu = 100.0 * (1 - (i1 - i0) / max(1, t1 - t0)); i0, t0 = i1, t1
            u, p, t = gpu_sample()
            with s.lock: s.rows.append({'t': time.time(), 'tag': s.tag, 'cpu': cpu, 'gpu': u, 'power': p, 'temp': t})
    def summary(s, tag):
        with s.lock: r = [x for x in s.rows if x['tag'] == tag]
        m = lambda k: (statistics.fmean([x[k] for x in r if x[k] is not None]) if any(x[k] is not None for x in r) else None)
        return {'samples': len(r), 'cpu_mean': m('cpu'), 'gpu_mean': m('gpu'), 'power_mean': m('power'), 'temp_max': max([x['temp'] for x in r if x['temp'] is not None], default=None)}


class GpuLoad:
    """The production training command (see Auto.do_cand) with a small --stop-after-steps budget; only the pid started here is ever killed (taskkill /T)."""
    def __init__(s, python, script, pack, out, steps, init_ckpt=None):
        s.cmd = [python, '-u', script, '--pack', str(pack), '--out', str(out), '--hidden', '512', '--arch', '2', '--bucket-scheme', '1', '--qat', '--epochs', '20', '--batch', '16384',
                 '--lr', '0.0002', '--lr-final-ratio', '0.1', '--wdl-lambda', '0.0', '--save-best', '--seed', '6', '--device', 'cuda', '--owner-approved-gpu',
                 '--stream-chunk-rows', '262144', '--stop-after-steps', str(steps)] + (['--init-checkpoint', str(init_ckpt)] if init_ckpt else [])
        s.p = None; s.out = out; s.t_start = 0.0; s.log = Path(str(out) + '.log')
    def start(s):
        Path(s.log).parent.mkdir(parents=True, exist_ok=True)
        with open(s.log, 'wb') as lf: s.p = subprocess.Popen(s.cmd, stdout=lf, stderr=subprocess.STDOUT, creationflags=BELOW | NEWGRP | NOWIN); s.t_start = time.time()
    def alive(s): return s.p is not None and s.p.poll() is None
    def steps_per_s(s, t_from):
        """Training throughput (optimizer steps per second) from metrics.jsonl during the measured block (records with elapsed_s >= block start - training start)."""
        try:
            m = Path(str(s.out)) / 'metrics.jsonl'; recs = [json.loads(x) for x in m.read_text().splitlines() if '"step"' in x and 'train_loss' in x]
            off = t_from - s.t_start; r = [x for x in recs if x['elapsed_s'] >= off]
            if len(r) < 2 or r[-1]['elapsed_s'] <= r[0]['elapsed_s']: return None
            return round((r[-1]['step'] - r[0]['step']) / (r[-1]['elapsed_s'] - r[0]['elapsed_s']), 3)
        except Exception: return None
    def stop(s):
        if s.p is not None and s.p.poll() is None:
            subprocess.run(['taskkill', '/T', '/F', '/PID', str(s.p.pid)], capture_output=True); s.p.wait(30)


# ---------------------------------------------------------------- preconditions
def preconditions(root):
    """List of reasons to refuse (empty = machine is free). Read-only: creates nothing under <root>."""
    import n6_leases as nl
    R = Path(root); why = []
    try:
        if (R / 'leases').exists():
            for d in nl.status(str(R))['leases']:
                if d.get('alive'): why.append(f"lease {d['kind']} held by live pid {d['pid']} (owner {d.get('owner')}, note {d.get('note')!r})")
        h = nl.ctl_holder(str(R))
        if h and not any(f"pid {h['pid']}" in w for w in why): why.append(f"holder {h['kind']} pid {h['pid']} (owner {h.get('owner')})")
        elif (R / 'ctl9' / 'RUNNING').exists():
            try:
                pid = int((R / 'ctl9' / 'RUNNING').read_text().split()[0])
                if nl.pid_alive(pid): why.append(f'ctl9/RUNNING held by live pid {pid}')
            except Exception: pass
    except Exception as e: why.append(f'lease state unreadable ({e!r}): refusing')
    try:
        st = json.loads((R / 'auto' / 'state.json').read_text()); ch = st.get('child') or {}
        if ch.get('pid') and nl.pid_alive(ch['pid']): why.append(f"orchestrator child pid {ch['pid']} ({ch.get('stage')}) is running")
    except Exception: pass
    return why


def sha256(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 22), b''): h.update(b)
    return h.hexdigest()


# ---------------------------------------------------------------- main
def run_bench(a):
    import n6_leases as nl
    why = preconditions(a.root)
    if why and a.wait_lease <= 0: print('REFUSING to run - machine is not free:\n  ' + '\n  '.join(why), file=sys.stderr); return 3
    if a.check_only: print('preconditions ok (machine free) ' if not why else 'machine busy now (with --wait-lease the benchmark queues): ' + '; '.join(why)); return 0
    if not a.i_have_owner_approval_for_gpu: print('REFUSING: GPU load needs --i-have-owner-approval-for-gpu (owner go-ahead)', file=sys.stderr); return 4
    for need in ('engine', 'net', 'pack'):
        if not getattr(a, need) or not Path(getattr(a, need)).exists(): print(f'missing --{need}', file=sys.stderr); return 2
    out = Path(a.out_dir); out.mkdir(parents=True, exist_ok=True)
    result = {'started': time.strftime('%Y-%m-%d %H:%M:%S'), 'args': {k: (str(v) if isinstance(v, Path) else v) for k, v in vars(a).items()}, 'blocks': [],
              'engine_sha256': sha256(a.engine), 'net_sha256': sha256(a.net)}
    smp = Sampler(5.0); smp.start()
    order = (['idle', 'gpu'] + (['tonly'] if a.train_only_seconds > 0 else [])) * a.blocks + ['idle']
    try:
        with nl.Lease(a.root, 'cpu_tc', owner='n6_interference_bench', note='interference bench', max_hold=4 * 3600, timeout=(a.wait_lease or 30), legacy_ctl=True):
            late = [w for w in preconditions(a.root) if f'pid {os.getpid()}' not in w]
            if late: raise SystemExit('REFUSING after lease grant (foreign holder present): ' + '; '.join(late))
            print(f'lease granted {time.strftime("%H:%M:%S")}', flush=True)
            for bi, cond in enumerate(order):
                tag = f'{bi}-{cond}'; gl = None; note = ''; valid = True
                if cond in ('gpu', 'tonly'):
                    gl = GpuLoad(a.python, a.train_script, a.pack, out / f'train-{bi}', a.steps, a.init_checkpoint); gl.start(); t0 = time.time()
                    while time.time() - t0 < a.warmup:  # wait until the GPU is really busy (or warm-up ends)
                        u = gpu_sample()[0]
                        if not gl.alive(): break
                        if u is not None and u >= a.min_gpu_util and time.time() - t0 > 10: break
                        time.sleep(1)
                engines = [] if cond == 'tonly' else [Engine(a.engine, a.net, a.hash, a.engine_priority) for _ in range(a.parallel)]
                tr = fr = []
                try:
                    smp.tag = tag; tb = time.time()
                    if cond == 'tonly': time.sleep(a.train_only_seconds)
                    else:
                        tr = search_phase(engines, f'go movetime {a.movetime}', 1, a.movetime / 1000 + 60)
                        fr = search_phase(engines, f'go nodes {a.fixed_nodes}', a.fixed_reps, 120)
                finally:
                    smp.tag = None; [e.close() for e in engines]
                if gl is not None:
                    if not gl.alive(): valid = False; note = 'training process ended before the block ended (raise --steps)'
                    gl.stop()
                s = smp.summary(tag)
                if cond in ('gpu', 'tonly') and (s['gpu_mean'] is None or s['gpu_mean'] < a.min_gpu_util): valid = False; note += f' GPU util mean {s["gpu_mean"]} < {a.min_gpu_util}'
                if cond == 'idle' and s['gpu_mean'] is not None and s['gpu_mean'] > 10 and (s.get('power_mean') or 0) > 50: note += ' (GPU compute busy in an idle block!)'; valid = False  # desktop compositing shows 30-40 % util at ~25 W: not compute load; real load draws >50 W
                nps = [r['nps'] for r in tr if r['nps']]; nodes_s = [r['nodes'] / r['wall_s'] for r in fr if r['nodes'] and r['wall_s'] > 0]
                sps = gl.steps_per_s(tb) if gl is not None else None
                result['blocks'].append({'cond': cond, 'valid': valid, 'train_steps_per_s': sps, 'note': note.strip(), 'nps': nps, 'nodes_per_s': nodes_s, 'sampler': s, 'seconds': round(time.time() - tb, 1), 'raw_time': tr, 'raw_fixed': fr})
                print(f'block {bi} {cond}: train steps/s {sps} nps median {statistics.median(nps) if nps else None} valid={valid} {note}', flush=True)
    finally:
        smp.stop_ev.set()
    result['sampler_rows'] = smp.rows; result['analysis'] = analyse(result['blocks'], a.boot)
    (out / 'interference.json').write_text(json.dumps(result, indent=1)); (out / 'interference.md').write_text(markdown(result), encoding='utf-8')
    if a.apply_policy:
        an = result['analysis']; fx = an['verdict']['fixed']; tl = an['train']['loss_pct']
        ok = fx.get('overlap_allowed') is True and tl is not None and tl < a.max_train_loss and not result.get('analysis', {}).get('invalid_blocks')
        pol = {'gpu_with_selfplay': ok, 'gpu_with_fixed': ok, 'max_cpu_units_with_gpu': a.parallel if ok else 0, 'tc_overlap': False, 'time': time.strftime('%F %T'), 'parallel_engines_measured': a.parallel,
               'fixed_median_loss_pct': fx.get('median_loss_pct'), 'fixed_ci_upper_pct': fx.get('ci_upper_pct'), 'train_loss_pct': tl, 'tc_verdict': an['verdict']['tc'].get('text'), 'source': str(out / 'interference.json')}
        (out / 'policy.json').write_text(json.dumps(pol, indent=1)); (Path(a.root) / 'leases').mkdir(exist_ok=True); (Path(a.root) / 'leases' / 'policy.json').write_text(json.dumps(pol, indent=1))
        print('policy applied:', json.dumps(pol), flush=True)
    print(markdown(result)); return 0


def selftest():
    rng = random.Random(1); mk = lambda mu, sd, n=48: [rng.gauss(mu, sd) for _ in range(n)]
    for loss in (0.0, 1.0, 5.0):
        blocks = [{'cond': 'idle' if i % 2 == 0 else 'gpu', 'valid': True} for i in range(7)]
        for b in blocks: mu = 1.0e6 * (1 - loss / 100 if b['cond'] == 'gpu' else 1); b['nps'] = mk(mu, 1.5e4); b['nodes_per_s'] = mk(mu / 2, 1e4)
        r = analyse(blocks, 1000); print(f'synthetic true loss {loss} %: TC {r["verdict"]["tc"]["text"]} | fixed {r["verdict"]["fixed"]["text"]}')
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--root'); ap.add_argument('--engine'); ap.add_argument('--net'); ap.add_argument('--pack', help='existing training pack directory (manifest.json) for the GPU load')
    ap.add_argument('--out-dir', default='interference-out'); ap.add_argument('--python', default=sys.executable); ap.add_argument('--train-script', default=str(Path(__file__).with_name('nnue_train.py')))
    ap.add_argument('--init-checkpoint'); ap.add_argument('--steps', type=int, default=1500, help='--stop-after-steps of the load (upper bound; the load is killed after each block)')
    ap.add_argument('--blocks', type=int, default=3, help='number of B,G pairs (sequence B G B G ... B)'); ap.add_argument('--movetime', type=int, default=3000)
    ap.add_argument('--fixed-nodes', type=int, default=25000); ap.add_argument('--fixed-reps', type=int, default=3); ap.add_argument('--hash', type=int, default=64)
    ap.add_argument('--engine-priority', choices=('below', 'normal'), default='below', help='below = like engines started by the orchestrator (inherit below-normal)')
    ap.add_argument('--warmup', type=float, default=60.0); ap.add_argument('--min-gpu-util', type=float, default=40.0); ap.add_argument('--boot', type=int, default=4000)
    ap.add_argument('--apply-policy', action='store_true', help='write <root>/leases/policy.json from the verdict (gpu_train may overlap selfplay / cpu_fixed only if the fixed-node verdict is ALLOWED and training loss < --max-train-loss); TC tests are never allowed to overlap'); ap.add_argument('--max-train-loss', type=float, default=40.0)
    ap.add_argument('--parallel', type=int, default=4, help='concurrent single-thread engines per block (8 = selfplay / fixed-node SPRT load)'); ap.add_argument('--wait-lease', type=int, default=0, help='seconds to queue (FIFO) for the exclusive cpu_tc lease instead of refusing when the machine is busy; 0 = refuse')
    ap.add_argument('--train-only-seconds', type=int, default=75, help='length of GPU-training-alone blocks (training throughput baseline); 0 = none'); ap.add_argument('--i-have-owner-approval-for-gpu', action='store_true'); ap.add_argument('--check-only', action='store_true'); ap.add_argument('--selftest', action='store_true')
    a = ap.parse_args(argv)
    if a.selftest: return selftest()
    if not a.root: ap.error('--root is required')
    a.blocks = max(3, a.blocks)
    return run_bench(a)


if __name__ == '__main__': sys.exit(main())
