# PCR / data-efficiency results — part 1 (B0, P3, D) — 2026-12-08

Part 2 (P1, P2, H1 hybrid, D32000) is **deferred** behind the N3 data generation (STRENGTH-PLAN Amendment 7/8) and will be appended here.
Protocol: PCR-PLAN / STRENGTH-PLAN §3 with Amendments 6–8. Every Elo below is a **relative** value between two Blackthink builds (net vs the SEEQ binary `8e54ebef…`, or net vs net) from `tools/sprt.py`
(SPRT 0 / +10, α=β=0.05, ≥ 30 pairs, openings `balanced_8ply.txt`, concurrency 3, same engine build c0bc11a for both sides, Hash default); CI 95 %. A test that stops at a bound reports the stop value (biased upward/downward by the
stopping rule); tests that hit the pair cap are INCONCLUSIVE. 10+0.1 tests of the arms were capped at 120 pairs (Amendment 6). No value is pooled with another match.

## 1. Data (equal nominal budget ≈ 1.4 × 10⁹ search nodes)
| arm | recipe | games | sampled plies | accepted rows (train+val) | rows / game | CPU-s (Python generator, all workers) | CPU-ms / accepted row | D1–D6 |
|---|---|---|---|---|---|---|---|---|
| B0 | 2000 nodes on every ply, stride 3 | 6,497 | 239,317 | 148,351 | 22.8 | 7,695 | 51.9 | pass |
| P3 | PCR: sampled plies 4000 nodes, other plies ≤ 400 nodes | 8,078 | 293,509 | 175,376 | 21.7 | 7,648 | 43.6 | pass |
Sources: `docs/test-logs/v0.5/pcr/gen_{B0,P3}.json` (stats sidecars), `dataqc_*.md`. P3 gives 18 % more rows from the same nominal budget and costs 16 % less CPU per accepted row. (The Python
generator's `info nodes` undercounts — the nominal budget is the planning quantity; the native generator reports real nodes.)

## 2. Nets (frozen recipe: QAT, H=128, batch 1024, lr 1e-3, wd 0.1, 60 epochs, λ=0, seed 1, best-by-validation)
| net | Q3 v2 (FID ≤ 1.1 cp / DMG) | own val integer MSE | **V_ref MSE** (31,545 positions, classical 8000-node labels, independent games) |
|---|---|---|---|
| classical static eval (reference) | – | – | 0.006516 |
| B0 | pass / pass (max 1.00008 cp) | 0.002118 | 0.006247 (−4.1 % vs classical) |
| P3 | pass / pass (max 0.99995 cp) | 0.002537 | 0.006221 (−4.5 %) |
| D2000 (first 4,900 B0 games, own 2000-node labels) | pass / pass | 0.002218 | 0.006323 |
| D8000 (same positions, 8000-node classical labels) | pass / pass | 0.002544 | 0.006375 |
| N2 (Codex, 1.0 M rows, warm start) – reference | pass / pass | 0.001782 | 0.006112 (−6.2 %) |
(Own-validation MSEs use each arm's own labels and are not comparable across rows; V_ref is the common yardstick.)

## 3. Strength (relative Elo, 3+0.03 / 10+0.1)
| test | result | verdict |
|---|---|---|
| B0 vs seeq 3+0.03 | −47.1 [−73.5, −21.2] (245 pairs; decision-point −46.0) | H0 accepted |
| B0 vs seeq 10+0.1 | −14.5 [−52.6, +23.3] (120 pairs, cap) | INCONCLUSIVE |
| P3 vs seeq 3+0.03 | −23.5 [−45.1, −2.1] (400 pairs) | INCONCLUSIVE (LLR −2.39) |
| P3 vs seeq 10+0.1 | −17.4 [−53.8, +18.6] (120 pairs, cap) | INCONCLUSIVE |
| **P3 vs B0 3+0.03** | **+0.4 [−20.0, +20.9]** (400 pairs) | INCONCLUSIVE (equal within ±20) |
| D2000 vs seeq 3+0.03 | −66.8 [−99.4, −35.4] (171 pairs) | H0 accepted |
| D8000 vs seeq 3+0.03 | −45.7 [−72.3, −19.6] (237 pairs) | H0 accepted |
| **D8000 vs D2000 3+0.03** | **+0.4 [−18.8, +19.6]** (400 pairs) | INCONCLUSIVE (equal within ±20) |
| N2 vs seeq (separate document, N2-REPLICATION.md) | +74.3 / +96.0 / +119.6 (1+0.01 / 3+0.03 / 10+0.1, stop values) | H1 accepted ×3 |
All tests: 0 forfeits. Logs: `docs/test-logs/v0.5/pcr/`.

## 4. Findings
1. **Volume, not label tricks, dominates.** N2 (1.0 M rows) beats seeq by +74…+120 Elo while the 150–175 k-row nets lose −15…−47: the strength gap between ≈ 0.15 M and 1.0 M rows is ≈ 100–140 Elo although V_ref MSE differs by only 2 % (0.006247 → 0.006112). **V_ref MSE is a weak proxy for strength at this scale**; games decide.
2. **PCR (P3) is equal in strength to B0 at equal nominal budget (+0.4 [−20.0,+20.9]) but yields 18 % more rows and 16 % lower CPU cost per row.** No strength improvement is claimed; the gain is generation efficiency (more rows per compute) and it is used for the N3 data (Amendment 8).
3. **Deeper labels did not help at 112 k rows**: D8000 vs D2000 +0.4 [−18.8,+19.6], V_ref MSE of D8000 higher than D2000 (0.006375 vs 0.006323). A 4× label cost bought no measurable strength; spending it on volume is the better use. (D32000 deferred; 16× cost.)
4. Quantisation contract holds for every net (Q3-FID ≤ 1.1 cp, integer MSE ≤ 1.05× float reference).
5. Threats to validity: single seed per arm (no seed variance estimate), 400-pair resolution ≈ ±20 Elo, SPRT stop values are biased, Python-generator CPU seconds were measured with 4 workers on a loaded VM (relative comparison only), D uses 4,900 B0 games.
