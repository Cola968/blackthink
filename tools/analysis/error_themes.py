"""Heuristic strategic-theme classification of Blackthink move 12-30 errors (A8F, A6F).
DIAGNOSTIC ONLY: error positions must never be used as training data.
Usage: python error_themes.py [ART_DIR] [OUT_JSON] [OUT_MD]
Light single-core; ~25k python-chess boards."""
import gzip, json, glob, os, sys, math, collections
import chess
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
ART = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "docs/V0.5/artifacts/n6-a8f-analysis")
OUTJ = sys.argv[2] if len(sys.argv) > 2 else os.path.join(ROOT, "docs/V0.5/artifacts/n6-midgame-themes/themes.json")
OUTM = sys.argv[3] if len(sys.argv) > 3 else os.path.join(ROOT, "docs/V0.5/night/MIDGAME-ERROR-THEMES.md")
VAL = {1: 1, 2: 3, 3: 3, 4: 5, 5: 9, 6: 0}
CENTRE = {chess.D4, chess.E4, chess.D5, chess.E5}
EXT_CENTRE = CENTRE | {chess.C4, chess.C5, chess.F4, chess.F5, chess.C3, chess.F3, chess.C6, chess.F6}

def pawns(b, c): return b.pieces(chess.PAWN, c)
def isolated(b, c):
    ps = pawns(b, c); files = {chess.square_file(s) for s in ps}
    return sum(1 for s in ps if not ({chess.square_file(s) - 1, chess.square_file(s) + 1} & files))
def doubled(b, c):
    cnt = collections.Counter(chess.square_file(s) for s in pawns(b, c))
    return sum(v - 1 for v in cnt.values() if v > 1)
def backward(b, c):
    n = 0; d = 1 if c else -1
    for s in pawns(b, c):
        f, r = chess.square_file(s), chess.square_rank(s)
        stop = s + 8 * d
        if not 0 <= stop < 64: continue
        enemy_att = any(b.piece_at(p) == chess.Piece(chess.PAWN, not c) for p in b.attackers(not c, stop))
        behind = any(chess.square_file(q) in (f - 1, f + 1) and (chess.square_rank(q) <= r if c else chess.square_rank(q) >= r) for q in pawns(b, c))
        if enemy_att and not behind: n += 1
    return n
def passed(b, c):
    n = 0; d = 1 if c else -1
    for s in pawns(b, c):
        f, r = chess.square_file(s), chess.square_rank(s)
        if not any(abs(chess.square_file(q) - f) <= 1 and (chess.square_rank(q) - r) * d > 0 for q in pawns(b, not c)): n += 1
    return n
def shield(b, c):
    k = b.king(c)
    if k is None: return None
    r, f = chess.square_rank(k), chess.square_file(k)
    if r != (0 if c else 7) or f in (3, 4): return None  # not castled-like
    d = 1 if c else -1; n = 0
    for ff in (f - 1, f, f + 1):
        if 0 <= ff < 8:
            for rr in (r + d, r + 2 * d):
                if b.piece_at(chess.square(ff, rr)) == chess.Piece(chess.PAWN, c): n += 1; break
    return n
def open_king_files(b, c):
    k = b.king(c); f = chess.square_file(k); n = 0
    for ff in (f - 1, f, f + 1):
        if 0 <= ff < 8 and not any(chess.square_file(s) == ff for s in pawns(b, c)): n += 1
    return n
def king_attackers(b, c):
    k = b.king(c); zone = chess.SquareSet(b.attacks(k)) | chess.SquareSet([k]); att = set()
    for z in zone:
        for a in b.attackers(not c, z):
            if b.piece_type_at(a) != chess.PAWN: att.add(a)
    return len(att)
def mobility(b, c):
    n = 0; own = b.occupied_co[c]
    for pt in (chess.KNIGHT, chess.BISHOP, chess.ROOK, chess.QUEEN):
        for s in b.pieces(pt, c): n += len(chess.SquareSet(b.attacks(s) & ~own))
    return n
