# Blackthink V0.4 — final report

Branches: experiments `claude/search-v04` (all candidates, raw data), release candidate `claude/blackthink-v0.4-rc`.
**Nothing is merged into `main`; independent acceptance (Codex) is still outstanding.**
All Elo values are **relative differences between Blackthink builds** (one decimal, 95 % interval, 3+0.03 s unless stated,
Hash 16 MB, 1 thread, paired openings, both colours, 3 games in parallel on a 4-thread cloud VM). They are not absolute and
not CCRL values; Blackthink has no official CCRL rating and no self-measured CCRL calibration yet.
Raw data for every run: `docs/test-logs/v0.4/matches/<run>.{txt,pgn,state.jsonl}`; the full table recomputed from the raw
state files: `docs/V0.4/RESULTS.md`.

## 1. Result in one paragraph
**Selected candidate: `f1` = reverse futility pruning + SEE pruning of losing captures in the quiescence search + history
with gravity and malus** (release-candidate branch `claude/blackthink-v0.4-rc`, commit `fdd393d`, UCI name "Blackthink 0.4").
Against the frozen V0.3 search (`98bab26`) it measured **+104.9 Elo [+56.1, +158.2]** (3+0.03, 116 games, SPRT H1 at pair 56, run P3)
and ****+108.3 Elo [+57.6, +164.0]** (10+0.1, 96 games, 41/43/12, SPRT H1 at pair 45, fresh openings)** at 10+0.1 (run F1L, fresh openings). Early-stopped runs overstate the size of the effect; the better effect-size
evidence is the independent, fixed-length marginal runs in section 3. Seven further techniques were implemented and measured and
**are not part of the candidate** (no confirmed benefit; two were measured as probable regressions).

## 2. Frozen reference and candidate chain
Reference `ref` = `98bab26` (V0.3 search, bench 5 = 182023 nodes). Candidates are cumulative commits on `claude/search-v04`;
binary identity is checked by the bench-5 node count (`docs/V0.4/queue.json`).

| id | commit | technique | bench 5 |
|---|---|---|---|
| rfp | `8f73be7` | reverse futility pruning (depth <= 6, margin 80 * depth, non-PV, not in check, no mate scores) | 105281 |
| seeq | `8b3ed66` (+ SEE module `39982ad`) | SEE pruning of losing captures in the qsearch | 55472 |
| seeo | `20f25e2` | losing captures ordered after quiet moves | 53911 |
| hist | `e1021b1` | history with gravity + malus for quiets searched before a cutoff | 54725 |
| cont | `fae06a8` | continuation history (1/2 ply) | 54476 |
| lmrh | `345689e` | history-dependent LMR (divisor 8192) | 54476 |
| sing | `087eae2` | singular extensions + multi-cut | 54476 |
| corr | `63d29b5` | multi-table correction history | 54496 |
| capt | `70f1d28` | capture history | 54328 |
| cnt | `f8f0542` | counter-move heuristic | 54345 |
| base5 / capt5 / cnt6 | `3ee96f7` / `32efa57` / `95dc629` | chain re-based without seeo/sing/corr (lmrh minus seeo; capture history and counter move on it) | 53337 / 52725 / 53329 |
| **f1** | `b1a857b` | **rfp + seeq + hist (no seeo)** | **54080** |

## 3. Measurements (3+0.03 unless noted; Elo relative, all finished pairs; SPRT = sequential decision, pairs in opening order)
Marginal = candidate vs its predecessor, H0 0 / H1 +10 Elo, up to 400 pairs. "fresh" = replication on a second, independently generated
opening set (`tools/openings/balanced_8ply_confirm.txt`, seed 20261207; one of 400 openings coincides with the first set).

| Technique | First run | Replication on fresh openings | Pooled (both, fixed-sample) | Decision |
|---|---|---|---|---|
| rfp (vs V0.3) | M1: +58.8 [+31.8, +86.6], 322 games, **PASS** (pair 159) | K1: +37.2 [+15.8, +59.0], 618 games, **PASS** (pair 306) | +44.6 [+27.7, +61.7] (early stops: biased up) | **adopted** |
| seeq (vs rfp) | M2: +46.4 [+23.4, +69.8], 520 games, **PASS** (pair 259) | K2: +30.0 [+11.3, +48.9], 800 games, SPRT undecided (LLR 2.76) | +36.5 [+21.9, +51.1] | **adopted** |
| hist (vs seeo chain) | M4: +18.7 [+0.3, +37.2], 800 games, undecided | K4: +22.2 [+4.5, +39.9], 800 games, undecided | +20.4 [+7.7, +33.3] | **adopted, evidence grade B** (see 4) |
| seeo (vs seeq) | M3: -3.5 [-21.5, +14.5], 800 games, undecided | not repeated | | not adopted (no effect) |
| cont (vs hist) | M5: +32.0 [+13.2, +51.0], **PASS** (pair 384) | K5: -0.0 [-18.7, +18.7], undecided | +15.7 [+2.4, +29.0], inconsistent runs | **not confirmed, not adopted** |
| lmrh (vs cont) | M6: +18.3 [+0.3, +36.3], undecided | K6: +4.8 [-13.2, +22.8], undecided | +11.5 [-1.2, +24.3] | not adopted |
| sing (vs lmrh) | M7: +0.4 [-17.1, +18.0], undecided | not repeated (3+0.03: no effect; not tested at long TC) | | not adopted |
| corr (vs sing) | M8: -12.2 [-30.7, +6.3], undecided (negative drift) | not repeated | | **not adopted (probable regression)** |
| capt (vs base5) | R3: -3.0 [-19.9, +13.8], undecided | not repeated | | not adopted |
| cnt (vs base5) | R4b: -17.8 [-36.2, +0.5], undecided | not repeated | | **not adopted (probable regression)** |
| package cont + lmrh (base5 vs f1) | P1: +7.4 [-9.8, +24.6], undecided | P2: +2.2 [-15.3, +19.6], undecided | +4.8 [-7.5, +17.0] | not adopted |

