# Claude night status (branch claude/n51-night, base Codex 8d40235)

Updated 2026-12-12 23:20 MEZ. No main merge, no tag, no Lichess deployment.

## Coordination
* Codex runs the direct time SPRT C_R2 vs A (wdl-15, Syzygy-offline engine 6f8896a2): 3+0.03, 1 thread, concurrency 1, H0 -10 / H1 0, max 500 pairs, state `_n5-check/build/n5/recovery/C_R2-vs-A-time-sprt-3s.jsonl` (8 pairs at 23:16).
* My own duplicate net SPRT (C and C_R2 vs A) was stopped at 23:15 before its first pair (own PIDs only) to avoid a second concurrent timed test.
* Reference package archived read-only: `work/n51-night-2026-12-12/reference` (REFERENCE.json with sha256: engine 6f8896a2..., wdl-15.bnn 62d46835..., candidates B/C/C_R2).

## Implemented (untested = marked)
* TM07 (UCI option `TM07`, default 0): from depth 5 soft-limit extension on score drop >=40 cp (x1.25, >=100 cp x1.5), changed root best move (x1.2, x1.1 if changed one iteration earlier), aspiration fail-low (x1.15), cap x1.8; mate scores excluded; hard limit untouched. Commit 79e4b8d. Bench 8 with wdl-15 = 184,152 nodes, identical to reference (tree identical when off). `tests/test_tm07.py` written, **not yet run** (waiting for a quiet CPU; first run failed on a relative exe path only).
* SPRT: **not started** (CPU reserved for Codex's SPRT).

## Next
GuardKingPressure, Threat* (ThreatFutility/LMR/Ordering), CorrHist/Singular runtime switches, N6 data/trainer analysis; SPRT queue after Codex's SPRT ends.
