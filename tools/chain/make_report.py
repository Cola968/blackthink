#!/usr/bin/env python3
"""Build the N4 results table (markdown) from the SPRT logs: pairs, Elo [95% CI], LLR, decision, regress status, checkpoint state."""
import json, re, sys, pathlib
D = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "/home/user/nnue-data/search-n4-cd0")
rows = []
for f in sorted(D.glob("N4_*_10p0.1.txt")):
    name = f.name[3:-len("_10p0.1.txt")]
    txt = f.read_text(errors="replace").splitlines()
    pl = [l for l in txt if l.startswith("pairs")]
    final = next((l for l in reversed(txt) if l.startswith("decision-point:") or l.startswith("final:")), None)
    line = (pl[-1] if pl else "")
    m = re.search(r"pairs\s+(\d+).*?Elo ([+-][\d.]+) \[([+-][\d.]+), ([+-][\d.]+)\]\s+LLR ([+-][\d.]+)", final or line)
    ver = next((l.split(":", 1)[1].strip() for l in reversed(txt) if l.startswith("verdict:")), None)
    ver = ver.split("   ")[0] if ver else "running/interrupted"
    rg = next((g for g in D.glob("N4_*_regress.txt") if g.name[3:-len("_regress.txt")].replace("=", "").replace("+", "_") == name), None)
    reg = (rg.read_text().strip().splitlines() or ["?"])[-1] if rg else "-"
    st = D / f"N4_{name}_10p0.1.state.jsonl"
    n = sum(1 for _ in open(st)) if st.exists() else 0
    rows.append((name, m, ver, reg, n))
print("| Candidate | Pairs | Elo vs baseline [95 % CI] | LLR | SPRT decision | regress |\n|---|---|---|---|---|---|")
for name, m, ver, reg, n in rows:
    if m: print(f"| {name} | {m.group(1)} | {m.group(2)} [{m.group(3)}, {m.group(4)}] | {m.group(5)} | {ver} | {reg} |")
    else: print(f"| {name} | {n} | - | - | {ver} | {reg} |")
