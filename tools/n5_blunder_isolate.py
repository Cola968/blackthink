#!/usr/bin/env python3
"""Stage 2 of the blunder audit: isolate the cause of each candidate position of tools/n5_blunder_audit.py (eval_loss, hung_piece).

For every candidate (position before the blamed own move) and every net (N4, N4b-B1, later A3) it searches at staged node budgets
(100k, 1M, 5M; 20M only with --deep for unexplained single cases) the free best move and the historical move (root_moves), same engine, same
hash (cleared per search), claim-free. A candidate is 'reproducible' for a net when at some budget the played move scores >= GAP cp below the
best move. For reproducible cases (B1, 1M) it then switches ONE thing at a time: no null move, no LMR, no TT cutoffs, classical eval (no net),
hybrid eval, full-refresh accumulator verification (counts mismatches). Classification (a pruning switch alone never proves a bug):
  bug_confirmed      accumulator mismatch > 0 (incremental != full refresh) or an illegal/invalid result
  search_pruning     switching one search component off removes the gap (played move no longer >= GAP/2 worse) at equal nodes
  depth_limited      gap < 100 at 100k for B1 but >= GAP at 1M or 5M (a deeper search avoids it)
  eval_disagreement  nets (or classical vs NNUE) differ by >= 250 cp on the played move at the same budget
  not_reproduced     current engine agrees with the historical move within GAP/2 at all budgets
  persistent         gap >= GAP at every budget for B1 and no switch helps (needs 20M / human review)
usage: n5_blunder_isolate.py STAGE1.json OUT.json ENGINE NET_N4 NET_B1 [NET_A3] [--gap 150] [--deep] [--limit N] [--games id,id]"""
import json, sys, time
from pathlib import Path
import chess, chess.engine

BUDGETS = (100_000, 1_000_000, 5_000_000)


def open_engine(exe, net, options=None):
    e = chess.engine.SimpleEngine.popen_uci([str(exe)], stderr=None)
    o = {"Hash": 128}
    if net: o["EvalFile"] = str(net)
    o.update(options or {})
    for k, v in list(o.items()):
        if k not in e.options: o.pop(k)  # hidden diagnostic options are accepted by the engine but not advertised
    e.configure(o)
    for k, v in (options or {}).items():
        if k not in e.options: e.protocol.send_line(f"setoption name {k} value {v}")
    e.ping(); return e


