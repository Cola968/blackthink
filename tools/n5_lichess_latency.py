#!/usr/bin/env python3
"""Per-move Lichess overhead from lichess-bot DEBUG logs (read-only analysis, no network access).

For each own move n+1 (state S_n gave us the turn, POST at t_post, echo state S_{n+1}):
  consumed = clock_before + inc - clock_after   (server's view of the time our move took)
  local    = t_post_response - t_recv(S_n)      (bot's view: receive -> POST answered)
  extra    = consumed - local                   (latency invisible to the bot; Lichess lag compensation can make it < 0)
usage: n5_lichess_latency.py LOG [SINCE 'YYYY-MM-DD HH:MM']
"""
import re, sys, ast, datetime, json, statistics

LOG = sys.argv[1]
SINCE = sys.argv[2] if len(sys.argv) > 2 else "0000-00-00 00:00"
TS = r"(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d,\d{3})"
re_state = re.compile(TS + r".*Game state: (\{.*\})\s*$")
re_post = re.compile(TS + r".*POST /api/bot/game/(\w+)/move/(\w+)\?")

def T(s):
    return datetime.datetime.strptime(s, "%Y-%m-%d %H:%M:%S,%f").timestamp() * 1000

by_moves = {}
pend = None  # (t_post, uci, gid)
rows = []
with open(LOG, encoding="utf-8", errors="replace") as f:
    for line in f:
        if line[:16] < SINCE:
            continue
        if "POST /api/bot/game/" in line:
            m = re_post.match(line)
            if m:
                pend = (T(m.group(1)), m.group(3), m.group(2))
            continue
        if "Game state:" not in line:
            continue
        m = re_state.match(line)
        if not m:
            continue
        try:
            st = ast.literal_eval(m.group(2))
        except Exception:
            continue
        t = T(m.group(1))
        mv = st.get("moves", "").split()
        key = " ".join(mv)
        if pend and mv and mv[-1] == pend[1] and t - pend[0] < 2000:
            prev = by_moves.get(" ".join(mv[:-1]))
            if prev and len(mv) >= 6:
                t0, s0 = prev
                white = (len(mv) - 1) % 2 == 0  # mover of move n+1 = white if n even
                ck, ik = ("wtime", "winc") if white else ("btime", "binc")
                consumed = s0[ck] + s0[ik] - st[ck]
                local = pend[0] - t0
                base = s0["wtime"] + 0 if white else s0["btime"]
                rows.append(dict(gid=pend[2], ply=len(mv), consumed=consumed, local=local,
                                 extra=consumed - local, clock_before=s0[ck], inc=s0[ik]))
            pend = None
        by_moves[key] = (t, st)

def pct(v, p):
    v = sorted(v); k = (len(v) - 1) * p / 100
    f = int(k); c = min(f + 1, len(v) - 1)
    return v[f] + (v[c] - v[f]) * (k - f)

ex = [r["extra"] for r in rows]
out = {"moves": len(rows), "games": len({r["gid"] for r in rows})}
if ex:
    out["extra_ms"] = {p: round(pct(ex, p), 1) for p in (1, 5, 25, 50, 75, 95, 99)}
    out["extra_ms"]["max"] = max(ex); out["extra_ms"]["mean"] = round(statistics.mean(ex), 1)
    low = [r["extra"] for r in rows if r["clock_before"] < 20000]
    if low:
        out["extra_ms_clock_lt_20s"] = {"n": len(low), **{p: round(pct(low, p), 1) for p in (50, 95, 99)}}
    out["local_ms_median"] = round(statistics.median(r["local"] for r in rows), 1)
print(json.dumps(out, indent=1))