Cumulative checks against V0.3: C1 rfp +48.4 [+18.1, +79.4] PASS; C2 seeq +110.2 [+59.6, +165.8] PASS; C3 seeo +83.5 [+38.7, +131.1] PASS;
C4 hist +112.3 [+60.4, +169.6] PASS; C5 cont +168.9 [+102.3, +249.7] PASS; C6 lmrh +93.9 [+46.1, +145.5] PASS; C7 sing +254.7 [+155.9, +411.9]
(decided on only 10 pairs: fragile, see 6); R1 base5 +70.4 [+31.7, +111.0] PASS; **P3 f1 +104.9 [+56.1, +158.2] PASS** (116 games);
**F1L f1 at 10+0.1: **+108.3 Elo [+57.6, +164.0]** (10+0.1, 96 games, 41/43/12, SPRT H1 at pair 45, fresh openings)**. All cumulative runs stopped early, so their point estimates are inflated; they answer "clearly better than V0.3",
not "by how much". No time forfeit, illegal move or crash occurred in any V0.4 run.

## 4. Why `f1`, and what is not secured
Selection rule applied (the plan in `docs/V0.4/CANDIDATES.md` required a marginal SPRT pass plus independent confirmation; for this decision it is applied as follows, and the deviation for hist is stated openly): a technique is adopted if it has an SPRT pass or a 95 % interval above 0 **and** an independent
replication on fresh openings whose interval is also above 0, no run shows a regression, and the assembled candidate passes all tests and a cumulative SPRT
against V0.3. rfp and seeq meet it with an SPRT pass in the first run. **hist meets the interval criterion in both runs but the SPRT stayed undecided in
both (H1 = +10 Elo not reached): its evidence is weaker than that of rfp/seeq.** If the stricter reading "undecided is no release" is applied, the secured
candidate is `seeq` (rfp + SEE qsearch pruning; binary `blackthink-seeq`, commit `8b3ed66`); `f1` then differs by the single history commit `e1021b1`
(+ revert of `20f25e2`). Direct test `f1 vs seeq` on a third opening set was **not run** (campaign closed on request); it is the first item for the independent
acceptance (`docs/handover/CODEX-ACCEPTANCE-AND-CCRL.md`). Continuation history is the cautionary example: it passed one SPRT and failed its replication.

## 5. Tests on the release candidate (`fdd393d`)
Commit `fdd393d`, GCC 13.3, Release; logs in `docs/test-logs/v0.4/rc/`:
- `ctest` Release: 5/5 pass (perft, search incl. Fine #70 and the pawn-ending/zugzwang regressions, uci incl. the new id check, SEE differential test against python-chess, SPRT harness tests).
- ASan + UBSan: 5/5 pass. TSan: `test_uci` passes.
- `bench 5`: 54080 nodes, identical to the measured binary `f1` (so the measured strength applies to the release candidate; only the id string differs).
- Functional match smoke test vs V0.3 (`tools/match.py`, 6 games, 2+0.02): all games complete, no illegal move, no forfeit (not a strength estimate).
- Kill/resume integration test of the match harness (`BT_ENGINE=... tests/test_sprt.py`): passes.
- Note: V0.2/V0.3 builds reported the UCI id "Blackthink 0.2"; the release candidate reports "Blackthink 0.4" (checked by a test).

## 6. Known limitations and honest caveats
- Effect sizes of early-stopped runs are biased upward; the pooled fixed-sample numbers are the better guide. All are relative to this opponent pool (Blackthink builds), time control and hardware.
- Runs before 2026-12-07 allowed an SPRT decision after 10 pairs; since then `--min-pairs 30`. C7 (10 pairs) is the only V0.4 decision affected and it is not used for any decision.
- M1's log still shows the old end-of-run verdict ("INCONCLUSIVE", LLR +2.90); the valid sequential decision is PASS at pair 159 (harness fix `625d23b`, tests `tests/test_sprt.py`).
- Partial files of the running K6 were committed by mistake in `ddfb7e1` and removed in the next commit; the finished data are published normally.
- Singular extensions were only measured at 3+0.03; they are known to help more at longer time controls, which was not tested (no concrete result, no claim).
- The evaluation is still the V0.2 material + piece-square-table function. The measured gains are search gains; the largest open lever is the evaluation (NNUE concept: `docs/V0.5/NNUE-CONCEPT.md`).
