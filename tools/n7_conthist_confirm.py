"""ContHist confirmation (candidate, NOT integrated): n7.exe + Mirror AVG3 net, ContHist=1 vs ContHist=0, identical other options (Hash 64, 1 thread). Starts only when n7/confirm/APPROVED_CONTHIST exists
(created after AVG3 is confirmed as champion) and the AVG3 chain has ended. (1) fixed 25,000 nodes, 2,000 pairs, no SPRT stop, never-used openings (lines 1-2000 of openings-conthist-confirm-2000.txt);
(2) exclusive TC 10+0.1, 400 pairs, no SPRT stop, openings lines 1601-2000. Output n7/confirm/conthist-*."""
import datetime, subprocess, sys, time
from pathlib import Path
W = Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work'); R = W / 'gen2-run'; N = R / 'n7'; C = N / 'confirm'; sys.path.insert(0, str(W / 'bt-nr/tools')); from n6_leases import Lease
PY = str(W / 'pytorch-v05-cu132/Scripts/python.exe'); ENG = str(N / 'build/n7.exe'); AVG3 = str(N / 'h512-n7a-g14m-avg3.bnn'); OP = (N / 'openings-conthist-confirm-2000.txt').read_text().split('\n')
(C / 'oc1.txt').write_text('\n'.join(OP[:2000]) + '\n'); (C / 'oc2.txt').write_text('\n'.join(OP[1600:2000]) + '\n')
def busy(pat): return subprocess.run(['powershell', '-NoProfile', '-Command', f"(Get-CimInstance Win32_Process | ?{{$_.CommandLine -match '{pat}' -and $_.Name -match 'python'}}).Count"], capture_output=True, text=True).stdout.strip() not in ('', '0')
while not (C / 'APPROVED_CONTHIST').exists() or busy('n7_avg3_confirm_chain') or busy('n7_release_stability'): time.sleep(300)
def cmd(name, extra, op, pairs, conc):
    return [PY, '-u', str(W / 'bt-nr/tools/sprt.py'), '--candidate', ENG, '--baseline', ENG, '--cand-opt', f'EvalFile={AVG3}', '--cand-opt', 'ContHist=1', '--cand-opt', 'Hash=64', '--base-opt', f'EvalFile={AVG3}', '--base-opt', 'ContHist=0', '--base-opt', 'Hash=64',
            '--concurrency', str(conc), '--max-pairs', str(pairs), '--min-pairs', str(pairs), '--no-sprt-stop', '--elo0', '0', '--elo1', '5', '--openings', op, '--pgn', str(C / f'{name}.pgn'), '--state', str(C / f'{name}.state.jsonl')] + extra
def run(name, c):
    with open(C / f'{name}.log', 'a') as f: subprocess.run(c, stdout=f, stderr=subprocess.STDOUT, cwd=str(W))
with Lease(R, 'cpu_fixed', owner='claude-conthist-fixed', note='ContHist confirm fixed 25k', units=12, max_hold=5 * 3600, timeout=48 * 3600): run('conthist-fixed25k', cmd('conthist-fixed25k', ['--nodes', '25000'], str(C / 'oc1.txt'), 2000, 12))
with Lease(R, 'cpu_tc', owner='claude-conthist-tc', note='ContHist confirm TC 10+0.1 (exclusive)', max_hold=5 * 3600, timeout=48 * 3600): run('conthist-tc10p0.1', cmd('conthist-tc10p0.1', ['--tc', '10+0.1'], str(C / 'oc2.txt'), 400, 8))
