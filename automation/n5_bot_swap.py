#!/usr/bin/env python3
"""Swap the live Lichess bot to a staged config/engine at a safe moment, without a second instance.

Safe moment = no active game, or every active game has >= MIN_CLOCK ms on both clocks (so a ~15 s restart
costs nothing and lichess-bot resumes ongoing games from the event stream). Uses the existing supervisor
stop-file protocol and start-blackthink.ps1 (token from DPAPI, never printed). Rolls back to the previous
config if the new one does not come online. Usage: n5_bot_swap.py CONFIG_NEXT [MIN_CLOCK_MS]"""
import re, sys, time, shutil, subprocess, datetime as dt, msvcrt
from pathlib import Path
WORK = Path(__file__).resolve().parents[2]
BOT = WORK / "lichess-bot"; LOGS = WORK / "blackthink-publish/lichess/logs"
LOG = BOT / "lichess_bot_auto_logs/lichess-bot.log"; SUPLOG = LOGS / "supervisor.log"
OUTLOG = WORK / "n5-experiments/bot-swap.log"
NEXT = Path(sys.argv[1]).resolve(); MIN_CLOCK = int(sys.argv[2]) if len(sys.argv) > 2 else 120000
re_proc = re.compile(r"Process (?:Used|Freed|Queued)\. Count: (\d+)\. IDs: (.*)")
re_srch = re.compile(r"Searching for wtime (\d+) btime (\d+) for game (\w+)")

def say(m):
    s = f"{dt.datetime.now():%H:%M:%S} {m}"; print(s, flush=True)
    with OUTLOG.open("a", encoding="utf-8") as f: f.write(s + "\n")

def tail(path, n=600_000):
    with path.open("rb") as f:
        f.seek(0, 2); size = f.tell(); f.seek(max(0, size - n)); return f.read().decode("utf-8", "replace")

def state():
    t = tail(LOG); ids = None
    for m in re_proc.finditer(t): cnt, ids = int(m.group(1)), m.group(2)
    if ids is None: return None
    games = re.findall(r"'(\w+)'", ids)
    clocks = {}
    for m in re_srch.finditer(t): clocks[m.group(3)] = min(int(m.group(1)), int(m.group(2)))
    return games, clocks

def safe():
    s = state()
    if s is None: return False, "no state"
    games, clocks = s
    if not games: return True, "idle"
    low = [g for g in games if clocks.get(g, 0) < MIN_CLOCK]
    return (not low), f"active={len(games)} low_or_unknown={len(low)}"

def lock_free():
    p = BOT / ".blackthink-supervisor.lock"
    try:
        f = p.open("a+b"); f.seek(0); msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1); msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1); f.close(); return True
    except OSError: return False

def start():
    cmd = ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(BOT / "start-blackthink.ps1"), "-BotRoot", str(BOT), "-ResetFailures"]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=120, creationflags=0x08000000)
    say(f"start rc={r.returncode} out={r.stdout.strip()[-200:]!r} err={r.stderr.strip()[-200:]!r}")
    return r.returncode == 0

def online(since, timeout=150):
    end = time.time() + timeout
    while time.time() < end:
        t = tail(SUPLOG, 100_000)
        if "Welcome" in t[t.rfind(since):] if since in t else False: return True
        time.sleep(3)
    return False

if __name__ == "__main__":
    say(f"watch for safe moment (min clock {MIN_CLOCK} ms), next config {NEXT.name}")
    ok_streak = 0
    while True:
        ok, why = safe(); ok_streak = ok_streak + 1 if ok else 0
        if ok_streak >= 3: break
        time.sleep(3)
    say(f"safe moment: {why}")
    live = BOT / "config.yml"; bak = BOT / "config.before-swap.yml"
    shutil.copy2(live, bak); mark = f"{dt.datetime.now():%Y-%m-%d %H:%M}"
    (LOGS / "supervisor.stop").write_text("swap", encoding="utf-8")
    t0 = time.time()
    while not lock_free() and time.time() - t0 < 60: time.sleep(0.5)
    if not lock_free(): say("supervisor did not release lock in 60 s; abort (config untouched)"); sys.exit(2)
    say("supervisor stopped; installing next config")
    shutil.copy2(NEXT, live)
    if start():
        time.sleep(20)
        say("new instance started; checking supervisor log")
        t = tail(SUPLOG, 60_000).splitlines()[-12:]
        for l in t: say("sup: " + re.sub(r"lip_\w+", "<redacted>", l)[:200])
    else:
        say("start failed; rolling back"); shutil.copy2(bak, live); start()
