"""Pawn-break deep dive (A8F vs A6F, moves 12-30). DIAGNOSTIC ONLY: Stockfish 8k-node judge data, never training data.
Reuses is_break / features / THEMES from error_themes.py (unmodified). Light single core."""
import sys, os, json, collections, csv, importlib.util
import numpy as np, chess
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.argv = sys.argv[:1]
spec = importlib.util.spec_from_file_location("et", os.path.join(HERE, "error_themes.py")); et = importlib.util.module_from_spec(spec); spec.loader.exec_module(et)
ART = os.path.join(ROOT, "docs/V0.5/artifacts/n6-midgame-themes")
OUTJ = os.path.join(ART, "pawn_break_deep.json"); OUTM = os.path.join(ROOT, "docs/V0.5/night/PAWN-BREAK-DEEP-DIVE.md")
rng = np.random.default_rng(12345); NB = 2000
rows = [r for r in et.load() if 12 <= r["move_no"] <= 30]
def phase(m): return "12-17" if m <= 17 else ("18-24" if m <= 24 else "25-30")
def ebucket(e): return "<-100" if e < -100 else "-100..-30" if e < -30 else "-30..30" if e < 30 else "30..100" if e < 100 else ">100"
def wing(f): return "Q(a-c)" if f <= 2 else ("C(d-e)" if f <= 4 else "K(f-h)")
def structure(b):
    de = sum(1 for s in b.pieces(chess.PAWN, True) | b.pieces(chess.PAWN, False) if chess.square_file(s) in (3, 4))
    return "closed-centre(>=5 d/e pawns)" if de >= 5 else ("open-centre(<=2)" if de <= 2 else "semi-open-centre(3-4)")
def opfiles(b):
    w = {chess.square_file(s) for s in b.pieces(chess.PAWN, True)}; k = {chess.square_file(s) for s in b.pieces(chess.PAWN, False)}
    return len(w ^ k)
def majority(b, c, wg):
    rng_ = {"Q(a-c)": (0, 2), "C(d-e)": (3, 4), "K(f-h)": (5, 7)}[wg]
    n = lambda col: sum(1 for s in b.pieces(chess.PAWN, col) if rng_[0] <= chess.square_file(s) <= rng_[1])
    d = n(c) - n(not c); return "own-majority" if d > 0 else ("equal" if d == 0 else "own-minority")
for r in rows:
    b = chess.Board(r["fen"]); c = b.turn
    mp = chess.Move.from_uci(r["played"]); mb = chess.Move.from_uci(r["best"])
    r["ok"] = mp in b.legal_moves and mb in b.legal_moves
    if not r["ok"]: continue
    r["same"] = mp == mb; r["bbrk"] = et.is_break(b, mb); r["pbrk"] = et.is_break(b, mp)
    r["phase"] = phase(r["move_no"]); r["eb"] = ebucket(r["eval_before"]); r["gid"] = (r["ver"], r["opp"], r["g"])
    r["queens"] = "queens-on" if b.pieces(chess.QUEEN, True) and b.pieces(chess.QUEEN, False) else "queens-off"
    r["err"] = r["loss"] >= 50; r["col"] = "W" if r["cw"] else "B"
    if r["bbrk"]:
        wg = wing(chess.square_file(mb.from_square)); r["wing"] = wg; r["struct"] = structure(b); r["maj"] = majority(b, c, wg)
        r["semi"] = "semi-open-files>=3" if opfiles(b) >= 3 else "semi-open-files<=2"
rows = [r for r in rows if r["ok"]]
gids = sorted({r["gid"] for r in rows}); gix = {g: i for i, g in enumerate(gids)}
for r in rows: r["gi"] = gix[r["gid"]]
gver = np.array([g[0] for g in gids]); NG = len(gids)

def gagg(sel, fn):
    """per-game (numerator, denominator) arrays for rows in sel"""
    num = np.zeros(NG); den = np.zeros(NG)
    for r in sel:
        n, d = fn(r); num[r["gi"]] += n; den[r["gi"]] += d
    return num, den
