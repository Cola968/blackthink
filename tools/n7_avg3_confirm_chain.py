"""AVG3 final confirmation (owner order 2026-12-21): (1) fixed-length 1000 pairs, 25k nodes/move, colours swapped, NO early SPRT stop, never-used openings (openings-avg3-confirm-2000.txt lines 1-1000),
AVG3 vs Gen13 c0; (2) exclusive: NPS/depth/eval-distribution probe of both nets (same engine, Hash 64, 1 thread, 3 repeats); (3) exclusive TC 10+0.1, 400 pairs, same engine and options
(Hash 64), no SPRT stop, openings lines 1001-1400, then summary. Starts after the release stability test has ended (and >= 09:20 on 2026-12-21). Output: gen2-run/n7/confirm/."""
import datetime, subprocess, sys, time, json, statistics
from pathlib import Path
W = Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work'); R = W / 'gen2-run'; N = R / 'n7'; C = N / 'confirm'; C.mkdir(exist_ok=True); sys.path.insert(0, str(W / 'bt-nr/tools'))
from n6_leases import Lease
PY = str(W / 'pytorch-v05-cu132/Scripts/python.exe'); ENG = str(N / 'build/n7.exe'); AVG3 = str(N / 'h512-n7a-g14m-avg3.bnn'); G13 = str(R / 'champions/h512-a13c0.bnn')
OP = (N / 'openings-avg3-confirm-2000.txt').read_text().split('\n'); (C / 'o1.txt').write_text('\n'.join(OP[:1000]) + '\n'); (C / 'o2.txt').write_text('\n'.join(OP[1000:1400]) + '\n')
def stab_running(): return bool(subprocess.run(['powershell', '-NoProfile', '-Command', "(Get-CimInstance Win32_Process | ?{$_.CommandLine -match 'n7_release_stability' -and $_.Name -match 'python'}).Count"], capture_output=True, text=True).stdout.strip() not in ('', '0'))
while datetime.datetime.now() < datetime.datetime(2026, 12, 21, 9, 20): time.sleep(60)   # 2026-12-21 reordered: AVG3 confirmation first; the 4-5 h release stability test no longer blocks it (leases serialise)
def sprt(name, extra, openings, pairs, conc):
    return [PY, '-u', str(W / 'bt-nr/tools/sprt.py'), '--candidate', ENG, '--baseline', ENG, '--cand-opt', f'EvalFile={AVG3}', '--base-opt', f'EvalFile={G13}', '--cand-opt', 'Hash=64', '--base-opt', 'Hash=64',
            '--concurrency', str(conc), '--max-pairs', str(pairs), '--min-pairs', str(pairs), '--no-sprt-stop', '--elo0', '0', '--elo1', '15', '--openings', openings, '--pgn', str(C / f'{name}.pgn'), '--state', str(C / f'{name}.state.jsonl')] + extra
def run(name, cmd):
    with open(C / f'{name}.log', 'a') as f: subprocess.run(cmd, stdout=f, stderr=subprocess.STDOUT, cwd=str(W))
with Lease(R, 'cpu_fixed', owner='claude-avg3-fixed', note='AVG3 vs Gen13c0 fixed 1000 pairs 25k nodes', units=12, max_hold=4 * 3600, timeout=48 * 3600): run('avg3-vs-g13c0-fixed25k', sprt('avg3-vs-g13c0-fixed25k', ['--nodes', '25000'], str(C / 'o1.txt'), 1000, 12))
POS = [l.split() for l in OP[1400:1500]]
def probe(net):
    out = []
    for rep in range(3):
        p = subprocess.Popen([ENG], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1)
        tx = lambda s: (p.stdin.write(s + '\n'), p.stdin.flush())
        tx('uci'); tx(f'setoption name EvalFile value {net}'); tx('setoption name Hash value 64'); tx('isready')
        for mv in POS:
            tx('ucinewgame'); tx('position startpos moves ' + ' '.join(mv)); tx('go nodes 200000'); last = None
            while True:
                l = p.stdout.readline()
                if l.startswith('info depth') and ' score cp ' in l: last = l.split()
                if l.startswith('bestmove'): break
            if last: g = lambda k: last[last.index(k) + 1]; out.append((rep, int(g('depth')), int(g('nps')), int(g('score') if False else last[last.index('cp') + 1]), int(g('nodes'))))
        tx('quit'); p.wait(10)
    nps = [o[2] for o in out]; sc = [o[3] for o in out if o[0] == 0]
    return {'median_nps': statistics.median(nps), 'mean_depth': statistics.mean(o[1] for o in out), 'score_abs_median': statistics.median(abs(x) for x in sc), 'score_share_abs_gt200': sum(abs(x) > 200 for x in sc) / len(sc), 'positions': len(POS), 'samples': len(out)}
with Lease(R, 'cpu_tc', owner='claude-avg3-tc', note='AVG3 probe + TC 10+0.1 vs Gen13c0 (exclusive)', max_hold=5 * 3600, timeout=48 * 3600):
    (C / 'probe.json').write_text(json.dumps({'avg3': probe(AVG3), 'gen13c0': probe(G13), 'note': 'engine n7.exe, Hash 64, 1 thread, go nodes 200000, 100 positions (lines 1401-1500), 3 repeats'}, indent=1))
    run('avg3-vs-g13c0-tc10p0.1', sprt('avg3-vs-g13c0-tc10p0.1', ['--tc', '10+0.1'], str(C / 'o2.txt'), 400, 8))
