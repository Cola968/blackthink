#!/usr/bin/env python3
"""H768 priority chain (owner 2026-12-23). CPU only, four logical CPUs, two games, no champion change. Resumable.
1 H768-best vs H512-best, fixed 25k, 1000 pairs  2 best vs final (H768, H512), 600 pairs each
3 exclusive NPS H512 vs H768 (30 alternating pairs + 20 A/A)  4 TC 10+0.1 SPRT [0,+5] only if the lower bound of 1 is > -10
5 report, upload to the analysis branch and LATEST.md on main (approved by the owner).
--preflight runs the checks and the opening generation only."""
import ctypes, hashlib, json, math, random, re, shutil, statistics, subprocess, sys, threading, time, zipfile
from pathlib import Path

W = Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work')
R = W / 'gen2-run'
D = R / 'n7/h768-priority'
sys.path.insert(0, str(W / 'bt-nr/tools'))
import chess
import n6_leases as nl
import n7_pipeline as p

NOWIN = 0x08000000
N = R / 'n7/h768v2'
ENG = N / 'engine.exe'
NETS = {'h768-best': (N / 'h768v2-best.bnn', 768, '43235960fe20'), 'h512-best': (N / 'h512-control-best.bnn', 512, '72b8193842cb'),
        'h768-final': (N / 'h768v2.bnn', 768, '63e5c241f87d'), 'h512-final': (R / 'n7/h768/h512-control.bnn', 512, '9de8e53f3a41')}
A2 = json.loads((R / 'pipeline/night.jsonl').read_text(encoding='utf-8').splitlines()[0])['cand_opts'] if (R / 'pipeline/night.jsonl').exists() else None
JOBS = [('best768-vs-best512-fixed', 'h768-best', 'h512-best', 1000), ('best768-vs-final768', 'h768-best', 'h768-final', 600),
        ('best512-vs-final512', 'h512-best', 'h512-final', 600), ('best768-vs-best512-tc', 'h768-best', 'h512-best', 600)]


def L(m):
    with open(D / 'chain.log', 'a', encoding='utf-8') as f:
        f.write(time.strftime('%F %T ') + m + '\n')


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def ask(net, lines, until):
    p_ = subprocess.run([str(ENG)], input='\n'.join([f'setoption name EvalFile value {net}'] + lines + ['quit']) + '\n',
                        capture_output=True, text=True, timeout=120, creationflags=NOWIN)
    return [x for x in p_.stdout.splitlines() if until in x]


def check_nets():
    """right file, loaded by the engine with the stated width, NNUE active and the nets really differ"""
    evals = {}
    fen = 'position fen r1bqkbnr/pppp1ppp/2n5/1B2p3/4P3/5N2/PPPP1PPP/RNBQK2R b KQkq - 3 3'
    for name, (path, width, want) in NETS.items():
        got = sha(path)
        assert got.startswith(want), f'{name}: hash {got[:12]} instead of {want}'
        said = ask(path, ['isready', fen, 'eval'], 'info string')
        assert any(f'EvalFile loaded: hidden {width}' in x for x in said), f'{name}: not loaded: {said}'
        assert any(x.endswith('NNUE)') for x in said), f'{name}: NNUE not active: {said}'
        evals[name] = said[-2:]
    return evals