def ratio(num, den, idx): return num[idx].sum() / den[idx].sum() if den[idx].sum() > 0 else np.nan
def ci(x): x = np.array(x); x = x[~np.isnan(x)]; return [float(np.percentile(x, 2.5)), float(np.percentile(x, 97.5))] if len(x) else [None, None]
VERS = ["A8F", "A6F"]
vidx = {v: np.where(gver == v)[0] for v in VERS}
boots = {v: rng.choice(vidx[v], size=(NB, len(vidx[v]))) for v in VERS}   # shared resamples for all stats
def stat(sel, fn):
    """rate per version, A8F-A6F diff, bootstrap CIs, permutation p (shuffle version labels over games)"""
    nd = gagg(sel, fn); out = {}; bs = {}
    for v in VERS:
        pt = ratio(*nd, vidx[v]); bs[v] = [ratio(*nd, bb) for bb in boots[v]]
        out[v] = {"rate": float(pt) if pt == pt else None, "n": float(nd[1][vidx[v]].sum()), "ci95": ci(bs[v])}
    d = [a - b for a, b in zip(bs["A8F"], bs["A6F"])]; pd = ratio(*nd, vidx["A8F"]) - ratio(*nd, vidx["A6F"])
    out["diff"] = {"A8F-A6F": float(pd) if pd == pd else None, "ci95": ci(d)}
    # permutation of version labels across games
    if out["A8F"]["n"] > 0 and out["A6F"]["n"] > 0:
        na = len(vidx["A8F"]); allidx = np.arange(NG); cnt = 0; N = 2000
        for _ in range(N):
            p = rng.permutation(allidx); x = ratio(*nd, p[:na]) - ratio(*nd, p[na:]); cnt += abs(x) >= abs(pd) - 1e-12
        out["diff"]["perm_p"] = (cnt + 1) / (N + 1)
    return out

BR = [r for r in rows if r["bbrk"]]; NBR = [r for r in rows if not r["bbrk"]]
J = {"note": "DIAGNOSTIC ONLY - Stockfish 8k-node judge data; never training data.", "n_moves": len(rows), "n_games": NG,
     "n_break_opps": len(BR), "n_nonbreak": len(NBR)}
# Task 1/3
T1 = {}
T1["break_opp_played_best"] = stat(BR, lambda r: (r["same"], 1))
T1["break_opp_played_any_break"] = stat(BR, lambda r: (r["pbrk"], 1))
T1["break_opp_played_nonbreak_err"] = stat(BR, lambda r: (r["err"], 1))
T1["break_opp_mean_loss"] = stat(BR, lambda r: (r["loss"], 1))
T1["break_opp_missed_break(any break not played)"] = stat(BR, lambda r: (not r["pbrk"], 1))
T1["nonbreak_played_best"] = stat(NBR, lambda r: (r["same"], 1))
T1["nonbreak_mean_loss"] = stat(NBR, lambda r: (r["loss"], 1))
T1["nonbreak_err_rate"] = stat(NBR, lambda r: (r["err"], 1))
T1["break_opp_err_rate"] = stat(BR, lambda r: (r["err"], 1))
# break-vs-nonbreak loss difference, per net, game-cluster bootstrap
bnb = {}
for v in VERS:
    n1 = gagg(BR, lambda r: (r["loss"], 1)); n0 = gagg(NBR, lambda r: (r["loss"], 1))
    f = lambda idx: ratio(*n1, idx) - ratio(*n0, idx)
    bs = [f(bb) for bb in boots[v]]; bnb[v] = {"diff_break_minus_nonbreak_loss": float(f(vidx[v])), "ci95": ci(bs)}
    # permutation: shuffle break-label per move within game is crude; instead sign-flip test not used. Use within-game label shuffle:
    obs = f(vidx[v]); cnt = 0; N = 500
    byg = collections.defaultdict(list)
    for r in rows:
        if r["ver"] == v: byg[r["gi"]].append(r)
    gl = list(byg.values()); losses = [np.array([r["loss"] for r in g]) for g in gl]; labs = [np.array([r["bbrk"] for r in g]) for g in gl]
    for _ in range(N):
        s1 = s0 = n1_ = n0_ = 0
        for l, lb in zip(losses, labs):
            p = rng.permutation(lb); s1 += l[p].sum(); n1_ += p.sum(); s0 += l[~p].sum(); n0_ += (~p).sum()
        cnt += abs(s1 / n1_ - s0 / n0_) >= abs(obs) - 1e-12
    bnb[v]["perm_p_within_game_label_shuffle"] = (cnt + 1) / (N + 1)
