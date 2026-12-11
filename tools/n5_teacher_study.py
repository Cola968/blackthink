#!/usr/bin/env python3
"""P1 teacher-label quality study on our own data (no foreign nets or labels).

Takes N random positions of the source shards S (FEN, game result, phase) of a relabelling run and re-searches each one with the teacher
engine+net at several node budgets (default 10k/40k/160k, fresh hash per search). Reports, per teacher net:
  * agreement between budgets: mean |dp| in win-probability space (p = 1/(1+exp(-cp/400))), share with |dcp| > 100, sign flips across the +-50 cp band,
    best-move changes, mate/non-mate flips;
  * label quality against the actual game result (Brier score of p vs result_stm and mean residual) per budget and per position type
    (phase, piece count, in check, passed pawn, king exposure, imbalance, capture/check best move, score band);
  * instability predictors usable for adaptive relabelling: cheap-budget signals (score swing over the last iterations, best-move changes in the last
    iterations, |cp10-cp40|) against 'hard' = (|cp160-cp40| > 100 or best move at 160k differs from 40k) with AUC and the share of hard positions captured
    when only the top-q fraction by predictor is re-searched.
usage: n5_teacher_study.py ENGINE S_DIR OUT.json NET[:name] [NET[:name] ...] [--n 2000] [--budgets 10000,40000,160000] [--seed 1] [--hash 16] [--workers 1]"""
import json, math, random, sys, time
from pathlib import Path
import chess, chess.engine


def pw(cp): return 1.0 / (1.0 + math.exp(-max(-3000, min(3000, cp)) / 400.0))


def load(sdir, n, seed):
    rows = []
    for f in sorted(Path(sdir).glob("s-*.jsonl")):
        with open(f, encoding="utf-8") as fh:
            for line in fh: rows.append(line)
    rng = random.Random(seed); rng.shuffle(rows)
    return [json.loads(x) for x in rows[:n]]


def kinds(b, best):
    k = {"phase": None}
    men = chess.popcount(b.occupied)
    k["men"] = "<=10" if men <= 10 else "11-20" if men <= 20 else ">20"
    k["check"] = bool(b.is_check())
    us = b.turn
    def passed(color):
        for sq in b.pieces(chess.PAWN, color):
            f, r = chess.square_file(sq), chess.square_rank(sq)
            ahead = range(r + 1, 8) if color == chess.WHITE else range(0, r)
            if not any(b.piece_at(chess.square(ff, rr)) == chess.Piece(chess.PAWN, not color) for ff in (f - 1, f, f + 1) if 0 <= ff < 8 for rr in ahead): return True
        return False
    k["passed_pawn"] = "both" if passed(chess.WHITE) and passed(chess.BLACK) else "stm" if passed(us) else "opp" if passed(not us) else "none"
    def exposure(color):
        ksq = b.king(color); zone = chess.SquareSet(chess.BB_KING_ATTACKS[ksq] | chess.BB_SQUARES[ksq])
        return sum(1 for s in zone for _ in b.attackers(not color, s))
    ex = max(exposure(chess.WHITE), exposure(chess.BLACK)); k["king_exposure"] = "high(>=6)" if ex >= 6 else "mid(3-5)" if ex >= 3 else "low"
    val = {1: 1, 2: 3, 3: 3, 4: 5, 5: 9}
    imb = sum(val.get(p.piece_type, 0) * (1 if p.color == us else -1) for p in b.piece_map().values())
    k["material"] = "stm_ahead(>=3)" if imb >= 3 else "stm_behind(<=-3)" if imb <= -3 else "balanced"
    if best is not None:
        mv = chess.Move.from_uci(best)
        k["best_move"] = "capture" if b.is_capture(mv) else "check" if b.gives_check(mv) else "quiet"
    return k


