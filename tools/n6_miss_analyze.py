#!/usr/bin/env python3
"""Summarise positions.jsonl of n6_miss_diagnosis.py into a per-position evidence table + rule-based cause *hints*.
Hints are mechanical (A..F per mandate); they are not conclusions - read the evidence columns."""
import json, sys
from pathlib import Path

GROSS = 150


def loss(rec, mv):
    s = rec["stockfish"]["move_scores"]
    b = max(s.values())
    return None if mv is None or mv not in s else b - s[mv]


def analyse(rec):
    best = rec["sf_best"]; res = {"idx": rec["idx"], "cat": rec["category"], "fen": rec["fen"], "sf_best": best,
                                  "sf_pv": rec["stockfish"]["multipv"][0]["pv"][:6], "sf_cp": [(m["move"], m["cp"]) for m in rec["stockfish"]["multipv"]],
                                  "sf_stable": rec["stockfish"]["stable_1M_vs_3M"], "nets": {}}
    for k in ("A", "A0", "B0"):
        n = rec["nets"][k]; rep = rec["report"][k]
        reg = {b: n["regular"][b]["move"] for b in n["regular"]}
        fl = {}
        for m, d in n["forced"].items():
            fl[m] = {b: d[b]["cp"] for b in d}
        h = []
        gross25 = rep["25k"]["gross"]; gross12 = rep["12ms"]["gross"]
        fm = [m for m in rec["forced_moves"] if m != best]
        for m in fm:
            if rep["25k"]["move"] != m and rep["12ms"]["move"] != m:
                continue
            fr, ff = fl[best], fl[m]
            gap500 = ff["500000"] - fr["500000"]; gap25 = ff["25000"] - fr["25000"]
            loss500 = loss(rec, reg["500000"])
            if reg["500000"] != m and loss500 is not None and loss500 < GROSS:
                h.append(f"depth-resolved: 500k regular move {reg['500000']} not gross (miss move {m} only at lower budgets)")
            if gap500 > 100:
                h.append(f"D/C eval-or-qsearch preference: forced {m} {ff['500000']} vs forced ref {fr['500000']} at 500k (+{gap500})")
            elif gap25 <= 50 and (reg["25000"] == m):
                h.append(f"A/B/E search-selection: forced ref {fr['25000']} within 50cp of forced miss {ff['25000']} at 25k yet regular chose {m}")
        sw = n.get("switches", {})
        flips = [f"{s}@{b}->{d[b]['move']}" for s, d in sw.items() if d["verified_changes_tree"]
                 for b in ("25000", "100000") if d[b]["move"] and (loss(rec, d[b]["move"]) is not None) and (loss(rec, d[b]["move"]) or 0) < GROSS and gross25]
        if flips and gross25:
            h.append("rule switch rescues: " + ", ".join(flips))
        t12 = [t["move"] for t in n["time12ms"]]; t12n = [t["nodes"] for t in n["time12ms"]]
        if gross12 and not gross25:
            h.append(f"E/time: 12ms moves {t12} nodes {t12n} vs 25k move {reg['25000']}")
        res["nets"][k] = {"report_move25": rep["25k"]["move"], "loss25": rep["25k"]["loss"], "gross25": gross25,
                          "report_move12": rep["12ms"]["move"], "loss12": rep["12ms"]["loss"], "gross12": gross12,
                          "regular": reg, "sf_loss_regular": {b: loss(rec, mv) for b, mv in reg.items()},
                          "forced_cp": fl, "hints": h or (["no mechanical hint"] if gross25 or gross12 else [])}
    return res


def main():
    d = Path(sys.argv[1]); recs = [json.loads(l) for l in (d / "positions.jsonl").read_text().splitlines()]
    out = [analyse(r) for r in recs]
    (d / "analysis.json").write_text(json.dumps(out, indent=1))
    lines = []
    for r in out:
        lines.append(f"### idx {r['idx']} ({r['cat']})  SF best {r['sf_best']} pv {' '.join(r['sf_pv'])}  SF top3 {r['sf_cp']}  stable={r['sf_stable']}")
        lines.append(f"FEN `{r['fen']}`")
        for k, n in r["nets"].items():
            lines.append(f"- {k}: 25k {n['report_move25']} (loss {n['loss25']}{' GROSS' if n['gross25'] else ''}), 12ms {n['report_move12']} (loss {n['loss12']}{' GROSS' if n['gross12'] else ''}); "
                         f"regular 25k/100k/500k {n['regular']['25000']}/{n['regular']['100000']}/{n['regular']['500000']}; SF-loss {n['sf_loss_regular']}")
            for h in n["hints"]:
                lines.append(f"    - hint: {h}")
        lines.append("")
    (d / "analysis.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"{len(out)} positions -> analysis.md")


if __name__ == "__main__":
    main()