T1["break_vs_nonbreak_loss"] = bnb
J["task1_3_rates"] = T1
# Task 2
def split_tab(key):
    out = {}
    for val in sorted({r[key] for r in BR}):
        sub = [r for r in BR if r[key] == val]
        out[val] = {"n": {v: sum(1 for r in sub if r["ver"] == v) for v in VERS},
                    "played_any_break": {v: stat(sub, lambda r: (r["pbrk"], 1))[v]["rate"] for v in VERS},
                    "played_best": {v: stat(sub, lambda r: (r["same"], 1))[v]["rate"] for v in VERS},
                    "mean_loss": {v: stat(sub, lambda r: (r["loss"], 1))[v]["rate"] for v in VERS}}
        s = stat(sub, lambda r: (r["pbrk"], 1)); out[val]["played_any_break_diff"] = s["diff"]
        s = stat(sub, lambda r: (r["loss"], 1)); out[val]["mean_loss_diff"] = s["diff"]
    return out
J["task2"] = {k: split_tab(k) for k in ("struct", "wing", "phase", "queens", "maj", "semi")}
# Task 4: MH
def mh(pairs):
    """pairs: strata -> [a(exposed event), b(exposed no), c(ctrl event), d(ctrl no)] ; OR = sum(a d/n)/sum(b c/n)"""
    num = den = 0
    for a, b_, c_, d in pairs.values():
        n = a + b_ + c_ + d
        if n: num += a * d / n; den += b_ * c_ / n
    return num / den if den else np.nan
def mh_cluster(exp_fn, ev_fn, sel, strat=lambda r: (r["opp"], r["col"], r["phase"], r["eb"]), nb=NB, ver_sets=None):
    # per-game strata tables
    gt = collections.defaultdict(lambda: collections.defaultdict(lambda: [0, 0, 0, 0]))
    for r in sel:
        e = exp_fn(r); y = ev_fn(r); gt[r["gi"]][strat(r)][(0 if e else 2) + (0 if y else 1)] += 1
    def comb(idx):
        T = collections.defaultdict(lambda: [0, 0, 0, 0])
        for i in idx:
            for k, v in gt.get(i, {}).items():
                for j in range(4): T[k][j] += v[j]
        return T
    return gt, comb
def mh_run(exp_fn, ev_fn, sel, games_idx):
    gt, comb = mh_cluster(exp_fn, ev_fn, sel)
    pt = mh(comb(games_idx)); rs = np.random.default_rng(777)
    bs = [mh(comb(rs.choice(games_idx, size=len(games_idx)))) for _ in range(500)]
    return {"MH_OR": float(pt), "ci95": ci(bs), "n": len(sel), "bootstrap_draws": 500}
T4 = {}
# (a) within each net: error (loss>=50) odds, break-opportunity vs non-break position, matched on opp/colour/phase/eval bucket
for v in VERS:
    sel = [r for r in rows if r["ver"] == v]
    T4[f"{v}: err odds break-opp vs nonbreak"] = mh_run(lambda r: r["bbrk"], lambda r: r["err"], sel, vidx[v])
    T4[f"{v}: played-not-best odds break-opp vs nonbreak"] = mh_run(lambda r: r["bbrk"], lambda r: not r["same"], sel, vidx[v])
