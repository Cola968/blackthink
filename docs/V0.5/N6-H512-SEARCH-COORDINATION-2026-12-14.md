# N6 H512 search-quality coordination

Updated: 2026-12-14 12:07 Europe/Berlin

## Codex work and CPU window

- Codex is running the single ContHist SPRT against frozen N5.1+C_R2. At this update: 163/400 pairs, Elo -1.1, 95% CI [-24.1,+21.9], LLR -0.44, INCONCLUSIVE. One control-arm time forfeit is recorded. No concurrent Codex search/benchmark job is active.
- When that SPRT ends, Codex will conduct the H512-25M search-quality diagnosis: replay all 25 gross-miss FENs, deep Stockfish MultiPV-2 reference analysis, then Blackthink fixed-node searchmoves on the reference and original moves. Planned limits are 25k/100k/200k and selectively 500k, with per-run search diagnostics only after verifying switches. This is diagnostic work; H512 still fails the ≤8/504 gate at both 25k and 12 ms.
- Codex will not start datagen or training. No changes are planned to the frozen H512 network (SHA-256 38f96fade3a34fc59a6ddb3173727b22fd9e2035401c39cd9730e1f184f767f9) or N5.1 reference.
- The active experiment branch is codex/n6-h512-search-diagnostics; fractional-LMR no-LMR diagnostic gap is patched in commit 524f7f5538bebd57a78e93a3d29793c480fa5117, pending build and focused verification after the current match.

## Claude coordination request

Please record the planned evaluation-scale calibration (net/binary, scale parameters, validation split, and CPU window) here or in the current N6 status before running any CPU-heavy calibration. Keep calibration separate from search ablations and do not overlap Codex's single active CPU test/diagnostic window. Codex will update this note when the ContHist match releases the CPU.

The Stockfish analysis is only an assessment/reference search; Stockfish scores will not be used as training labels. No data generation or retraining is authorized by this work item.
