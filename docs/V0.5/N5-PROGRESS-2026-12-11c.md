# N5 progress — 2026-12-11 (afternoon): queue, tools, negative results

Status vocabulary: **measured** (numbers below come from a finished run), **built** (compiled, tests pass, no strength claim), **queued** (running or waiting
for CPU in the serial chain). No absolute strength claim is made anywhere in this file.

## Run order (strict, one CPU consumer at a time; time-based tests are never run next to other load)
1. External calibration vs 5 reference engines (running; CT800 and MadChess done, Zurichess, DiscoCheck, then the Supernova repeat with `-recover`).
2. Fixed-node SPRTs (100k nodes, concurrency 2, same binary): A3-H256 vs N4 and vs N4b-B1; WDL arms 0/15/25 % vs B1 and vs the 0 % arm (`gate7`).
3. Codex quality release (PR #43 head 60b780c incl. 898d1e2): `q43` as is, and `q43b` (rule-50 clock in the TT key only from halfmove 64 on, tree identical to ec6316c
   otherwise; bench-8 483,675 vs 553,481 for the exact-clock variant). Non-inferiority bounds −8/0, 3+0.03 (`gate8`).
4. Search option SPRTs on frozen N4b-B1, 3+0.03, order from the owner's audit: Futility; move ordering (`BadCaptOrder 1`: negative-SEE captures after the killers,
   bench-8 −8 % nodes; ContHist; CaptHist); adaptive LMR (LmrAdapt, LmrHist, LmrCut); QSeeChecks (PR #44); Lazy SMP 2 threads vs 1; the rest; Correction History last
   (−34.9 Elo in the earlier N4 test). Winners are combined afterwards and the package is tested once more (no addition of Elo values).
5. `n5_label_arms.py` (equal-compute label-budget experiment) stays parked; first run will be arm D (B1 teacher @40k) against arm B (N4 teacher @40k).

## Built, not yet measured
* **Lazy SMP** (branch `claude/n5-smp`): lock-free shared TT (two relaxed atomics per slot, key XOR data), per-thread Search/evaluator, staggered iteration
  skipping, single-thread tree identical (bench-8 483,675 with B1), 180 searches with 3 threads without an illegal move. PR #36 is a stack on the N4 line (AVX2,
  lazy evaluator, TT clusters), so the v5 line got its own implementation; PR #36 stays available for comparison.
* **PR #44 QSeeChecks** red/green: the pinned test does not compile before the feature (red: no `qsee_checks`), after it the option finds `mate -1`. The test's
  claim "baseline misses the SEE-rejected horizon mate" is **false** on this base (the baseline also reports a mate score), so the fixture does not prove need. The
  tests/test_search suite additionally fails the zugzwang mate-in-16 check on that base commit (79e2c6b); the later PR #43 commits fix it. Decision stays with the SPRT.
* **Tablebases**: complete 3-4-5 man Syzygy set (145 WDL + 145 DTZ, 940 MB) verified (completeness against locally enumerated signatures, byte counts, python-chess
  open, 3,006 WDL/DTZ consistency probes, 60/60 agreement with the Lichess tablebase service, both ≤5-man cases of the VidBot evidence fixture). Bot-level probing was switched
  from 4 to 5 men at a safe moment (13:47). Tablebases are used for play/analysis only, never as labels.
* Blunder audit stages 1+2, shared blunder database (11 entries, holdout split) and release gate: `docs/V0.5/N5-BLUNDER-AUDIT-2026-12-11.md`.

## Measured
* **A3-H256** (N4 recipe, d2clean, `--wdl-lambda 0`, 40 epochs, batch 16384, lr 1e-3, wd 0.1, QAT, seed 2): val_loss 0.0015075 vs N4 0.001514 (−0.4 %). Export cross-check: 0 mismatches.
  Strength: not measured yet (fixed-node gate queued).
* **WDL arms** (init B1 checkpoint, packB, 6 epochs, lr 1e-4, seed 2): val_loss 0.00195 for λ=0 (B1 itself 0.00192); strength not measured yet.
* **Teacher label pilot** (N4 teacher, 3,000 random source positions, 10k/40k/160k nodes): mean |Δp| 0.012 (10k→40k), 0.011 (40k→160k); sign flips ≤ 0.1 %; best move changes in 21–28 %;
  Brier vs game result 0.0973 → 0.0964 → 0.0955 (≈ −1 % per 4× nodes). Instability predictors (score swing, PV changes in the last iterations, 10k→40k score change) are weak:
  AUC 0.56–0.59, the top 30 % by predictor capture 36–40 % of the "hard" positions (random: 30 %). The B1-teacher half of the pilot is still running.
* **Evaluation scale vs results** (1.65 M labelled positions, selfplay results of the data-generating engine, so descriptive only): best logistic K ≈ 275 overall, ≈ 200 in opening/middlegame,
  ≈ 400 in the endgame. A phase-dependent margin scale is a hypothesis for an isolated SPSA test, not a result.
* **Tablebase endgame audit** (223 games, 534 own moves with ≤ 5 men): 0 objective WDL errors; 6 tablebase-won endgames, 5 converted, the sixth (old build, JEIM32bF) drawn by repetition.

## Corrections of my own
* The pause helper for the fixed-node chain briefly suspended the Lichess bot processes (wrong parent link after PID reuse, ~10–15 s, no timeout or error in the logs); fixed (creation-time check).
* `n5_label_arms.py` had been queued before the owner's reordering; it was stopped before it produced anything and the pause hook on the search chain was removed from use.