# (b) within break-opps: A8F vs A6F odds of error and of not playing a break (matched strata)
allg = np.arange(NG)
T4["break-opps: err odds A8F vs A6F"] = mh_run(lambda r: r["ver"] == "A8F", lambda r: r["err"], BR, allg)
T4["break-opps: not-playing-any-break odds A8F vs A6F"] = mh_run(lambda r: r["ver"] == "A8F", lambda r: not r["pbrk"], BR, allg)
T4["nonbreak: err odds A8F vs A6F (control)"] = mh_run(lambda r: r["ver"] == "A8F", lambda r: r["err"], NBR, allg)
J["task4_mh"] = T4
J["task4_note"] = "strata = opponent x colour x phase x eval_before bucket; OR>1 means more events in the exposed group; cluster bootstrap resamples games (500 draws for MH, to keep CPU low)."

# Task 5: unclassified errors
errs = []
for r in rows:
    if not r["err"]: continue
    try: F = et.features(r["fen"], r["played"], r["best"], r["prev"])
    except Exception: F = None
    if F is None: continue
    r["F"] = F; errs.append(r)
unc = [r for r in errs if et.primary(r["F"]) == "other"]
PN = {1: "pawn", 2: "knight", 3: "bishop", 4: "rook", 5: "queen", 6: "king"}
def kind(b, m):
    pt = b.piece_type_at(m.from_square); c = b.turn; own = c
    if b.is_castling(m): return "castling"
    rr = chess.square_rank(m.to_square) if c else 7 - chess.square_rank(m.to_square); rf = chess.square_rank(m.from_square) if c else 7 - chess.square_rank(m.from_square)
    if pt == 4 and rf == 0 and rr in (2, 3) and chess.square_file(m.from_square) == chess.square_file(m.to_square) and not b.is_capture(m): return "rook-lift"
    return PN[pt] + ("-capture" if b.is_capture(m) else "-quiet")
def dist(a, b_): return max(abs(chess.square_file(a) - chess.square_file(b_)), abs(chess.square_rank(a) - chess.square_rank(b_)))
for r in unc:
    b = chess.Board(r["fen"]); c = b.turn; mp = chess.Move.from_uci(r["played"]); mb = chess.Move.from_uci(r["best"])
    bp = b.copy(stack=False); bp.push(mp)
    r["pk"] = kind(b, mp); r["bk"] = kind(b, mb); r["chk_p"] = b.gives_check(mp); r["chk_b"] = b.gives_check(mb)
    r["kd"] = dist(b.king(c), b.king(not c))
    dz = chess.square_rank(mp.to_square) if c else 7 - chess.square_rank(mp.to_square)
    r["zone"] = "own-half" if dz <= 3 else "enemy-half"; r["wingp"] = wing(chess.square_file(mp.to_square))
    r["pat"] = f"played {r['pk']} | best {r['bk']}"
    r["ref"] = f"{r['ver']}/{r['opp']} g{r['g']} m{r['move_no']}"
pc = collections.Counter(r["pat"] for r in unc)
def feat_dist(sel, f): return dict(collections.Counter(f(r) for r in sel).most_common(6))
pats = []
for pat, n in pc.most_common(12):
    sel = [r for r in unc if r["pat"] == pat]
    pats.append({"pattern": pat, "n": n, "share": n / len(unc), "mean_loss": float(np.mean([r["loss"] for r in sel])),
                 "best_gives_check_share": float(np.mean([r["chk_b"] for r in sel])), "played_check_share": float(np.mean([r["chk_p"] for r in sel])),
                 "enemy_half_dest_share": float(np.mean([r["zone"] == "enemy-half" for r in sel])),
                 "eval_bucket": feat_dist(sel, lambda r: r["eb"]), "king_dist_le4_share": float(np.mean([r["kd"] <= 4 for r in sel])),
                 "wing_of_dest": feat_dist(sel, lambda r: r["wingp"]),
                 "examples": [r["ref"] for r in sorted(sel, key=lambda r: -r["loss"])[:5]]})
