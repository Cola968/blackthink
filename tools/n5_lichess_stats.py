#!/usr/bin/env python3
"""Lichess bot statistics from saved PGNs: score/performance by time-control class, search depth from the engine's own [%eval,depth] notes,
and per-game eval drops of Blackthink's own moves (candidates for blunder analysis). usage: n5_lichess_stats.py PGN_DIR SINCE(YYYY.MM.DD HH:MM) OUT.json"""
import json, math, re, sys
from pathlib import Path
import chess.pgn
def tc_class(tc):
    try: base, inc = (int(x) for x in tc.split("+"))
    except Exception: return "other"
    est = base + 40 * inc
    return "bullet" if est < 180 else "blitz" if est < 480 else "rapid" if est < 1500 else "classical"
def main(d, since, out):
    games = []
    for f in sorted(Path(d).glob("*.pgn")):
        with open(f, encoding="utf-8", errors="replace") as fh:
            g = chess.pgn.read_game(fh)
        if not g: continue
        h = g.headers
        if f"{h.get('UTCDate','')} {h.get('UTCTime','')[:5]}" < since: continue
        if h.get("BlackthinkNNUESHA256", "")[:8] != "0f7ad3ea": continue
        me_white = h.get("White") == "Blackthink"
        res = h.get("Result"); 
        if res not in ("1-0", "0-1", "1/2-1/2"): continue
        s = 0.5 if res == "1/2-1/2" else 1.0 if (res == "1-0") == me_white else 0.0
        opp = int(h.get("BlackElo" if me_white else "WhiteElo", "0") or 0)
        # engine notes: variations hold the engine's own pv with a trailing [%eval cp,depth]
        depths, evals = [], []
        node = g; board = g.board()
        for ply, n in enumerate(g.mainline()):
            mover_white = (ply % 2 == 0)
            for var in n.parent.variations[1:] if n.parent else []:
                m = re.search(r"\[%eval (-?[\d.]+|#-?\d+),(\d+)\]", var.comment or "")
                if not m and var.variations: pass
            # variations are nested on the last node of the pv line
            for var in n.parent.variations[1:]:
                last = var
                while last.variations: last = last.variations[0]
                m = re.search(r"\[%eval (-?[\d.]+|#-?\d+),(\d+)\]", last.comment or "")
                if m and mover_white == me_white:
                    depths.append(int(m.group(2)))
                    v = m.group(1); evals.append((ply, 10000 if v.startswith("#") and not v.startswith("#-") else -10000 if v.startswith("#") else float(v) * 100))
        drops = []
        for (p0, e0), (p1, e1) in zip(evals, evals[1:]):
            sgn = 1 if me_white else -1
            # evals are from white's view in lichess-bot notes
            if (e0 - e1) * sgn >= 150: drops.append({"ply": p1, "from_cp": e0, "to_cp": e1})
        games.append({"id": h.get("GameId"), "tc": h.get("TimeControl"), "cls": tc_class(h.get("TimeControl", "")), "opp": h.get("Black" if me_white else "White"),
                      "opp_elo": opp, "score": s, "color": "W" if me_white else "B", "term": h.get("Termination"), "depths": depths, "drops": drops})
    agg = {}
    for cls in ("bullet", "blitz", "rapid", "classical", "all"):
        gs = [x for x in games if cls == "all" or x["cls"] == cls]
        if not gs: continue
        n = len(gs); sc = sum(x["score"] for x in gs) / n; oe = sum(x["opp_elo"] for x in gs) / n
        pe = min(max(sc, 0.5 / n), 1 - 0.5 / n); perf = oe + 400 * math.log10(pe / (1 - pe))
        dd = sorted(d for x in gs for d in x["depths"])
        agg[cls] = {"games": n, "W/D/L": [sum(x["score"] == 1 for x in gs), sum(x["score"] == .5 for x in gs), sum(x["score"] == 0 for x in gs)], "score": round(sc, 3),
                    "avg_opp_elo": round(oe), "performance": round(perf), "depth_median": dd[len(dd) // 2] if dd else None, "depth_p10_p90": [dd[len(dd) // 10], dd[len(dd) * 9 // 10]] if dd else None}
    Path(out).write_text(json.dumps({"summary": agg, "games": games}, indent=1))
    for k, v in agg.items(): print(k, v)
    print("games with eval drops >=150cp in own play:", [(x["id"], x["cls"], x["score"], len(x["drops"])) for x in games if x["drops"]][:12])
main(*sys.argv[1:4])