def open_file(b, f): return not any(chess.square_file(s) == f for s in b.pieces(chess.PAWN, True) | b.pieces(chess.PAWN, False))
def outpost(b, sq, c):
    r = chess.square_rank(sq); rr = r if c else 7 - r
    if rr < 3: return False
    d = -1 if c else 1; f = chess.square_file(sq)
    sup = any(b.piece_at(chess.square(ff, r + d)) == chess.Piece(chess.PAWN, c) for ff in (f - 1, f + 1) if 0 <= ff < 8 and 0 <= r + d < 8)
    for ff in (f - 1, f + 1):
        if 0 <= ff < 8:
            for rr2 in range(r + (1 if c else -1), 8 if c else -1, 1 if c else -1):
                if b.piece_at(chess.square(ff, rr2)) == chess.Piece(chess.PAWN, not c): return False
    return sup
def is_break(b, m):
    if b.piece_type_at(m.from_square) != chess.PAWN: return False
    if b.is_capture(m): return True
    c = b.turn; b2 = b.copy(stack=False); b2.push(m)
    return any(b2.piece_type_at(t) == chess.PAWN and b2.color_at(t) != c for t in b2.attacks(m.to_square))
def is_trade(b, m):
    if not b.is_capture(m): return False
    tgt = b.piece_type_at(m.to_square) or 1
    return bool(b.is_attacked_by(not b.color_at(m.from_square) is True and False or (not b.turn), m.to_square)) and VAL[tgt] >= VAL[b.piece_type_at(m.from_square)] - 1 if True else False

def features(fen, played, best, prev):
    b = chess.Board(fen); c = b.turn
    mp = chess.Move.from_uci(played); mb = chess.Move.from_uci(best)
    if mp not in b.legal_moves or mb not in b.legal_moves: return None
    F = {}; samebest = mp == mb
    bp = b.copy(stack=False); bp.push(mp); bb = b.copy(stack=False); bb.push(mb)
    pt = b.piece_type_at(mp.from_square); btp = b.piece_type_at(mb.from_square)
    # pawn structure
    F["pawn_isolated_created"] = isolated(bp, c) > isolated(b, c)
    F["pawn_doubled_created"] = doubled(bp, c) > doubled(b, c)
    F["pawn_backward_created"] = backward(bp, c) > backward(b, c)
    F["pawn_break_made"] = is_break(b, mp)
    F["pawn_break_missed"] = (not samebest) and is_break(b, mb) and not F["pawn_break_made"]
    F["passed_pawn_lost_or_not_made"] = (not samebest) and passed(bb, c) > passed(bp, c)
    F["passed_pawn_enemy_created"] = passed(bp, not c) > passed(b, not c)
    # king safety
    s0, s1, sb = shield(b, c), shield(bp, c), shield(bb, c)
    F["king_shield_loss"] = s0 is not None and s1 is not None and s1 < s0
    F["king_file_opened"] = open_king_files(bp, c) > open_king_files(b, c) and (s0 is not None or True) and b.king(c) is not None and chess.square_rank(b.king(c)) == (0 if c else 7) and chess.square_file(b.king(c)) not in (3, 4)
    F["king_more_attackers_than_best"] = (not samebest) and king_attackers(bp, c) >= king_attackers(bb, c) + 1
    F["king_moved_uncastled"] = pt == chess.KING and not b.is_castling(mp) and chess.square_rank(b.king(c)) == (0 if c else 7) and (b.has_castling_rights(c))
    # piece activity
    F["mobility_drop_vs_best"] = (not samebest) and mobility(bp, c) <= mobility(bb, c) - 6
    F["mobility_drop_vs_before"] = mobility(bp, c) <= mobility(b, c) - 4
    F["rook_open_file_missed"] = (not samebest) and btp == chess.ROOK and open_file(bb, chess.square_file(mb.to_square)) and not (pt == chess.ROOK and open_file(bp, chess.square_file(mp.to_square)))
    F["rook_open_file_made"] = pt == chess.ROOK and open_file(bp, chess.square_file(mp.to_square)) and not open_file(b, chess.square_file(mp.from_square))
    F["bishop_pair_given_up"] = pt == chess.BISHOP and b.is_capture(mp) and len(b.pieces(chess.BISHOP, c)) == 2 and b.is_attacked_by(not c, mp.to_square) and (b.piece_type_at(mp.to_square) in (chess.KNIGHT, chess.BISHOP))
    F["knight_outpost_missed"] = (not samebest) and btp == chess.KNIGHT and outpost(bb, mb.to_square, c) and not (pt == chess.KNIGHT and outpost(bp, mp.to_square, c))
    F["knight_outpost_made"] = pt == chess.KNIGHT and outpost(bp, mp.to_square, c)
    F["piece_to_rim_or_back"] = pt in (chess.KNIGHT, chess.BISHOP) and chess.square_file(mp.to_square) in (0, 7) or (pt in (chess.KNIGHT, chess.BISHOP) and (chess.square_rank(mp.to_square) == (0 if c else 7)) and chess.square_rank(mp.from_square) != chess.square_rank(mp.to_square))
    # exchanges
    pc = b.is_capture(mp); bc = b.is_capture(mb)
    played_trade = pc and b.is_attacked_by(not c, mp.to_square) and VAL[b.piece_type_at(mp.to_square) or 1] >= VAL[pt] - 0 - (1 if pt in (2, 3) else 0)
    best_trade = bc and b.is_attacked_by(not c, mb.to_square)
    F["trade_played"] = played_trade
    F["trade_played_best_avoids"] = (not samebest) and played_trade and not bc
    F["trade_missed"] = (not samebest) and best_trade and not pc
    F["wrong_piece_trade"] = (not samebest) and pc and bc and mp.to_square != mb.to_square or ((not samebest) and pc and bc and mp.to_square == mb.to_square and mp.from_square != mb.from_square)
    # space / centre
    F["centre_best_missed"] = (not samebest) and btp == chess.PAWN and mb.to_square in CENTRE and not (pt == chess.PAWN and mp.to_square in CENTRE)
    F["wing_pawn_push_played"] = pt == chess.PAWN and chess.square_file(mp.from_square) in (0, 1, 6, 7) and not pc and not (btp == chess.PAWN and chess.square_file(mb.from_square) in (0, 1, 6, 7))
    F["centre_control_drop"] = (not samebest) and sum(1 for s in CENTRE if bp.is_attacked_by(c, s)) + 1 <= sum(1 for s in CENTRE if bb.is_attacked_by(c, s))
    # shuffle / tempo
    F["shuffle_undo_prev"] = bool(prev) and prev[0] == played[2:4] and prev[1] == played[:2] and not pc
    F["same_piece_twice"] = bool(prev) and prev[1] == played[:2] and pt != chess.PAWN and not pc and not b.is_castling(mp) and not F["shuffle_undo_prev"]
    F["shuffle_any"] = F["shuffle_undo_prev"] or F["same_piece_twice"]
    return F