def openings():
    """3000 fresh openings, none equal in position to any earlier opening file"""
    if (D / 'open-tc.txt').exists():
        return
    seen = set()
    old = [f for f in R.rglob('*open*.txt') if D not in f.parents]
    for f in old:
        for line in f.read_text(encoding='utf-8', errors='replace').splitlines():
            b = chess.Board()
            try:
                for m in line.split():
                    b.push_uci(m)
            except ValueError:
                continue
            seen.add(b.fen().split(' ')[0])
    exe = R / 'release-test/pkg-gen13c0/blackthink.exe'
    e = subprocess.Popen([str(exe)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1, creationflags=NOWIN)
    def tx(s):
        e.stdin.write(s + '\n'); e.stdin.flush()
    tx(f"setoption name EvalFile value {R / 'champions/h512-a13c0.bnn'}"); tx('isready')
    while 'readyok' not in e.stdout.readline():
        pass
    random.seed(20261223)
    need = sum(x[3] for x in JOBS)
    res = []
    while len(res) < need:
        b = chess.Board()
        for _ in range(8):
            m = list(b.legal_moves)
            if not m:
                break
            b.push(random.choice(m))
        key = b.fen().split(' ')[0]
        if len(b.move_stack) < 8 or b.is_game_over() or key in seen:
            continue
        seen.add(key)
        tx('position fen ' + b.fen()); tx('go nodes 5000'); sc = None
        while True:
            line = e.stdout.readline()
            if line.startswith('info') and ' score cp ' in line:
                sc = int(line.split(' score cp ')[1].split()[0])
            if line.startswith('bestmove'):
                break
        if sc is not None and abs(sc) <= 60:
            res.append(' '.join(m.uci() for m in b.move_stack))
    tx('quit')
    at = 0
    for (name, _, _, pairs), fn in zip(JOBS, ('open-fixed', 'open-h768', 'open-h512', 'open-tc')):
        (D / f'{fn}.txt').write_text('\n'.join(res[at:at + pairs]) + '\n'); at += pairs
    L(f'openings: {len(res)} new, checked against {len(old)} earlier opening files')


def spec_of(cand, base):
    return dict(cand=str(ENG), base=str(ENG), net=str(NETS[cand][0]), cand_opts=A2, base_opts=A2 + [f'EvalFile={NETS[base][0]}'])


def affinity(mask):   # engines inherit it
    k = ctypes.windll.kernel32
    k.SetProcessAffinityMask(ctypes.c_void_p(k.GetCurrentProcess()), ctypes.c_size_t(mask))


def match(name, cand, base, pairs, fn):
    d = D / name; d.mkdir(exist_ok=True)
    if (d / 'status.json').exists():
        return p.jr(d / 'status.json')
    spec = spec_of(cand, base)
    tc = name.endswith('-tc')
    fp = dict(engine=sha(ENG), cand_net=sha(NETS[cand][0]), base_net=sha(NETS[base][0]), options=A2, hash=64,
              mode='10+0.1' if tc else 'nodes 25000', openings=sha(D / f'{fn}.txt'), pairs=pairs)
    conc, mask = (4, 0x5555) if tc else (12, 0xFFFF)   # owner 2026-12-23: CPU released; fixed-node games do not depend on either
    if tc:
        fp.update(concurrency=conc, affinity=hex(mask))
    affinity(mask)
    if (d / 'fingerprint.json').exists():
        old = p.jr(d / 'fingerprint.json')
        assert all(old.get(k) == v for k, v in fp.items()), f'{name}: configuration changed, not resuming'
    else:
        p.jw(d / 'fingerprint.json', fp)
    extra = ['--tc', '10+0.1', '--elo0', '0', '--elo1', '5'] if tc else ['--nodes', '25000', '--no-sprt-stop', '--min-pairs', str(pairs), '--elo0', '0', '--elo1', '5']
    r = None
    for attempt in (1, 2):
        L(f'{name}: start (attempt {attempt})')
        r = p.sprt(d, 'match', spec, extra, D / f'{fn}.txt', pairs, conc, guard=False)
        if r:
            break
    assert r, f'{name}: no result after two attempts, see {d}'
    assert fp['cand_net'] == sha(NETS[cand][0]) and fp['base_net'] == sha(NETS[base][0]), f'{name}: a net changed during the match'
    assert 'rejected' not in (d / 'match.log').read_text(errors='replace'), f'{name}: engine rejected a net'
    p.jw(d / 'status.json', dict(r, finished=time.strftime('%F %T')))
    L(f"{name}: {r['line']}")
    return r


def engines_running():
    return p.ps("@(Get-CimInstance Win32_Process | Where-Object { $_.Name -match '^(blackthink|stockfish|engine|bt_selfplay)' -or ($_.Name -match 'python' -and $_.CommandLine -match 'agents.h768') }).Count") not in ('0', '')


def nps():
    out = D / 'nps.json'
    if out.exists():
        return p.jr(out)
    while engines_running():
        time.sleep(30)
    rows = [json.loads(x) for x in open(R / 'pkg-chatgpt/Blackthink-ChatGPT-Research/reference-positions/audit-positions-50k.jsonl', encoding='utf-8')]
    random.seed(4242)
    fens = [r['fen'] for ph in ('opening', 'middlegame', 'endgame')
            for r in random.sample([r for r in rows if r['phase'] == ph and not r['already_lost'] and not r['already_won']], 7)]

    def run(net):
        e = subprocess.Popen([str(ENG)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1, creationflags=NOWIN)
        ctypes.windll.kernel32.SetProcessAffinityMask(ctypes.c_void_p(int(e._handle)), 1 << 2)
        def tx(s):
            e.stdin.write(s + '\n'); e.stdin.flush()
        tx(f'setoption name EvalFile value {net}'); tx('setoption name Hash value 64')
        for o in A2:
            k, v = o.split('='); tx(f'setoption name {k} value {v}')
        tx('isready')
        while 'readyok' not in e.stdout.readline():
            pass
        nodes, t = 0, 0.0
        for fen in fens:
            tx('ucinewgame'); tx('position fen ' + fen); t0 = time.perf_counter(); tx('go nodes 400000'); n = 0
            while True:
                line = e.stdout.readline()
                if line.startswith('info') and ' nodes ' in line:
                    n = int(line.split(' nodes ')[1].split()[0])
                if line.startswith('bestmove'):
                    break
            t += time.perf_counter() - t0; nodes += n
        tx('quit'); e.wait(10)
        return dict(nodes=nodes, seconds=round(t, 3), nps=nodes / t)

    def series(a, b, k):
        pairs = []
        for i in range(k):
            order = ('a', 'b') if i % 2 == 0 else ('b', 'a')
            got = {s: run(NETS[a if s == 'a' else b][0]) for s in order}
            pairs.append(got)
        return pairs

    def summary(pairs):
        x = [math.log(q['b']['nps'] / q['a']['nps']) for q in pairs]
        m, h = statistics.mean(x), {30: 2.045, 20: 2.093}[len(x)] * statistics.stdev(x) / math.sqrt(len(x))
        pc = lambda v: round(100 * (math.exp(v) - 1), 3)
        side = lambda s: dict(nps_mean=round(statistics.mean(q[s]['nps'] for q in pairs)), seconds_mean=round(statistics.mean(q[s]['seconds'] for q in pairs), 3))
        return dict(pairs=len(x), a=side('a'), b=side('b'), b_vs_a_pct=pc(m), ci95_pct=[pc(m - h), pc(m + h)])

    idle0, total0 = p.cpu_times()
    aa = series('h512-best', 'h512-best', 20)
    ab = series('h512-best', 'h768-best', 30)
    idle1, total1 = p.cpu_times()
    res = dict(method='go nodes 400000, 21 positions per run, one core, alternating order, MAX-A2 options', finished=time.strftime('%F %T'),
               system_cpu_load_pct=round(100 * (1 - (idle1 - idle0) / (total1 - total0)), 1), aa=summary(aa), h768_vs_h512=summary(ab), raw=dict(aa=aa, ab=ab))
    p.jw(out, res)
    L(f"nps: A/A {res['aa']['b_vs_a_pct']} % {res['aa']['ci95_pct']}, h768 vs h512 {res['h768_vs_h512']['b_vs_a_pct']} % {res['h768_vs_h512']['ci95_pct']}")
    return res


def by_time(pairs):
    """speed of b relative to a in percent from run times (equal node budget), with 95 % t interval"""
    x = [math.log(q['a']['seconds'] / q['b']['seconds']) for q in pairs]
    m, h = statistics.mean(x), {30: 2.045, 20: 2.093}[len(x)] * statistics.stdev(x) / math.sqrt(len(x))
    pc = lambda v: round(100 * (math.exp(v) - 1), 2)
    return pc(m), [pc(m - h), pc(m + h)]


def report(results, speed, note):
    t = [f'# H768 priority chain, {time.strftime("%F %T")}', '', note, '',
         'Both sides: h768v2/engine.exe with the MAX-A2 options (same move, nodes and score as the MAX-A2 build with the H512 AVG3 net on 20 positions), Hash 64, 1 thread per engine; fixed nodes 12 concurrent games (the first pairs ran with 2; identical games either way), time control 4 concurrent games on 4 physical cores. Fresh openings. Internal measurement, no champion change.',
         '', '| Net | Width | SHA-256 |', '|---|---:|---|']
    t += [f'| {n} | {w} | {sha(f)} |' for n, (f, w, _) in NETS.items()]
    t += [f'', f'Engine SHA-256: {sha(ENG)}', 'Best checkpoints: epoch 5 (step 15640) for both widths.', '', '| Test | Result |', '|---|---|']
    for name, *_ in JOBS:
        t.append(f"| {name} | {results[name]['line'] if name in results else 'not run'}{' - SPRT ' + results[name]['verdict'] if name in results and name.endswith('-tc') else ''} |")
    if speed:
        aa, ab = by_time(speed['raw']['aa']), by_time(speed['raw']['ab'])
        t += ['', '## Speed', '', 'Measured as run time for the same node budget (hard node limit). An earlier version of this report gave +5.5 % NPS for H768: wrong, it divided the nodes of the last completed iteration by the run time.',
              f"A/A noise (H512 vs H512, 20 pairs): {aa[0]} % {aa[1]}",
              f"H768 vs H512 speed: {ab[0]} % {ab[1]} (95 %, {speed['h768_vs_h512']['pairs']} alternating pairs)",
              f"Seconds per run H512 {speed['h768_vs_h512']['a']['seconds_mean']}, H768 {speed['h768_vs_h512']['b']['seconds_mean']}",
              f"System CPU load during measurement: {speed['system_cpu_load_pct']} % (16 logical CPUs)"]
    (D / 'H768-BERICHT.md').write_text('\n'.join(t) + '\n', encoding='utf-8')


def publish(results, speed, final):
    home = re.compile(rb'[A-Za-z]:(?:\\+|/+)Users(?:\\+|/+)astad', re.I)
    secret = re.compile(rb'astad|protonfleisch|lip_[A-Za-z0-9]{10,}|ghp_|github_pat_|sk-ant', re.I)
    clean = lambda b: home.sub(b'%USERPROFILE%', b)
    git = lambda cwd, *a: subprocess.run(['git', '-C', str(cwd)] + list(a), capture_output=True, text=True, check=True, creationflags=NOWIN).stdout.strip()
    trailer = '\n\nCo-Authored-By: Claude Code <noreply@anthropic.com>\nClaude-Session: https://claude.ai/code/session_0114tTx2JU6CRNBsoruZ41dc'
    repo = W / 'bt-calib-data'; out = repo / 'analysis/h768-20261223'; out.mkdir(parents=True, exist_ok=True)
    texts = [(D / 'H768-BERICHT.md', 'H768-BERICHT.md')] + [(f, f'AGENT-{f.stem}.md') for f in sorted((R / 'n7/agents/h768').glob('*.md'))]
    for src, name in texts:
        data = clean(src.read_bytes()); assert not secret.search(data), name
        (out / name).write_bytes(data)
    with zipfile.ZipFile(out / 'h768-raw.zip', 'w', zipfile.ZIP_DEFLATED) as z:
        for f in sorted(D.rglob('*')):
            if f.is_file() and f.suffix in ('.log', '.pgn', '.jsonl', '.json', '.txt'):
                data = clean(f.read_bytes()); assert not secret.search(data), f.name
                z.writestr(f.relative_to(D).as_posix(), data)
    (out / 'README.md').write_text('# H768 priority tests 2026-12-23\n\nHOLDOUT games and openings: not for training or tuning. Start with H768-BERICHT.md; AGENT-*.md are analyses (not measurements of strength).\n', encoding='utf-8')
    (out / 'SHA256SUMS').write_text(''.join(f'{sha(f)}  {f.name}\n' for f in sorted(out.iterdir()) if f.name != 'SHA256SUMS'))
    git(repo, 'add', 'analysis/h768-20261223')
    if git(repo, 'status', '--porcelain', 'analysis/h768-20261223'):
        git(repo, 'commit', '-q', '-m', 'Analysis: H768 priority tests 2026-12-23 (holdout)' + trailer)
        git(repo, 'push', '-q', 'origin', 'HEAD:claude/analysis-calib-mirror-20261222')
    commit = git(repo, 'rev-parse', 'HEAD')
    wt = D / 'main-wt'
    git(W / 'bt-nr', 'fetch', '-q', 'origin', 'main')
    git(W / 'bt-nr', 'worktree', 'add', '-q', '--detach', str(wt), 'FETCH_HEAD')
    try:
        old = (wt / 'LATEST.md').read_text(encoding='utf-8')
        sec = ['## H768 priority tests 2026-12-23' + ('' if final else ' (interim)'), '', '- Branch: `claude/analysis-calib-mirror-20261222`', f'- Commit: `{commit}`',
               '- Folder: `analysis/h768-20261223/`', '- Read: `H768-BERICHT.md`', '']
        sec += [f"- {k}: {v['line'].replace('final:', '').strip()}" for k, v in results.items()]
        if speed:
            sec.append(f"- Speed H768 vs H512 (run time, equal nodes): {by_time(speed['raw']['ab'])[0]} % {by_time(speed['raw']['ab'])[1]}")
        old = re.sub(r'## H768 priority tests.*?(?=^## |\Z)', '', old, flags=re.S | re.M)
        at = old.index('## Night')
        (wt / 'LATEST.md').write_text(old[:at] + '\n'.join(sec) + '\n\n' + old[at:], encoding='utf-8', newline='\n')
        git(wt, 'add', 'LATEST.md')
        if git(wt, 'status', '--porcelain', 'LATEST.md'):
            git(wt, 'commit', '-q', '-m', 'LATEST.md: H768 priority results [skip ci]' + trailer)
            git(wt, 'push', '-q', 'origin', 'HEAD:main')
    finally:
        git(W / 'bt-nr', 'worktree', 'remove', '--force', str(wt))
    L(f'published, analysis commit {commit}')


def main():
    D.mkdir(exist_ok=True)
    affinity(0xFFFF)
    assert A2 and len(A2) == 11, 'MAX-A2 options missing'
    evals = check_nets()
    openings()
    L(f'preflight ok: {evals}')
    if '--preflight' in sys.argv:
        print('preflight ok'); return
    assert shutil.disk_usage(str(R)).free >= 75 * 2**30, 'less than 75 GB free'
    lk = nl.acquire(str(R), 'cpu_tc', owner='claude-h768', note='H768 priority chain (exclusive)', timeout=6 * 3600, pid=__import__('os').getpid())
    assert lk, 'no exclusive lease'
    stop = threading.Event()
    def beat():
        while not stop.wait(20):
            nl.heartbeat(str(R), 'cpu_tc', __import__('os').getpid())
    threading.Thread(target=beat, daemon=True).start()
    results, speed = {}, None

    def step(note, final=False):
        report(results, speed, note)
        try:
            publish(results, speed, final)
        except Exception as e:   # a failed upload must not stop the measurements
            L(f'PUBLISH FAILED {e!r} {getattr(e, "stderr", "")}')

    try:
        for (name, cand, base, pairs), fn in zip(JOBS[:3], ('open-fixed', 'open-h768', 'open-h512')):
            results[name] = match(name, cand, base, pairs, fn)
            report(results, speed, 'Interim.')
        speed = nps()
        first = results[JOBS[0][0]]
        passed = first['lo'] > -10
        step(f"Fixed-node matches and speed done. Time-control condition (lower bound {first['lo']} > -10): {'met, TC test running' if passed else 'not met'}.", final=not passed)
        if passed:
            results[JOBS[3][0]] = match(*JOBS[3], 'open-tc')
            step('All steps done.', final=True)
        else:
            L('tc: not started, condition not met')
    except BaseException as e:
        L(f'ERROR {e!r}')
        step(f'Chain stopped with an error: {e!r}')
        raise
    finally:
        stop.set(); nl.release(str(R), 'cpu_tc', __import__('os').getpid())
        L('chain ended')


if __name__ == '__main__':
    main()