def acc_mismatches(exe, net, board, played, nodes=300_000):
    """Raw UCI session with DiagVerifyAcc: every NNUE evaluation inside the search (and along the actual game line) is compared with a
    full scalar refresh of both accumulators; returns the number of mismatches (0 = incremental updates are exact for this position)."""
    import subprocess
    p = subprocess.Popen([str(exe)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1)
    def send(s): p.stdin.write(s + "\n"); p.stdin.flush()
    def until(prefix):
        for line in p.stdout:
            if line.startswith(prefix): return line
    send("uci"); until("uciok"); send(f"setoption name EvalFile value {net}"); send("setoption name DiagVerifyAcc value true")
    send("isready"); until("readyok")
    send(f"position fen {board.fen()}"); send(f"go nodes {nodes}"); until("bestmove")
    send(f"position fen {board.fen()} moves {played.uci()}"); send(f"go nodes {nodes}"); until("bestmove")
    send("accmismatch"); line = until("info string accmismatch"); send("quit"); p.wait(timeout=10)
    return int(line.split()[-1])


def score_pair(e, board, played, nodes):
    e.protocol.send_line("ucinewgame"); e.ping()
    best = e.analyse(board, chess.engine.Limit(nodes=nodes))
    e.protocol.send_line("ucinewgame"); e.ping()
    alt = e.analyse(board, chess.engine.Limit(nodes=nodes), root_moves=[played])
    sc = lambda i: i["score"].pov(board.turn).score(mate_score=30000)
    return {"best": best["pv"][0].uci(), "best_score": sc(best), "played_score": sc(alt), "gap": sc(best) - sc(alt), "same": best["pv"][0] == played}


def candidates(stage1, games=None):
    out = []
    for g in stage1["detail"]:
        if g["src"] == "" and g["net"] == "": continue  # builds before N4 are not reproducible with the current nets
        if games and g["id"] not in games: continue
        for e in g["events"]:
            if e["kind"] == "eval_loss" and not e["lost_already"] and "time_trouble" not in e["themes"]:
                out.append({"game": g["id"], "opp": g["opp"], "build": f"{g['src']}/{g['net']}", "kind": "eval_loss", "ply": e["ply"], "fen": e["fen_before"], "played": e["uci"], "san": e["move"], "themes": e["themes"], "depth": e["depth"]})
            elif e["kind"] == "hung_piece":
                out.append({"game": g["id"], "opp": g["opp"], "build": f"{g['src']}/{g['net']}", "kind": "hung_piece", "ply": e["ply"], "fen": e["fen_before"], "played": e["uci"], "san": e["move"], "themes": [], "depth": None})
    seen = set(); res = []
    for c in out:
        k = (c["game"], c["ply"])
        if k not in seen: seen.add(k); res.append(c)
    return res


def classify(c, gap):
    m = c["matrix"]; b1 = m.get("B1", {}); sw = c.get("switches", {})
    if c.get("acc_mismatch", 0) > 0: return "bug_confirmed"
    g = {n: b1[n]["gap"] for n in b1}
    if not g or max(g.values()) < gap / 2: return "not_reproduced"
    if "100000" in g and g["100000"] < 100 and max(g.get("1000000", 0), g.get("5000000", 0)) >= gap: return "depth_limited"
    help_ = [k for k, v in sw.items() if k.startswith("no_") and v["gap"] < gap / 2]
    if help_: return "search_pruning:" + ",".join(help_)
    n4 = m.get("N4", {}); dis = [n for n in g if n in n4 and abs(n4[n]["played_score"] - b1[n]["played_score"]) >= 250]
    if dis or ("classical" in sw and abs(sw["classical"]["played_score"] - b1.get("1000000", {}).get("played_score", 0)) >= 250): return "eval_disagreement"
    return "persistent" if min(g.values()) >= gap else "depth_limited"


def main():
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    gap = int(sys.argv[sys.argv.index("--gap") + 1]) if "--gap" in sys.argv else 150
    limit = int(sys.argv[sys.argv.index("--limit") + 1]) if "--limit" in sys.argv else 10 ** 9
    games = set(sys.argv[sys.argv.index("--games") + 1].split(",")) if "--games" in sys.argv else None
    deep = "--deep" in sys.argv
    stage1 = json.loads(Path(a[0]).read_text()); outp = Path(a[1]); exe = a[2]
    nets = {"N4": a[3], "B1": a[4]}
    if len(a) > 5: nets["A3"] = a[5]
    done = {}
    if outp.exists(): done = {(c["game"], c["ply"]): c for c in json.loads(outp.read_text())["candidates"]}
    cands = candidates(stage1, games)[:limit]
    engines = {n: open_engine(exe, p) for n, p in nets.items()}
    sw_eng = {"no_nmp": open_engine(exe, nets["B1"], {"DiagNoNMP": 1}), "no_lmr": open_engine(exe, nets["B1"], {"DiagNoLMR": 1}),
              "no_ttcut": open_engine(exe, nets["B1"], {"DiagNoTTCut": 1}), "classical": open_engine(exe, None),
              "hybrid": open_engine(exe, nets["B1"], {"EvalMode": "hybrid"})}
    results = []
    t0 = time.time()
    for i, c in enumerate(cands):
        key = (c["game"], c["ply"])
        if key in done: results.append(done[key]); continue
        b = chess.Board(c["fen"]); mv = chess.Move.from_uci(c["played"])
        c = dict(c); c["matrix"] = {}
        for n, e in engines.items():
            c["matrix"][n] = {str(nd): score_pair(e, b, mv, nd) for nd in BUDGETS}
        b1 = c["matrix"]["B1"]; rep = max(v["gap"] for v in b1.values()) >= gap
        c["switches"] = {}
        if rep:
            for n, e in sw_eng.items():
                c["switches"][n] = score_pair(e, b, mv, 1_000_000)
            c["acc_mismatch"] = acc_mismatches(exe, nets["B1"], b, played=mv)
            if deep: c["deep20M"] = score_pair(engines["B1"], b, mv, 20_000_000)
        c["class"] = classify(c, gap); results.append(c)
        if (i + 1) % 5 == 0:
            outp.write_text(json.dumps({"gap": gap, "budgets": BUDGETS, "nets": nets, "candidates": results}, indent=1))
            print(f"{i + 1}/{len(cands)} {time.time() - t0:.0f}s", flush=True)
    outp.write_text(json.dumps({"gap": gap, "budgets": BUDGETS, "nets": nets, "candidates": results}, indent=1))
    from collections import Counter
    print(Counter(c["class"].split(":")[0] for c in results))
    for e in list(engines.values()) + list(sw_eng.values()): e.quit()


if __name__ == "__main__":
    main()