THEMES = {  # primary-theme precedence order -> flags
 "tempo/shuffle": ["shuffle_undo_prev", "same_piece_twice"],
 "king safety": ["king_shield_loss", "king_file_opened", "king_more_attackers_than_best", "king_moved_uncastled"],
 "exchanges": ["trade_played_best_avoids", "trade_missed", "wrong_piece_trade", "bishop_pair_given_up"],
 "pawn structure": ["pawn_isolated_created", "pawn_doubled_created", "pawn_backward_created", "pawn_break_missed", "passed_pawn_lost_or_not_made", "passed_pawn_enemy_created"],
 "piece activity": ["mobility_drop_vs_best", "rook_open_file_missed", "knight_outpost_missed", "piece_to_rim_or_back"],
 "space/centre": ["centre_best_missed", "wing_pawn_push_played", "centre_control_drop"],
}
def primary(F):
    for t, fl in THEMES.items():
        if any(F[x] for x in fl): return t
    return "other"
def theme_any(F):
    return {t: any(F[x] for x in fl) for t, fl in THEMES.items()} | {"other": not any(F[x] for fl in THEMES.values() for x in fl)}

def load():
    rows = []
    for f in sorted(glob.glob(os.path.join(ART, "scan-a*f-*.jsonl.gz"))):
        n = os.path.basename(f)[5:-9]; ver, opp = n.split("-", 1)
        grp = "Stash" if opp.startswith("stash") else "LLM"
        prev = {}; last = None
        for ln in gzip.open(f, "rt"):
            r = json.loads(ln); r["ver"] = ver.upper(); r["opp"] = opp; r["grp"] = grp
            key = r["g"]; p = prev.get(key)
            r["prev"] = p; prev[key] = (r["played"][:2], r["played"][2:4])
            rows.append(r)
    return rows

def z2(k1, n1, k2, n2):
    if n1 == 0 or n2 == 0: return 0.0
    p = (k1 + k2) / (n1 + n2)
    se = math.sqrt(p * (1 - p) * (1 / n1 + 1 / n2)) or 1e-9
    return (k1 / n1 - k2 / n2) / se