# marginal: played type, best type
marg = {"played_kind": dict(collections.Counter(r["pk"] for r in unc).most_common()), "best_kind": dict(collections.Counter(r["bk"] for r in unc).most_common()),
        "eval_bucket": dict(collections.Counter(r["eb"] for r in unc).most_common()), "phase": dict(collections.Counter(r["phase"] for r in unc).most_common()),
        "best_is_check": sum(r["chk_b"] for r in unc), "best_is_quiet_piece": sum(1 for r in unc if r["bk"].endswith("-quiet") and not r["bk"].startswith("pawn")),
        "best_is_rook_lift": sum(1 for r in unc if r["bk"] == "rook-lift"), "best_is_king_move": sum(1 for r in unc if r["bk"].startswith("king")),
        "best_is_queen_move": sum(1 for r in unc if r["bk"].startswith("queen")), "best_is_castling": sum(1 for r in unc if r["bk"] == "castling"),
        "played_is_king_move": sum(1 for r in unc if r["pk"].startswith("king")), "played_is_queen_move": sum(1 for r in unc if r["pk"].startswith("queen"))}
J["task5"] = {"n_errors_total": len(errs), "n_unclassified": len(unc), "patterns": pats, "marginals": marg, "mean_loss": float(np.mean([r["loss"] for r in unc]))}
with open(os.path.join(ART, "unclassified_errors_DIAGNOSTIC_ONLY.csv"), "w", newline="") as f:
    w = csv.writer(f); w.writerow(["DIAGNOSTIC ONLY - never training data"]); w.writerow(["ver", "opp", "g", "move_no", "played", "best", "loss", "pattern"])
    for r in unc: w.writerow([r["ver"], r["opp"], r["g"], r["move_no"], r["played"], r["best"], r["loss"], r["pat"]])
json.dump(J, open(OUTJ, "w"), indent=1, default=float)

# markdown
def pc_(x): return "n/a" if x is None else f"{100*x:.1f}%"
def ci_(c, pct=True): return "[n/a]" if c[0] is None else (f"[{100*c[0]:.1f}, {100*c[1]:.1f}]" if pct else f"[{c[0]:.1f}, {c[1]:.1f}]")
L = ["# Pawn-break deep dive (A8F vs A6F, moves 12-30)", "",
     "**DIAGNOSTIC ONLY: Stockfish 8k-node judge data; none of these positions or labels may be used as training data.**", "",
     f"Data: {len(rows)} Blackthink moves (move 12-30) in {NG} games (6 opponents x 2 nets); break-opportunity positions (Stockfish best move is a pawn break per `is_break` of error_themes.py: pawn capture, or pawn move that attacks an enemy pawn afterwards): {len(BR)}; non-break positions: {len(NBR)}. "
     "Script: `bt-nr/tools/analysis/pawn_break_deep.py`; numbers: `artifacts/n6-midgame-themes/pawn_break_deep.json`. CIs = cluster bootstrap over games (2000 draws; MH 500), permutation p = version labels shuffled over games (2000).", "",
     "Heuristic crudeness: `is_break` also fires on every pawn capture and on pawn pushes that merely attack a pawn (including wing pushes), so 'break' is broad. Best move is a single 8k-node Stockfish pick: when several moves are near-equal, 'played != best' is not an error (loss column handles that). "
     "Structure/wing labels are simple file counts. 'Opportunity' is defined by the engine's best move, i.e. conditioned on a Stockfish choice, not on the Blackthink error.", "",
     "## 1/3. Rates per break-opportunity move (denominator = break-opportunity moves)", "",
     "| metric | A8F | A6F | A8F-A6F | 95% CI diff | perm p |", "|---|---|---|---|---|---|"]
for k, s in T1.items():
    if k == "break_vs_nonbreak_loss": continue
    pct = "loss" not in k
    f = (lambda x: pc_(x)) if pct else (lambda x: "n/a" if x is None else f"{x:.1f}")
    L.append(f"| {k} | {f(s['A8F']['rate'])} {ci_(s['A8F']['ci95'], pct)} (n={s['A8F']['n']:.0f}) | {f(s['A6F']['rate'])} {ci_(s['A6F']['ci95'], pct)} (n={s['A6F']['n']:.0f}) | {f(s['diff']['A8F-A6F'])} | {ci_(s['diff']['ci95'], pct)} | {s['diff'].get('perm_p', float('nan')):.3f} |")