def run_teacher(exe, net, rows, budgets, hash_mb, tag):
    eng = chess.engine.SimpleEngine.popen_uci([str(exe)]); eng.configure({"EvalFile": str(net), "Hash": hash_mb})
    out = []; t0 = time.time()
    for i, r in enumerate(rows):
        b = chess.Board(r["fen"]); rec = {"id": r["position_id"], "fen": r["fen"], "phase": r["phase"], "result_stm": r["result_stm"], "ply": r["ply"], "b": {}}
        for nd in budgets:
            eng.protocol.send_line("ucinewgame"); eng.ping()
            hist = []
            with eng.analysis(b, chess.engine.Limit(nodes=nd), info=chess.engine.INFO_ALL) as an:
                for info in an:
                    if "score" in info and "pv" in info and info.get("multipv", 1) == 1 and "depth" in info:
                        hist.append((info["depth"], info["score"].pov(b.turn).score(mate_score=30000), info["pv"][0].uci()))
            d = hist[-1] if hist else (0, 0, None)
            swing = max((abs(hist[j][1] - hist[j - 1][1]) for j in range(max(1, len(hist) - 3), len(hist))), default=0)
            changes = sum(1 for j in range(max(1, len(hist) - 4), len(hist)) if hist[j][2] != hist[j - 1][2])
            rec["b"][str(nd)] = {"cp": d[1], "best": d[2], "depth": d[0], "swing3": swing, "pvchg4": changes, "mate": abs(d[1]) >= 29000}
        out.append(rec)
        if (i + 1) % 200 == 0: print(f"[{tag}] {i + 1}/{len(rows)} {time.time() - t0:.0f}s", flush=True)
    eng.quit(); return out


def auc(pos_scores, neg_scores):
    if not pos_scores or not neg_scores: return None
    allv = sorted([(s, 1) for s in pos_scores] + [(s, 0) for s in neg_scores]); rank = 0; sump = 0.0; i = 0
    while i < len(allv):
        j = i
        while j + 1 < len(allv) and allv[j + 1][0] == allv[i][0]: j += 1
        avg = (i + j) / 2 + 1
        sump += avg * sum(1 for x in allv[i:j + 1] if x[1] == 1); i = j + 1
    n1, n0 = len(pos_scores), len(neg_scores)
    return round((sump - n1 * (n1 + 1) / 2) / (n1 * n0), 3)