def main():
    rows = load()
    sel = [r for r in rows if 12 <= r["move_no"] <= 30]
    ERR = lambda r: r["loss"] >= 50
    LOW = lambda r: r["loss"] < 10
    data = []
    for r in sel:
        if not (ERR(r) or LOW(r)): continue
        try: F = features(r["fen"], r["played"], r["best"], r["prev"])
        except Exception: F = None
        if F is None: continue
        data.append((r, F))
    out = {"note": "DIAGNOSTIC ONLY - error positions must never be used as training data.",
           "n_moves_12_30": len(sel), "n_errors": sum(1 for r, _ in data if ERR(r)), "n_low": sum(1 for r, _ in data if LOW(r)),
           "n_low_diffbest": sum(1 for r, _ in data if LOW(r) and r["played"] != r["best"]), "splits": {}}
    allflags = list(data[0][1].keys())
    def split(name, pred):
        E = [(r, F) for r, F in data if ERR(r) and pred(r)]
        L = [(r, F) for r, F in data if LOW(r) and pred(r)]
        D = [(r, F) for r, F in L if r["played"] != r["best"]]
        res = {"n_err": len(E), "n_low": len(L), "n_low_diffbest": len(D), "mean_loss_err": sum(r["loss"] for r, _ in E) / max(1, len(E)),
               "primary": {}, "theme_any": {}, "flags": {}}
        pc = collections.Counter(primary(F) for _, F in E)
        for t in list(THEMES) + ["other"]:
            ml = [r["loss"] for r, F in E if primary(F) == t]
            res["primary"][t] = {"n": pc[t], "share": pc[t] / max(1, len(E)), "mean_loss": sum(ml) / max(1, len(ml))}
        for t in list(THEMES) + ["other"]:
            ke = sum(1 for _, F in E if theme_any(F)[t]); kl = sum(1 for _, F in L if theme_any(F)[t]); kd = sum(1 for _, F in D if theme_any(F)[t])
            ml = [r["loss"] for r, F in E if theme_any(F)[t]]
            res["theme_any"][t] = {"err": ke, "err_rate100": 100 * ke / max(1, len(E)), "low": kl, "low_rate100": 100 * kl / max(1, len(L)), "z_vs_low": z2(ke, len(E), kl, len(L)),
                                   "low_diffbest": kd, "low_diffbest_rate100": 100 * kd / max(1, len(D)), "z_vs_low_diffbest": z2(ke, len(E), kd, len(D)), "mean_loss": sum(ml) / max(1, len(ml))}
        for fl in allflags:
            ke = sum(1 for _, F in E if F[fl]); kl = sum(1 for _, F in L if F[fl]); kd = sum(1 for _, F in D if F[fl])
            ml = [r["loss"] for r, F in E if F[fl]]
            res["flags"][fl] = {"err": ke, "err_rate100": 100 * ke / max(1, len(E)), "low": kl, "low_rate100": 100 * kl / max(1, len(L)), "z_vs_low": z2(ke, len(E), kl, len(L)),
                                "low_diffbest": kd, "low_diffbest_rate100": 100 * kd / max(1, len(D)), "z_vs_low_diffbest": z2(ke, len(E), kd, len(D)), "mean_loss": sum(ml) / max(1, len(ml))}
        out["splits"][name] = res
    split("ALL", lambda r: True)
    for v in ("A8F", "A6F"): split(v, lambda r, v=v: r["ver"] == v)
    for g in ("Stash", "LLM"): split(g, lambda r, g=g: r["grp"] == g)
    for v in ("A8F", "A6F"):
        for g in ("Stash", "LLM"): split(f"{v}-{g}", lambda r, v=v, g=g: r["ver"] == v and r["grp"] == g)
    os.makedirs(os.path.dirname(OUTJ), exist_ok=True); os.makedirs(os.path.dirname(OUTM), exist_ok=True)
    json.dump(out, open(OUTJ, "w"), indent=1)
    write_md(out)
    print("done", out["n_errors"], out["n_low"])

