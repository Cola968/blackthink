#!/usr/bin/env python3
"""N6 gross-miss diagnosis (read-only on suite/report/nets; writes only into --out).

Per position (from the 504 dev report with arms A=N5.1, A0=H512, B0=H512x0.78):
  * Stockfish reference (assessment only, never labels): MultiPV 3 at 1M and 3M nodes, 12M if unstable;
    restricted score for every Blackthink move not in the MultiPV list.
  * Blackthink, each net, same exe/options, fresh game state per call (python-chess game=object()):
      regular 25k/100k/500k nodes; forced (searchmoves) reference move and each original miss move at the
      same budgets; 12 ms (x3) time-budget runs.
  * verified single-rule switches on A0/B0 at 25k/100k: RFP off, Futility off, NMP~off, SEEPrune off, weak LMR.
    A switch is "verified" per position only if it changes the node count of a fixed depth-9 search.
Resume-safe: positions already in positions.jsonl are skipped. Needs exclusive CPU (--exclusive-cpu-confirmed).
"""
import argparse, hashlib, json, time
from pathlib import Path
import chess, chess.engine

SWITCHES = {"RFP_off": {"RFPDepth": 0}, "Futility_off": {"Futility": 0}, "NMP_minoff": {"NMPMinDepth": 12},
            "SEEPrune_off": {"SEEPrune": 0}, "LMR_weak": {"LMRBase": 0, "LMRDiv": 600}}
DEFAULTS = {"RFPDepth": 6, "Futility": 1, "NMPMinDepth": 3, "SEEPrune": 1, "LMRBase": 75, "LMRDiv": 225}
BUDGETS = (25000, 100000, 500000)


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def pack(info, board):
    pv = info.get("pv", [])
    sc = info.get("score")
    return {"move": pv[0].uci() if pv else None, "cp": sc.pov(board.turn).score(mate_score=10000) if sc else None,
            "depth": info.get("depth"), "seldepth": info.get("seldepth"), "nodes": info.get("nodes"),
            "lower": bool(info.get("lowerbound")), "upper": bool(info.get("upperbound")),
            "pv": [m.uci() for m in pv[:8]]}


def bt(eng, board, limit, moves=None):
    return pack(eng.analyse(board, limit, root_moves=moves, game=object(), info=chess.engine.INFO_ALL), board)


def sf_multi(sf, board, nodes, n=3):
    infos = sf.analyse(board, chess.engine.Limit(nodes=nodes), multipv=n, game=object())
    out = []
    for i in infos:
        pv = i.get("pv", [])
        if pv:
            out.append({"move": pv[0].uci(), "cp": i["score"].pov(board.turn).score(mate_score=10000),
                        "depth": i.get("depth"), "pv": [m.uci() for m in pv[:10]]})
    return out


def sf_move(sf, board, move, nodes):
    i = sf.analyse(board, chess.engine.Limit(nodes=nodes), root_moves=[chess.Move.from_uci(move)], game=object())
    return i["score"].pov(board.turn).score(mate_score=10000)


