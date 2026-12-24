# N5 follow-up plan after the search SPRTs (owner's order of 2026-12-12, revised) — planned, NOT run

Status 2026-12-12 11:00: **`armD/READY` exists** (10:59:59). The search chain was stopped in a controlled way (EARLY_CUTOFF_DEFERRED_TO_N6, see N5-DEFERRED-TO-N6-2026-12-12.md; remaining
candidates DEFERRED), Arm D labelled 415,000 positions with the verified frozen B1 teacher (40k nodes, 12 workers, ~270 pos/s, 0/200 re-check differences, 919 mate labels dropped,
42,878 teacher labels over 1000 cp dropped, 8 validation overlaps dropped) -> packB 371,195 train rows, QC gates and checksums OK. No GPU job was started. The steps below now run in order. **Feature freeze: no new experiments beyond this list; no further isolated search SPRTs for N5.** Trigger = `n5-label-arms/armD/READY` exists and no SPRT / relabelling worker runs.

## Steps (in this order)
1. **CPU pre-audits (~5 min, before any further training)**
   * Byte-26 audit of `packB`: sampled positions, stored W/D/L byte vs real game outcome from the side to move. Perspective/sign error => drop `--wdl-lambda 0.15`, use `0.0`.
   * Static eval-scale check without games: mean / std / extremes (+ percentiles) of B1, wdl-00, wdl-15 on the same test positions.
2. **One WDL time test**, 3+0.03 on CPU: `wdl-15` vs `wdl-00` only (the redundant test against B1 is dropped).
3. **Resource-shared parallel tracks** (GPU + CPU at the same time, with core limits: trainer / data loader `num_workers=2`, fastchess/sprt concurrency 2-3):
   * CPU track — combined N5 search test (3+0.03) of the confirmed H1 search winners against the baseline, WITHOUT rejected patches (PR #44 QSeeChecks, q43, LmrAdapt, CaptHist).
   * GPU track, depends on step 2: `wdl-15` wins the time test => paired retrain of wdl-00 and wdl-15 with seed 3; `wdl-15` fails => skip the seed repeat and start the final A3+H256 training on Arm D with `--wdl-lambda 0.0` at once.
4. **Final net training** A3+H256 on the 415k B1@40k positions of Arm D (if not already started in step 3). `--wdl-lambda 0.15` only if byte-26 audit, 3+0.03 time test AND seed-3 repeat were positive, else `0.0`. Warm-start check (T04a/HYP03) and Q3 quarantine (T04b) apply.
5. **N5 integration (CPU)**: merged N5 build = final A3-H256 net + confirmed H1 search winners; run `n5_regression_suite.py` and the SED diagnostics; prepare the external SED10 gauntlet.

Rule kept: no adoption of wdl-15 from the fixed-node result alone.

## H1 search winners so far (3+0.03, own tests, one option on, baseline B1; the chain is still running)
Futility +37.1 [+12, +63]; Lazy SMP 2 vs 1 thread +65.9 and 4 vs 2 threads +79.5 (more cores at equal time); HistGravity +42.6 [+25, +61]; SEEPrune +55.1 [+34, +76]
(HistGravity+ContHist +44.2 and HistGravity+LmrHist +40.0 are also H1 but not better than HistGravity alone). Not adopted: PR #44 QSeeChecks (-18.3), q43 (-48.1), LmrAdapt (-11.9),
CaptHist (-0.3); open at 600 pairs: BadCaptOrder 1/2, LmrCut, q43b (+6.9), IIR (+19.4, LLR +2.11).

## Points to settle when the trigger fires (not blockers, noted so they are not forgotten)
* The combined search test must hold the thread count equal on both sides; Lazy SMP is a deployment multiplier (bot slots) and gets its own line, not a hidden part of a Elo sum.
* CPU/GPU overlap: a GPU training run still uses a Python main thread and loader threads on the CPU. Before the combined test I log bench NPS of the test binary idle vs during the training and
  stop the overlap if the jitter is visible.
* A3+H256 on 415k Arm-D positions is a much smaller set than the d2clean data the existing A3-H256 was trained on, and the fixed-node test A3 vs B1 was -87 Elo (A3 vs N4 +0.9);
  a warm start A2(scheme 1) -> A3 is rejected by the new T04a check. The recipe (init, epochs, data) is decided at the trigger and written down before the run; the result is judged
  against B1 only by the usual tests.

## Candidate and selection rules (owner's order of 2026-12-12 12:00, binding; supersedes steps 3-4 above)
1. Main candidate **ArmD-A2-H256**: BT-A2, hidden 256, bucket_scheme 1, fine-tuned from B1's `checkpoint.pt` (lr 1e-4) on Arm D `packB` (371,195 rows). Recipe: same gradient-step count as the WDL ablation arms (~1.5k steps at batch 8192, i.e. 33 epochs of this smaller pack), seed 2, QAT, wd 0.1, final-lr ratio 0.1, export of `checkpoint.pt` with the Q3 gate.
2. WDL is not transferred blindly: if wdl-15 wins the running 3+0.03 test, train lambda 0.15 AND lambda 0.0 on Arm D; test the better ArmD variant against B1 and against wdl-15 (only if wdl-15 won). Only the net that is actually strongest in these tests goes into N5; B1 stays the fallback.
3. ArmD-A3-H256 only optional (never from scratch on 371k rows); an optional comparison run (d2clean + Arm D) only if time is left, counted only with a proven win over B1 and ArmD-A2-H256.
4. Release prerequisites: net selection first; then the combination with the confirmed H1 search winners (Lazy SMP, SEEPrune, HistGravity, Futility); then the binding regression and Lichess blunder acceptance by Codex (17... O-O instead of 17... f5) before any N5 build goes online.
The running time test (pid 8616) is not touched. Chain: `automation/n5_armd_a2_chain.py` (waiter pid 3532; waits for `gate9/decision.json`; writes `gate10/selection.json` with every verdict; the final choice is made on those verdicts).
