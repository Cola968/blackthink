# N6 gross-miss diagnosis – full report (28 positions, 2026-12-14)

Setup: `tools/n6_miss_diagnosis.py`, `n6_miss_control.py`, `n6_miss_analyze.py`; engine `blackthink-n51.exe` 5f101e92…, nets N5.1 (A), H512-25M (A0), H512×0.78 (B0), Threads 1, Hash 128, default search options. Stockfish MultiPV 3 (1M/3M nodes, 12M if unstable) **only as assessment reference**. Positions = every 504-suite position with a gross A0 or B0 miss at 25k or 12 ms (28 FENs; A0 25, B0 21 incl. 2 12 ms-only). Evidence: `n6-diagnosis/` (`positions.jsonl.gz` raw, `analysis.md/json`, `control.json`, `CASE-TABLE.md` per case).

## Findings (with confidence)
1. **Most misses are budget-dependent root-move choices, not a persistent evaluation error.** Regular search at 500k nodes is non-gross in 21/25 (A0) and 17/21 (B0) cases; 4 (A0: 169, 196, 209, 442) and 3–4 (B0: 149, 169, 295, 442) persist to 500k (category F, unexplained). *Confidence: high (direct data).*
2. **No evaluation blind spot (D) found.** In the forced searches at 500k the net's own value of the reference move is ≥ the miss move's in 22/25 (A0) and 18/21 (B0) cases; in none is the miss more than +100 cp above the reference. D is **not supported, but not excluded** for the persistent cases (not searched beyond 500k). *Confidence: medium.*
3. **Noise floor.** Neutral perturbations (21k–30k nodes, Hash 64/256) turn a 25k-gross position non-gross in 12 % (A0) / 9 % (B0) of runs. Any tree change flips some roots at this budget.
4. **Reduced pruning rescues more than the noise floor – RFP most.** Single-rule switches, each verified to change the tree in 25/25 (A0) and 19/19 (B0) positions, share of 25k-gross cases that become non-gross at 25k nodes (A0 / B0): **RFP off 36 % / 32 %**, Futility off 20 % / 11 %, SEEPrune off 20 % / 26 %, weak LMR 24 % / 16 %, NMP~off 16 % / 16 %. RFP is ~3× the noise floor in both nets, the others are within ~1–2×. At 100k nodes the switches do **not** beat default search (default 16/25, 10/19 vs RFP off 13/25, 11/19) – consistent with a budget effect: loosened pruning finds the right move earlier, but nodes saved by RFP are not needed at higher budget. *Confidence: medium for "RFP is the most implicated rule"; low for "RFP is the cause" – no instrumentation yet, 25 positions, 'off' also changes search depth per node.*
5. **Consistent with the calibration study** (`N6-H512-CALIBRATION-STUDY.md`): RFP margin 80/ply is a fixed cp constant tuned to the narrower N5.1 scale; H512's static eval spread is ~29 % wider, so RFP/futility conditions fire more often. Scaling the net by 0.78 reduces but does not remove RFP sensitivity (32 %) – so scale alone does not explain it. **Hypothesis only.**
6. **Categories (28 FENs):** quiet_defence 9, convert 8, draw_defence 4, king 4, strategy 2, tactics 1. Persistent to 500k: convert 169, 196, 295, 149; quiet_defence 442; king 209. The two 12 ms-only B0 misses (E?) were not examined further (time-budget node counts are in the raw data; no conclusion).
7. **Scaled vs unscaled:** B0 has fewer gross cases at 25k (19 vs 25 on the suite) but the residue that persists to 500k is of similar size (A0 4, B0 3–4); the scaling shifts when the right move is found, it does not remove the persistent cases.

## What is NOT established
- No search rule is proven responsible; there is no instrumented trace (Codex task).
- No statement about Elo. Gross-miss counts are not strength.

## Handover to Codex (what to instrument)
- Root decisions in A0 25k for idx 138, 251, 396, 13: log, per root move, depth reached, whether it was pruned by RFP/futility/NMP/SEE-prune or LMR-reduced, and the node at which the reference move got searched/re-searched.
- Check whether RFP/futility margin triggers correlate with |static eval| above the N5.1-scale; calibration study: share |eval|>80 61.8 % → 71.4 %.
- Persistent cases (169, 196, 209, 442, 149, 295): need searches >500k and a Stockfish deep reference to decide D vs F.

## Next step (pre-registered, single value)
A single UCI-option test (no code, no training, no net change): `RFPMargin = 103` (=80 × 363/281, the std ratio from the calibration study, derived before looking at any RFP data of the suite) on A0 over the full 504 suite at 25k and 12 ms, same tool/options as before. One value only; no further margins. Result is documented regardless of outcome; the holdout is not touched by it.
