# Reliability-weighted Correction History on RC1 — preparation

## Hypothesis

Correction History currently updates every informative LOWER/UPPER/EXACT result at the same depth-based learning rate. But `best - raw_eval` from a non-EXACT result is censored: the returned score is a bound, not a point estimate. A conservative variant keeps the current update eligibility and correction tables, uses the existing depth-based rate for EXACT results, and halves the rate for LOWER/UPPER bounds. This is a single, opt-in change; it does not change pruning or score application.

## Isolated candidate

- Base source: Claude RC1 at `ce2c46a22b145a1c72c045e2d48e13d146b188cf`.
- Candidate folder: `_n6-acceptance/corrhist-reliability-rc1-candidate/`.
- Changed files: `src/search.hpp` adds a default-off UCI option; `src/uci.cpp` wires it; `src/search.cpp` passes the existing bound type to `update_correction` and halves learning rate for non-EXACT bounds only when enabled.
- Existing protections remain: no update from mate scores, check nodes, restricted root/excluded-move searches; non-informative LOWER/UPPER cases remain gated out.
- Three-arm screen is prepared: packaged RC1 defaults; candidate with CorrHist=1 and reliability off; candidate with CorrHist=1 and reliability on. This distinguishes the learning-rate change from plain Correction History while also comparing the resulting candidate to RC1.
- All arms use H512, identical 504 FENs, 1 thread, 128 MB Hash, Move Overhead 0, and a 25k node ceiling. The runner verifies the RC1 control move for all 504 before evaluating candidate deltas.

## Current status

- Source staging and runner only; no build or test has started.
- A fresh exclusive CPU window was requested at 09:46 Europe/Berlin on `claude/n51-night`. Codex has released the prior slot and is waiting for confirmation.
- This is experimental. It will be rejected unless the weighted arm shows a clear paired quality improvement over both RC1 defaults and unweighted CorrHist. No holdout or SPRT without a strong first-stage signal.