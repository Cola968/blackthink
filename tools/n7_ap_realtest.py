#!/usr/bin/env python3
"""Real abort/resume test of the supervisor (owner condition for the five-day plan): a real fixed-node match and a real training run as
jobs; (1) the supervisor is killed and restarted while the match runs, (2) the match process tree is killed, (3) the training tree is
killed after its first mid-epoch checkpoint. PASS only if nothing runs twice or is lost."""
import json, os, shutil, subprocess, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from n7_autopilot import kill, alive
W = Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work'); R = W / 'gen2-run'; O = R / 'autopilot-realtest'
PY = str(W / 'pytorch-v05-cu132/Scripts/python.exe'); T = W / 'bt-nr/tools'; NET = str(R / 'n7/h512-n7a-g14m-avg3.bnn'); E = str(R / 'fastcheck/build-MD/blackthink.exe')
PAIRS = 400
def log(m):
    print(m, flush=True); open(O / 'test.log', 'a', encoding='utf-8').write(time.strftime('%F %T ') + m + '\n')
def check(name, ok):
    log(('ok   ' if ok else 'FAIL ') + name)
    if not ok: check.bad += 1
check.bad = 0
def pilot():
    f = open(O / 'pilot.out', 'a'); return subprocess.Popen([PY, '-u', str(T / 'n7_autopilot.py'), '--root', str(O)], stdout=f, stderr=subprocess.STDOUT, creationflags=0x08000000)
def state():
    try: return json.loads((O / 'state.json').read_text())['jobs']
    except Exception: return {}
def lines(p): return len([l for l in Path(p).read_text().splitlines() if l.strip()]) if Path(p).exists() else 0
def wait(cond, secs, what):
    end = time.time() + secs
    while time.time() < end:
        try:
            if cond(): return True
        except Exception: pass
        time.sleep(1)
    log('timeout waiting for ' + what); return False
def main():
    shutil.rmtree(O, ignore_errors=True); O.mkdir(parents=True)
    op = (R / 'n7/openings-od-arms-3500.txt').read_text().split('\n'); (O / 'open.txt').write_text('\n'.join(op[:PAIRS]) + '\n')
    st_file = O / 'm.state.jsonl'
    match = [PY, str(T / 'n7_leased.py'), 'cpu_fixed', '6', 'claude-ap-test', '--', PY, '-u', str(T / 'sprt.py'), '--candidate', E, '--baseline', E]
    for side in ('--cand-opt', '--base-opt'): match += [side, f'EvalFile={NET}', side, 'Hash=16']
    match += ['--nodes', '5000', '--concurrency', '6', '--max-pairs', str(PAIRS), '--min-pairs', str(PAIRS), '--no-sprt-stop', '--elo0', '0', '--elo1', '10',
              '--openings', str(O / 'open.txt'), '--pgn', str(O / 'm.pgn'), '--state', str(st_file)]
    run = O / 'train'
    train = [PY, str(T / 'n7_leased.py'), 'gpu_train', '2', 'claude-ap-test', '--', PY, '-u', str(T / 'nnue_train.py'), '--pack', str(R / 'pack-auto-16-train'), '--out', str(run), '--hidden', '512', '--arch', '2',
             '--bucket-scheme', '1', '--qat', '--epochs', '1', '--batch', '16384', '--lr', '0.0003', '--lr-final-ratio', '0.1', '--wdl-lambda', '0.25', '--seed', '6', '--device', 'cuda', '--owner-approved-gpu',
             '--stream-chunk-rows', '262144', '--checkpoint-every', '200', '--init-checkpoint', str(R / 'h512-p16/best.pt')]
    (O / 'queue.jsonl').write_text('\n'.join(json.dumps(j) for j in [dict(id='match', cmd=match), dict(id='train', cmd=train, needs=['match'], gpu=True)]) + '\n')
    p = pilot()
    check('match runs and produces pairs', wait(lambda: lines(st_file) >= 20, 3600, 'first pairs'))
    job_pid = state()['match']['pid']; kill_one = subprocess.run(['taskkill', '/F', '/PID', str(p.pid)], capture_output=True)
    # the venv launcher starts the real interpreter as a child: stop the supervisor by its own pid file as well
    sup = int((O / 'autopilot.pid').read_text())
    if alive(sup, 'n7_autopilot.py'): subprocess.run(['taskkill', '/F', '/PID', str(sup)], capture_output=True)
    time.sleep(3); before = lines(st_file)
    check('job survives the death of the supervisor', alive(job_pid, 'n7_autopilot.py'))
    p = pilot()
    check('restarted supervisor adopts the running job', wait(lambda: 'still running' in (O / 'autopilot.log').read_text(), 60, 'adoption') and state()['match']['pid'] == job_pid and state()['match']['tries'] == 1)
    check('match keeps going', wait(lambda: lines(st_file) > before, 300, 'progress'))
    kill(job_pid); time.sleep(2); at_kill = lines(st_file); head = st_file.read_text().splitlines()[:at_kill - 1]
    check('killed job is started again (second try)', wait(lambda: state()['match']['tries'] == 2 and state()['match']['status'] == 'running', 120, 'retry'))
    check('match finishes', wait(lambda: state()['match']['status'] == 'done', 3600, 'match end'))
    now = st_file.read_text().splitlines()
    check(f'resumed, not restarted: earlier results unchanged ({at_kill} lines at the kill)', now[:len(head)] == head)
    final = [l for l in (O / 'jobs/match.log').read_text(errors='replace').splitlines() if l.startswith('final:')]
    check(f'final result has exactly {PAIRS} pairs: {final[-1][:80] if final else None}', bool(final) and f'pairs  {PAIRS} games  {2 * PAIRS}' in final[-1])
    check('training writes a mid-epoch checkpoint', wait(lambda: (run / 'checkpoint.pt').exists(), 3600, 'checkpoint'))
    time.sleep(3); kill(state()['train']['pid'])
    check('training is started again', wait(lambda: state()['train']['tries'] == 2 and state()['train']['status'] == 'running', 120, 'retry'))
    check('training finishes', wait(lambda: state()['train']['status'] == 'done', 3600, 'training end'))
    out = (O / 'jobs/train.log').read_text(errors='replace'); steps = [json.loads(l)['step'] for l in (run / 'metrics.jsonl').read_text().splitlines() if '"step"' in l]
    check('training resumed from the checkpoint: ' + next((l for l in out.splitlines() if l.startswith('resumed at step')), 'no resume line'), 'resumed at step' in out)
    check('training reached its end', 'training finished' in out and len(steps) > 0)
    (O / 'EXIT').write_text('end'); wait(lambda: p.poll() is not None, 30, 'exit')
    log('RESULT ' + ('PASS' if not check.bad else f'FAIL ({check.bad})')); return 1 if check.bad else 0
if __name__ == '__main__': sys.exit(main())