def reference(sf, board, extra_moves):
    r1 = sf_multi(sf, board, 1_000_000)
    r3 = sf_multi(sf, board, 3_000_000)
    stable = bool(r1 and r3 and r1[0]["move"] == r3[0]["move"] and abs(r1[0]["cp"] - r3[0]["cp"]) <= 40)
    top = r3
    if not stable:
        top = sf_multi(sf, board, 12_000_000)
    scores = {m["move"]: m["cp"] for m in top}
    for mv in extra_moves:
        if mv not in scores:
            scores[mv] = sf_move(sf, board, mv, 3_000_000 if stable else 12_000_000)
    return {"stable_1M_vs_3M": stable, "multipv": top, "move_scores": scores}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--report", required=True); ap.add_argument("--exe", required=True); ap.add_argument("--judge", required=True)
    ap.add_argument("--net-A", required=True); ap.add_argument("--net-A0", required=True); ap.add_argument("--net-B0", required=True)
    ap.add_argument("--out", required=True); ap.add_argument("--priority", type=int, nargs="*", default=[])
    ap.add_argument("--exclusive-cpu-confirmed", action="store_true")
    a = ap.parse_args()
    if not a.exclusive_cpu_confirmed:
        raise SystemExit("exclusive CPU slot required")
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    pj = out / "positions.jsonl"
    done = {json.loads(l)["idx"] for l in pj.read_text().splitlines()} if pj.exists() else set()
    rep = json.loads(Path(a.report).read_text())
    r25, r12 = rep["results"]["25k"]["rows"], rep["results"]["12ms"]["rows"]
    sel = [i for i in range(len(r25)) if any(r[n]["gross"] for r in (r25[i], r12[i]) for n in ("A0", "B0"))]
    order = [i for i in a.priority if i in range(len(r25))] + [i for i in sel if i not in a.priority]
    meta = {"exe_sha256": sha(a.exe), "judge_sha256": sha(a.judge), "nets": {k: sha(getattr(a, "net_" + k)) for k in ("A", "A0", "B0")},
            "report_sha256": sha(a.report), "positions": order, "started": time.strftime("%F %T")}
    (out / "meta.json").write_text(json.dumps(meta, indent=1))
    base = {"Threads": 1, "Hash": 128, "Move Overhead": 0, "OwnBook": False}
    with chess.engine.SimpleEngine.popen_uci(a.judge, timeout=120) as sf:
        sf.configure({"Threads": 1, "Hash": 256})
        engs = {}
        for k in ("A", "A0", "B0"):
            e = chess.engine.SimpleEngine.popen_uci(a.exe, timeout=120)
            e.configure({**base, "EvalFile": getattr(a, "net_" + k)}); e.ping(); engs[k] = e
        try:
            for n, i in enumerate(order, 1):
                if i in done:
                    continue
                t0 = time.time()
                row25, row12 = r25[i], r12[i]
                board = chess.Board(row25["fen"])
                miss = sorted({row[k]["move"] for row in (row25, row12) for k in ("A0", "B0", "A") if row[k]["gross"]})
                orig = {k: {"25k": row25[k], "12ms": row12[k]} for k in ("A", "A0", "B0")}
                allmoves = {row[k]["move"] for row in (row25, row12) for k in ("A", "A0", "B0")}
                ref = reference(sf, board, sorted(allmoves))
                best = ref["multipv"][0]["move"]
                forced_moves = [best] + [m for m in miss if m != best]
                rec = {"idx": i, "fen": row25["fen"], "category": row25["category"], "judge_best_cp_report": row25["judge_best_cp"],
                       "report": {k: {b: {"move": orig[k][b]["move"], "loss": orig[k][b]["loss_cp"], "gross": orig[k][b]["gross"]}
                                  for b in ("25k", "12ms")} for k in orig},
                       "stockfish": ref, "sf_best": best, "forced_moves": forced_moves, "nets": {}}
                for k, e in engs.items():
                    d = {"regular": {str(b): bt(e, board, chess.engine.Limit(nodes=b)) for b in BUDGETS},
                         "forced": {m: {str(b): bt(e, board, chess.engine.Limit(nodes=b), [chess.Move.from_uci(m)]) for b in BUDGETS}
                                    for m in forced_moves},
                         "time12ms": [bt(e, board, chess.engine.Limit(time=0.012)) for _ in range(3)]}
                    if k in ("A0", "B0"):
                        sw = {}
                        d9 = bt(e, board, chess.engine.Limit(depth=9))["nodes"]
                        for name, opt in SWITCHES.items():
                            e.configure(opt)
                            nd = bt(e, board, chess.engine.Limit(depth=9))["nodes"]
                            sw[name] = {"verified_changes_tree": nd != d9, "nodes_d9": [d9, nd],
                                        **{str(b): bt(e, board, chess.engine.Limit(nodes=b)) for b in (25000, 100000)}}
                            e.configure({kk: DEFAULTS[kk] for kk in opt})
                        d["switches"] = sw
                    rec["nets"][k] = d
                with pj.open("a", encoding="utf-8") as f:
                    f.write(json.dumps(rec) + "\n")
                print(f"[{n}/{len(order)}] idx {i} {row25['category']} done in {time.time()-t0:.0f}s", flush=True)
        finally:
            for e in engs.values():
                e.quit()
    print("ALL DONE", flush=True)


if __name__ == "__main__":
    main()
