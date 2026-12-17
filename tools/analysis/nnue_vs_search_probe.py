#!/usr/bin/env python3
"""NNUE-error vs search-error probe (WRITTEN, NOT RUN overnight). RC1 engine + A8F net, Stockfish as judge.

Positions: CSV with a 'fen' column (optional 'played_uci','best_uci'), JSONL(.gz) with 'fen', or the defaults: the 600 mid-sep
positions plus pawn-break-flagged error positions of errors-a8f.json (best_uci is a pawn break, played is not).
Per position (A8F = engine+net, all single thread):
 (i)   static eval (go nodes 1) vs deep eval (--deep nodes, 64k) vs SF 64k. Summary: NNUE error = static-vs-deep gap relative to SF
       after a linear rescale (least squares a*x+b of SF onto A8F-deep over all rows; residual of static is reported, as is the deep residual).
 (ii)  A8F bestmove at 1 / 5k / 25k / 100k nodes: agreement with the SF-best move and whether it is a pawn break (error_themes.is_break).
 (iii) forced-move probe: B = SF-best move if it is a pawn break, else the SF-preferred pawn break (SF restricted to break moves);
       P = played move (CSV) else A8F's 25k choice. Position after B and after P is evaluated by A8F static and deep(100k), from the
       mover's point of view. Classification:
         OK           A8F with 1 node already finds the SF-best move
         SEARCH-FIX   not OK, but the 25k choice equals the SF-best move (more search fixes it)
         NNUE-BLIND   100k choice != SF-best AND deep(100k) eval of B-line < deep eval of P-line (A8F's own evaluation prefers the played line)
         NEEDS-DEPTH  everything else
Resumable: output JSONL is appended per position, finished FENs are skipped on restart. --workers N processes (default 1).
Expected runtime: ~400k A8F nodes + ~100k SF nodes per position; ~700-1300 positions on 14 workers ~ 20-40 min (depends on nps of the h512 net).
"""
import argparse, csv, gzip, json, sys
from multiprocessing import Pool
from pathlib import Path
import chess, chess.engine

W = Path(__file__).resolve().parents[3]
ART = W / "bt-nr/docs/V0.5/artifacts/n6-a8f-analysis"
EXE = W / "n51-night-2026-12-12/n6pilot/rc-package1/package/blackthink.exe"
NET = W / "gen2-run/champions/h512-a8f.bnn"
SF = W / "stockfish/stockfish/stockfish-windows-x86-64-universal.exe"
BUDGETS = (1, 5000, 25000, 100000)
CAP = 1000


def is_break(b, m):  # identical to error_themes.is_break
    if b.piece_type_at(m.from_square) != chess.PAWN:
        return False
    if b.is_capture(m):
        return True
    c = b.turn
    b2 = b.copy(stack=False); b2.push(m)
    return any(b2.piece_type_at(t) == chess.PAWN and b2.color_at(t) != c for t in b2.attacks(m.to_square))


def cp(info, pov):
    return max(-CAP, min(CAP, info["score"].pov(pov).score(mate_score=10000)))


def load_positions(args):
    rows = []
    for p in args.positions or []:
        p = Path(p)
        op = gzip.open if p.suffix == ".gz" else open
        with op(p, "rt", encoding="utf-8-sig") as f:
            if ".csv" in p.suffixes:
                rows += list(csv.DictReader(f))
            else:
                rows += [json.loads(l) for l in f if l.strip()]
    if not args.positions:
        with gzip.open(ART / "mid-sep.jsonl.gz", "rt", encoding="utf-8") as f:
            rows += [{"fen": json.loads(l)["fen"], "src": "mid-sep"} for l in f if l.strip()]
        for r in json.loads((ART / "errors-a8f.json").read_text(encoding="utf-8")):
            try:
                b = chess.Board(r["fen"]); mb = chess.Move.from_uci(r["best_uci"]); mp = chess.Move.from_uci(r["played_uci"])
            except Exception:
                continue
            if mb in b.legal_moves and mp in b.legal_moves and mb != mp and is_break(b, mb) and not is_break(b, mp) and b.occupied.bit_count() >= 14:
                rows.append({"fen": r["fen"], "played_uci": r["played_uci"], "best_uci": r["best_uci"], "src": "break-error"})
    seen, out = set(), []
    for r in rows:
        if r["fen"] not in seen:
            seen.add(r["fen"]); out.append(r)
    return out


_E = {}


def engines():
    if not _E:
        a = chess.engine.SimpleEngine.popen_uci(str(EXE)); a.configure({"EvalFile": str(NET), "Threads": 1, "Hash": 64, "Move Overhead": 0})
        s = chess.engine.SimpleEngine.popen_uci(str(SF)); s.configure({"Threads": 1, "Hash": 64})
        _E["a"], _E["s"] = a, s
    return _E["a"], _E["s"]