L += ["", "Break-opportunity minus non-break mean loss (cp), per net:", ""]
for v in VERS:
    x = bnb[v]; L.append(f"- {v}: {x['diff_break_minus_nonbreak_loss']:.1f} cp, CI {ci_(x['ci95'], False)}, within-game label-shuffle perm p = {x['perm_p_within_game_label_shuffle']:.3f}")
L += ["", "## 2. Splits (break-opportunity moves only)", "", "Rate of playing any break / playing the best move / mean loss (cp), A8F vs A6F; diff CIs are game-cluster bootstrap.", ""]
for key, title in (("struct", "Centre structure"), ("wing", "Wing of best break"), ("phase", "Phase"), ("queens", "Queens"), ("maj", "Pawn majority on break wing (own - enemy)"), ("semi", "Semi-open files")):
    L += [f"### {title}", "", "| value | n A8F/A6F | any break A8F | A6F | diff [CI] | best A8F | A6F | loss A8F | A6F | loss diff [CI] |", "|---|---|---|---|---|---|---|---|---|---|"]
    for val, s in J["task2"][key].items():
        L.append(f"| {val} | {s['n']['A8F']}/{s['n']['A6F']} | {pc_(s['played_any_break']['A8F'])} | {pc_(s['played_any_break']['A6F'])} | {pc_(s['played_any_break_diff']['A8F-A6F'])} {ci_(s['played_any_break_diff']['ci95'])} | {pc_(s['played_best']['A8F'])} | {pc_(s['played_best']['A6F'])} | {s['mean_loss']['A8F'] or float('nan'):.1f} | {s['mean_loss']['A6F'] or float('nan'):.1f} | {s['mean_loss_diff']['A8F-A6F'] or float('nan'):.1f} {ci_(s['mean_loss_diff']['ci95'], False)} |")
    L.append("")
L += ["## 4. Matched strata (Mantel-Haenszel)", "", "Strata = opponent x colour x phase x eval_before bucket. OR>1: more events in the exposed group.", "", "| comparison | MH OR | 95% CI (cluster bootstrap) | n |", "|---|---|---|---|"]
for k, s in T4.items(): L.append(f"| {k} | {s['MH_OR']:.2f} | [{s['ci95'][0]:.2f}, {s['ci95'][1]:.2f}] | {s['n']} |")
L += ["", "## 5. Unclassified errors (no flag; loss >= 50)", "",
      f"{len(unc)} of {len(errs)} errors have primary theme 'other' (prompt cited 758). Mean loss {J['task5']['mean_loss']:.0f} cp. Marginals: `{json.dumps(marg)}`", "",
      "| pattern (played kind | best kind) | n | share | mean loss | best gives check | king dist<=4 | enemy-half dest | 5 examples (largest loss) |", "|---|---|---|---|---|---|---|---|---|"]
for p in pats: L.append(f"| {p['pattern']} | {p['n']} | {p['share']:.0%} | {p['mean_loss']:.0f} | {p['best_gives_check_share']:.0%} | {p['king_dist_le4_share']:.0%} | {p['enemy_half_dest_share']:.0%} | {'; '.join(p['examples'])} |")
L += ["", "Short list (no FENs): `artifacts/n6-midgame-themes/unclassified_errors_DIAGNOSTIC_ONLY.csv` (DIAGNOSTIC ONLY).", "",
      "## Status of statements", "", "- PROVEN (descriptive, on this data only): the counts, rates and CIs above, as computed; CIs account for within-game dependence but not for opponent/seed heterogeneity beyond games.",
      "- HYPOTHESIS: that any gap reflects a real 'break weakness' of the net rather than judge noise, the broad `is_break` definition, or opponent-specific effects; pattern labels in section 5 are descriptive clusters, not causes.",
      "- No strength claim is made; an Elo effect of any change would need an SPRT.", "", "DIAGNOSTIC ONLY - Stockfish judge data must never enter training sets."]
open(OUTM, "w", encoding="utf-8").write("\n".join(L) + "\n")
print("done", len(rows), NG, len(BR), len(unc), len(errs))
