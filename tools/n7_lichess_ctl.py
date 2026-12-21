#!/usr/bin/env python3
"""Lichess controller (owner order 2026-12-20): runs the (already configured) supervised Blackthink bot while it is compatible with the resource plan.
 * While the bot runs it holds a cpu_fixed lease with 2 units (its 2 engine threads) => selfplay/fixed-node work is arbitrated by the normal lease rules.
 * An exclusive time-based test (cpu_tc ticket or lease) triggers an automatic pause: the controller waits until no game is running (a blackthink.exe of the Lichess engine dir exists
   only while a game is played; the supervisor would kill a game in progress), then writes the cooperative supervisor.stop marker, waits for the supervisor to end and releases the lease.
   After the exclusive stage is over it restarts the bot (start-blackthink-secure.ps1: token from the DPAPI file, never printed here).
 * Pause/stop switches (files): gen2-run/lichess/PAUSE (pause, controller waits), gen2-run/lichess/STOP (controller ends after a graceful bot stop).
 * Everything is logged in gen2-run/lichess/ctl.log; the token is never read."""
import json, subprocess, sys, time
from pathlib import Path
W = Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work'); R = W / 'gen2-run'; sys.path.insert(0, str(W / 'bt-nr' / 'tools'))
from n6_leases import Lease, _dirs, _tickets, _leases, _blockers, cap_default
LI = W / 'blackthink-publish' / 'lichess'; C = R / 'lichess'; C.mkdir(exist_ok=True); ENGDIR = 'lichess\\engines\\gen13-c0'
def log(m): (C / 'ctl.log').open('a', encoding='utf-8').write(time.strftime('%F %T ') + m + '\n')
def ps(cmd):
    o = subprocess.run(['powershell', '-NoProfile', '-Command', cmd], capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=60); return o.stdout
def supervisor_pids():
    out = ps("Get-CimInstance Win32_Process | ? { $_.CommandLine -match 'supervise_bot\\.py' -and $_.Name -match 'python' } | % { $_.ProcessId }")
    return [int(x) for x in out.split() if x.strip().isdigit()]
def game_running():
    out = ps("Get-CimInstance Win32_Process -Filter \"Name='blackthink.exe'\" | ? { $_.ExecutablePath -like '*" + ENGDIR + "*' } | % { $_.ProcessId }")
    return bool(out.strip())
def exclusive_pending():
    """2026-12-21 owner order: only an exclusive TC test that is RUNNING or IMMEDIATELY READY stops the bot (a merely waiting ticket does not).
    Ready = the first cpu_tc ticket whose blockers (fairness ignored) are only the bot's own lease. A ticket behind a running fixed-node/selfplay job or another waiting ticket is not ready."""
    L = _dirs(R)
    if any(d.get('kind') == 'cpu_tc' for d in _leases(L)): return True
    tc = [t for t in _tickets(L) if t.get('kind') == 'cpu_tc']
    if not tc: return False
    try: blk = _blockers(L, tc[0], time.time(), tc[0].get('cap') or cap_default(), 0)
    except Exception: return True
    return not [b for b in blk if b.get('owner') != 'lichess']
def report():
    try: subprocess.run([sys.executable, str(W / 'bt-nr' / 'tools' / 'n7_lichess_report.py')], capture_output=True, timeout=120)
    except Exception: pass
def start_bot():
    o = subprocess.run(['powershell', '-NoProfile', '-ExecutionPolicy', 'RemoteSigned', '-File', str(LI / 'start-blackthink-secure.ps1')], capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=120, cwd=str(LI))
    log('start: ' + (o.stdout.strip() or o.stderr.strip())[:300].replace('\n', ' | '))
    return o.returncode == 0
def stop_bot():
    for _ in range(7200):                                   # wait for a game in progress (<= ~2 h) -- never kill a running game
        if not game_running(): break
        time.sleep(0.5)
    (LI / 'logs' / 'supervisor.stop').write_text('stop requested by n7_lichess_ctl ' + time.strftime('%F %T'))
    for _ in range(90):
        if not supervisor_pids(): log('bot stopped'); return True
        time.sleep(2)
    log('WARNING: supervisor still alive 3 min after stop marker'); return False
def single_instance():
    import os
    from n6_leases import pid_alive
    lk = C / 'ctl.lock'
    try:
        old = int(lk.read_text().strip()) if lk.exists() else 0
    except Exception: old = 0
    if old and old != os.getpid() and pid_alive(old): log(f'another controller (pid {old}) is alive -> exit'); return False
    lk.write_text(str(os.getpid())); return True
def main():
    if not single_instance(): return
    # the supervisor has its own lock; start-blackthink.ps1 refuses a second client; a foreign supervisor (not ours) is never started again or touched
    log('controller start pid ' + str(__import__('os').getpid()))
    while not (C / 'STOP').exists():
        if (C / 'PAUSE').exists() or exclusive_pending(): time.sleep(5); continue
        try:
            with Lease(R, 'cpu_fixed', units=2, owner='lichess', note='Lichess bot Gen13 c0 (2 threads, 1 game)', max_hold=12 * 3600, timeout=120, jump=True):
                if exclusive_pending(): continue
                if not supervisor_pids() and not start_bot(): log('start failed; retry in 5 min'); time.sleep(300); continue
                log('bot running; lease held'); t0 = time.time()
                while not (C / 'STOP').exists() and not (C / 'PAUSE').exists() and not exclusive_pending():
                    if not supervisor_pids(): log('supervisor not running'); break
                    time.sleep(3)
                log('pause/stop condition: ' + ('STOP' if (C / 'STOP').exists() else 'PAUSE' if (C / 'PAUSE').exists() else 'exclusive test pending' if exclusive_pending() else 'supervisor died'))
                if supervisor_pids(): stop_bot()
                report(); log('minutes online this session: %.1f' % ((time.time() - t0) / 60))
        except TimeoutError:
            time.sleep(30)
        except Exception as e:
            log('error ' + repr(e)); time.sleep(60)
    log('controller end')
if __name__ == '__main__': main()