def analyse(recs, budgets):
    ks = [str(x) for x in budgets]; lo, mid, hi = ks[0], ks[len(ks) // 2], ks[-1]; rep = {}
    def sgn(cp): return 1 if cp > 50 else -1 if cp < -50 else 0
    for a, b in ((lo, mid), (mid, hi), (lo, hi)):
        d = [abs(pw(r["b"][a]["cp"]) - pw(r["b"][b]["cp"])) for r in recs]
        rep[f"{a}->{b}"] = {"mean_abs_dp": round(sum(d) / len(d), 4), "share_dcp_gt100": round(sum(abs(r["b"][a]["cp"] - r["b"][b]["cp"]) > 100 for r in recs) / len(recs), 3),
                            "sign_flips": round(sum(sgn(r["b"][a]["cp"]) * sgn(r["b"][b]["cp"]) < 0 for r in recs) / len(recs), 3),
                            "bestmove_changed": round(sum(r["b"][a]["best"] != r["b"][b]["best"] for r in recs) / len(recs), 3),
                            "mate_flip": round(sum(r["b"][a]["mate"] != r["b"][b]["mate"] for r in recs) / len(recs), 4)}
    rep["brier_vs_result"] = {k: round(sum((pw(r["b"][k]["cp"]) - r["result_stm"]) ** 2 for r in recs) / len(recs), 5) for k in ks}
    rep["mean_residual"] = {k: round(sum(r["result_stm"] - pw(r["b"][k]["cp"]) for r in recs) / len(recs), 4) for k in ks}
    # strata
    strata = {}
    for r in recs:
        kd = kinds(chess.Board(r["fen"]), r["b"][hi]["best"]); kd["phase"] = r["phase"]
        kd["score_band"] = "winning(>=300)" if r["b"][hi]["cp"] >= 300 else "losing(<=-300)" if r["b"][hi]["cp"] <= -300 else "equalish"
        for key, v in kd.items():
            s = strata.setdefault(f"{key}={v}", {"n": 0, "dp": 0.0, "bm": 0, "res": 0.0, "bri_mid": 0.0, "bri_hi": 0.0})
            s["n"] += 1; s["dp"] += abs(pw(r["b"][lo]["cp"]) - pw(r["b"][hi]["cp"])); s["bm"] += r["b"][lo]["best"] != r["b"][hi]["best"]
            s["res"] += r["result_stm"] - pw(r["b"][hi]["cp"]); s["bri_mid"] += (pw(r["b"][mid]["cp"]) - r["result_stm"]) ** 2; s["bri_hi"] += (pw(r["b"][hi]["cp"]) - r["result_stm"]) ** 2
    rep["strata"] = {k: {"n": s["n"], "mean_abs_dp_lo_hi": round(s["dp"] / s["n"], 4), "bestmove_changed_lo_hi": round(s["bm"] / s["n"], 3), "mean_residual_hi": round(s["res"] / s["n"], 4),
                         "brier_mid": round(s["bri_mid"] / s["n"], 5), "brier_hi": round(s["bri_hi"] / s["n"], 5)} for k, s in sorted(strata.items()) if s["n"] >= 25}
    # instability predictors for adaptive relabelling
    hard = [abs(r["b"][hi]["cp"] - r["b"][mid]["cp"]) > 100 or r["b"][hi]["best"] != r["b"][mid]["best"] for r in recs]
    preds = {"swing3_at_lo": [r["b"][lo]["swing3"] for r in recs], "pvchg4_at_lo": [r["b"][lo]["pvchg4"] for r in recs],
             "abs_dcp_lo_mid": [abs(r["b"][lo]["cp"] - r["b"][mid]["cp"]) for r in recs], "bestmove_changed_lo_mid": [int(r["b"][lo]["best"] != r["b"][mid]["best"]) for r in recs],
             "swing3_at_mid": [r["b"][mid]["swing3"] for r in recs]}
    rep["hard_share"] = round(sum(hard) / len(recs), 3); rep["predictors"] = {}
    for name, v in preds.items():
        order = sorted(range(len(recs)), key=lambda i: -v[i]); cap = {}
        for q in (0.1, 0.2, 0.3, 0.5):
            top = order[:int(q * len(recs))]; cap[str(q)] = round(sum(hard[i] for i in top) / max(1, sum(hard)), 3)
        rep["predictors"][name] = {"auc": auc([v[i] for i in range(len(recs)) if hard[i]], [v[i] for i in range(len(recs)) if not hard[i]]), "hard_captured_by_top_fraction": cap}
    return rep


def main():
    a = [x for i, x in enumerate(sys.argv[1:], 1) if not x.startswith("--") and not sys.argv[i - 1].startswith("--")]; opt = lambda k, d: sys.argv[sys.argv.index(k) + 1] if k in sys.argv else d
    n = int(opt("--n", 2000)); budgets = [int(x) for x in opt("--budgets", "10000,40000,160000").split(",")]; seed = int(opt("--seed", 1)); hm = int(opt("--hash", 16))
    exe, sdir, outp = a[0], a[1], a[2]; nets = [(x.split("=")[0], x.split("=")[1]) if "=" in x else (Path(x).stem, x) for x in a[3:]]
    rows = load(sdir, n, seed); res = {"n": len(rows), "budgets": budgets, "seed": seed, "hash_mb": hm, "teachers": {}}
    for name, net in nets:
        recs = run_teacher(exe, net, rows, budgets, hm, name)
        res["teachers"][name] = {"net": str(net), "report": analyse(recs, budgets), "records": recs}
        Path(outp).write_text(json.dumps(res), encoding="utf-8")
        print(json.dumps({k: v for k, v in res["teachers"][name]["report"].items() if k != "strata"}, indent=1))
    names = list(res["teachers"])
    if len(names) == 2:
        x, y = (res["teachers"][k]["records"] for k in names); hi = str(budgets[-1])
        res["teacher_pair"] = {"names": names, "mean_abs_dp_same_budget": {str(b): round(sum(abs(pw(p["b"][str(b)]["cp"]) - pw(q["b"][str(b)]["cp"])) for p, q in zip(x, y)) / len(x), 4) for b in budgets},
                               "bestmove_diff_hi": round(sum(p["b"][hi]["best"] != q["b"][hi]["best"] for p, q in zip(x, y)) / len(x), 3),
                               "sign_flips_hi": round(sum((p["b"][hi]["cp"] > 50 and q["b"][hi]["cp"] < -50) or (p["b"][hi]["cp"] < -50 and q["b"][hi]["cp"] > 50) for p, q in zip(x, y)) / len(x), 3)}
        print(json.dumps(res["teacher_pair"], indent=1))
    Path(outp).write_text(json.dumps(res), encoding="utf-8")


if __name__ == "__main__":
    main()
