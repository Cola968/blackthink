# N4 acceptance record — 2026-12-10

Status: **local relative-strength gates passed; external CCRL calibration and deployment decision remain open.**

## Data and training provenance

- The immutable source pack had eight rows matching the excluded opening-position set. The separate D2-clean derivative removed those eight rows; the source pack was left unchanged.
- D1–D6 passed on the D2-clean pack. Manifest SHA-256: `479e428cec044c1806ecf80a2baf74d80b6806af720ac8f1bfb78559738a0f2b`.
- Pack size: 25,008,047 positions (22,500,158 train; 2,507,889 validation), 32 bytes per record. Own Blackthink labels only; no external teacher manifest. Train/validation overlap and duplicates: zero. D2 opening matches in train/validation: zero.
- N3 sanity passed on 200,000 sampled rows in each split, with zero invalid positions and zero unknown results.
- Source generator commit: `3810cd85f448fbc923d2931fe1f854218b0bdf6e`; generator engine SHA-256: `355ab3378d43cd4c82b55919cd34fc4a0d1b65784c317c83fe4281b538fe5fa3`; N3 teacher SHA-256: `ae2d213b2d46d3b0f65d48f6efab96b28331aa8779d62c928195678da00b995e`.
- Candidate engine source base commit: `c3faecf19740557668f902b92b8e998c373313f8` (local V5 source commit: `3810cd85f448fbc923d2931fe1f854218b0bdf6e`).

## Candidate

- Architecture: BT-A2, hidden 256, king buckets, material output buckets, SCReLU, QAT enabled, WDL loss weight 0, batch 16,384, 40 epochs, seed 2, scratch training (not an N3 warm start).
- Best checkpoint SHA-256: `643740b2b9d1c419909b89fc00ba20a81a042a654173721398051d97f0d8b956`.
- Exported network SHA-256: `f2a1afaa4a646ea7fb82253fcf739df46c3cc4bed052e522c620b616851b53d1`.
- Final recorded validation loss: `0.0015136348834892685` at epoch 40 / step 54,920.
- Quantisation/export grid: 100,000 validation rows; maximum grid fidelity error 1.00014 cp. Integer-network validation MSE `0.0015147602`; six-position engine cross-check had zero mismatches. The 100k measure is held-out validation data, while the engine cross-check is only six positions.

## Paired self-play against N3

Both runs used the same Blackthink executable with only `EvalFile` changed, Hash 128 MB, concurrency one, the same 400-opening paired set with color reversal, and SPRT H0/H1 = 0/10 Elo, alpha/beta 0.05, minimum 40 pairs. The runner's adjudication uses `board.outcome(claim_draw=False)`; it explicitly handles threefold repetition and the fifty-move rule. The engine exposes no `SyzygyPath` option, and no tablebase path was provided. These are **relative self-play results**, not CCRL Elo.

| Condition | Games | Candidate W/D/L | Relative Elo (95% interval) | LLR / bounds | Decision |
|---|---:|---:|---:|---:|---|
| 100,000 nodes per move | 80 | 56/20/4 | +269.4 [+202.2, +359.6] | +4.43 / [-2.94, +2.94] | H1 pass |
| 3+0.03 | 80 | 59/21/0 | +328.3 [+263.2, +418.9] | +8.34 / [-2.94, +2.94] | H1 pass |

Candidate executable SHA-256: `355ab3378d43cd4c82b55919cd34fc4a0d1b65784c317c83fe4281b538fe5fa3`. N4 logs, PGNs, JSONL state files and launch manifest are under `work/blackthink-n4-fast-v5-2026-12-09/milestones/25m-final/n4-night-run-2026-12-10-runtime-fix/strength-vs-n3/` on the local PC; do not treat this repository-relative reference as a checked-in artifact.

## Outstanding gates

- No absolute rating is stated here. CCRL calibration against at least three locally source-verified reference engines is pending.
- NPS comparison, alternating five-run Ryzen measurements, and full engine technical freeze remain pending.
- The checked-in N4 campaign result is local evidence only; this record does not claim publication to GitHub or promotion to the Lichess bot.
- The new lazy-accumulator change in this branch is experimental and has not passed tests or strength gates yet.

## Windows runtime and lazy-accumulator checks

- The active compiler is LLVM-MinGW Clang 23.1.7 (`clang++`, x86_64-w64-windows-gnu). Its `libunwind.dll` and `libc++.dll` are in the toolchain's `bin` directory.
- CMake now adds `-static` for GNU-front-end Windows executable targets. The rebuilt `test_nnue.exe` and `blackthink.exe` import neither `libunwind.dll` nor `libc++.dll`; each ran from a fresh PowerShell child environment with PATH restricted to Windows system directories.
- Python guards in the NNUE test/data/training entrypoints set `SEM_FAILCRITICALERRORS` before launching children; `py_compile` passed for all modified scripts.
- Lazy accumulation stores per-ply feature deltas and king state and materializes on evaluation. The full `test_nnue` and `test_nnue_kb` executables passed, including delayed multi-ply A1/A2 materialization, scalar/AVX2 parity, null moves, castling, en passant, promotions, Finny reuse, and search accumulator checks. These are correctness results only; NPS and strength gates for the lazy candidate are still pending.