def write_md(o):
    L = ["# Midgame error themes (A8F / A6F, moves 12-30)", "",
         "**DIAGNOSTIC ONLY: these error positions must never be used as training data.**", "",
         "Source: scan-a8f-*/scan-a6f-* (Stockfish 8k nodes). Error = loss >= 50 cp (quiet moves included), moves 12-30. Baseline = loss < 10 cp, same move range. "
         "All classification is crude python-chess heuristics on FEN + played/best move (HYPOTHESIS level, not verified by search). "
         "Flags are multi-label; 'primary' is a precedence assignment (shuffle > king > exchanges > pawn > activity > space > other).", "",
         f"Counts: {o['n_moves_12_30']} Blackthink moves in 12-30; errors {o['n_errors']}; low-loss {o['n_low']} (of which played != best: {o['n_low_diffbest']}).", "",
         "Caveat: many flags compare played vs best move; for low-loss moves where played == best they are structurally 0, so the fair comparator is the 'low, played!=best' column (z_d). "
         "Rows within one game are correlated and the z-test treats them as independent, so z is inflated; only |z| >= 4 on both comparators is called over-represented here. ~30 flags are tested, no multiplicity correction beyond that.", ""]
    A = o["splits"]["ALL"]
    L += ["## Theme summary (ALL: A8F+A6F, all opponents)", "", "| theme | primary n | primary share | mean loss (primary) | any-flag err n | err /100 | low /100 | low(diff) /100 | z_all | z_d |", "|---|---|---|---|---|---|---|---|---|---|"]
    for t in list(THEMES) + ["other"]:
        p, a = A["primary"][t], A["theme_any"][t]
        L.append(f"| {t} | {p['n']} | {p['share']:.1%} | {p['mean_loss']:.0f} | {a['err']} | {a['err_rate100']:.1f} | {a['low_rate100']:.1f} | {a['low_diffbest_rate100']:.1f} | {a['z_vs_low']:.1f} | {a['z_vs_low_diffbest']:.1f} |")
    L += ["", "## Individual flags (ALL)", "", "| flag | err n | err /100 | low /100 | low(diff) /100 | mean loss | z_all | z_d | verdict |", "|---|---|---|---|---|---|---|---|---|"]
    over = []
    for fl, a in sorted(A["flags"].items(), key=lambda x: -x[1]["z_vs_low_diffbest"]):
        v = "over-represented" if a["z_vs_low"] >= 4 and a["z_vs_low_diffbest"] >= 4 else ("under-represented" if a["z_vs_low"] <= -4 and a["z_vs_low_diffbest"] <= -4 else "-")
        if v == "over-represented": over.append((fl, a))
        L.append(f"| {fl} | {a['err']} | {a['err_rate100']:.1f} | {a['low_rate100']:.1f} | {a['low_diffbest_rate100']:.1f} | {a['mean_loss']:.0f} | {a['z_vs_low']:.1f} | {a['z_vs_low_diffbest']:.1f} | {v} |")
    L += ["", "## Splits (error counts, primary theme share, any-flag err/100 vs low/100)", ""]
    for name in ["A8F", "A6F", "Stash", "LLM", "A8F-Stash", "A8F-LLM", "A6F-Stash", "A6F-LLM"]:
        s = o["splits"][name]
        L += [f"### {name}: errors {s['n_err']}, low {s['n_low']}, mean err loss {s['mean_loss_err']:.0f}", "", "| theme | primary n (share) | any err/100 | low/100 | low(diff)/100 | z_d |", "|---|---|---|---|---|---|"]
        for t in list(THEMES) + ["other"]:
            p, a = s["primary"][t], s["theme_any"][t]
            L.append(f"| {t} | {p['n']} ({p['share']:.0%}) | {a['err_rate100']:.1f} | {a['low_rate100']:.1f} | {a['low_diffbest_rate100']:.1f} | {a['z_vs_low_diffbest']:.1f} |")
        L.append("")
    L += ["## Over-represented flags (ALL, both z >= 4)", ""] + ([f"- {fl}: {a['err']} errors, {a['err_rate100']:.1f}/100 vs {a['low_diffbest_rate100']:.1f}/100 (low, played!=best)" for fl, a in over] or ["- none"])
    L += ["", "HYPOTHESIS: flags are proxies; a theme marking an error means the heuristic fired on the played/best pair, not that it caused the loss. "
          "Use for diagnosis and for designing separate, non-error-derived data mixes only."]
    open(OUTM, "w", encoding="utf-8").write("\n".join(L) + "\n")
if __name__ == "__main__": main()