def probe(job):
    row, deep, sfn = job
    a, s = engines()
    for e in (a, s):
        try: e.protocol.send_line("ucinewgame")
        except Exception: pass
    b = chess.Board(row["fen"]); c = b.turn
    out = {"fen": row["fen"], "src": row.get("src")}
    ai = {n: a.analyse(b, chess.engine.Limit(nodes=n)) for n in sorted(set(BUDGETS + (deep,)))}
    sf = s.analyse(b, chess.engine.Limit(nodes=sfn))
    best = sf["pv"][0]
    out.update(static=cp(ai[1], c), deep=cp(ai[deep], c), sf=cp(sf, c), sf_best=best.uci(), sf_best_is_break=is_break(b, best))
    out["moves"] = {str(n): ai[n]["pv"][0].uci() for n in BUDGETS}
    out["agree"] = {str(n): ai[n]["pv"][0] == best for n in BUDGETS}
    out["choice_is_break"] = {str(n): is_break(b, ai[n]["pv"][0]) for n in BUDGETS}
    # forced-move probe
    if best in b.legal_moves and is_break(b, best):
        B = best
    else:
        brk = [m for m in b.legal_moves if is_break(b, m)]
        B = s.analyse(b, chess.engine.Limit(nodes=sfn // 2), root_moves=brk)["pv"][0] if brk else None
    P = chess.Move.from_uci(row["played_uci"]) if row.get("played_uci") else ai[25000]["pv"][0]
    out["break_move"] = B.uci() if B else None; out["played_move"] = P.uci()
    def line(m):
        if m is None: return None
        b2 = b.copy(stack=False); b2.push(m)
        if b2.is_game_over(): return {"static": None, "deep": None}
        return {"static": -cp(a.analyse(b2, chess.engine.Limit(nodes=1)), b2.turn), "deep": -cp(a.analyse(b2, chess.engine.Limit(nodes=BUDGETS[-1])), b2.turn)}
    out["line_break"], out["line_played"] = line(B), line(P)
    lb, lp = out["line_break"], out["line_played"]
    if out["agree"]["1"]: cls = "OK"
    elif out["agree"]["25000"]: cls = "SEARCH-FIX"
    elif (not out["agree"]["100000"] and lb and lp and lb["deep"] is not None and lp["deep"] is not None and lb["deep"] < lp["deep"]): cls = "NNUE-BLIND"
    else: cls = "NEEDS-DEPTH"
    out["class"] = cls
    return out


def summarize(rows):
    import statistics as S
    n = len(rows)
    xs = [r["sf"] for r in rows]; ys = [r["deep"] for r in rows]
    mx, my = S.mean(xs), S.mean(ys)
    var = sum((x - mx) ** 2 for x in xs) or 1.0
    k = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / var; q = my - k * mx
    resid = lambda key: S.mean(abs(r[key] - (k * r["sf"] + q)) for r in rows)
    cls = {}
    for r in rows: cls[r["class"]] = cls.get(r["class"], 0) + 1
    by_src = {}
    for r in rows: by_src.setdefault(r.get("src"), {}).setdefault(r["class"], 0); by_src[r.get("src")][r["class"]] += 1
    return {"n": n, "rescale_deep_vs_sf": {"slope": round(k, 3), "intercept": round(q, 1)},
            "mean_abs_resid_vs_rescaled_sf": {"static": round(resid("static"), 1), "deep": round(resid("deep"), 1)},
            "mean_abs_static_minus_deep": round(S.mean(abs(r["static"] - r["deep"]) for r in rows), 1),
            "top_move_agreement_with_sf": {b: round(sum(r["agree"][b] for r in rows) / n, 3) for b in map(str, BUDGETS)},
            "share_choice_is_break": {b: round(sum(r["choice_is_break"][b] for r in rows) / n, 3) for b in map(str, BUDGETS)},
            "classes": cls, "classes_by_source": by_src}


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--positions", nargs="*", help="CSV (fen column) / JSONL(.gz); default mid-sep + break-flagged errors")
    ap.add_argument("--out", default="nnue-vs-search-probe.jsonl")
    ap.add_argument("--summary", default=None)
    ap.add_argument("--workers", type=int, default=1)
    ap.add_argument("--deep", type=int, default=64000)
    ap.add_argument("--sf-nodes", type=int, default=64000)
    ap.add_argument("--limit", type=int, default=None)
    a = ap.parse_args()
    rows = load_positions(a)[: a.limit]
    out = Path(a.out)
    done = {}
    if out.exists():
        for l in out.read_text().splitlines():
            if l.strip():
                r = json.loads(l); done[r["fen"]] = r
    todo = [(r, a.deep, a.sf_nodes) for r in rows if r["fen"] not in done]
    print(f"{len(rows)} positions, {len(done)} done, {len(todo)} to do", file=sys.stderr)
    with open(out, "a") as f:
        it = Pool(a.workers).imap_unordered(probe, todo) if a.workers > 1 else map(probe, todo)
        for r in it:
            done[r["fen"]] = r; f.write(json.dumps(r) + "\n"); f.flush()
    allr = [done[r["fen"]] for r in rows if r["fen"] in done]
    summ = summarize(allr) if allr else {}
    Path(a.summary or str(out) + ".summary.json").write_text(json.dumps(summ, indent=1))
    print(json.dumps(summ, indent=1))


if __name__ == "__main__":
    main()
