# Claude night status (branch claude/n51-night, base Codex 8d40235)

Updated 2026-12-12 23:35 MEZ. No main merge, no tag, no Lichess deployment.

## Coordination
* Codex runs the direct time SPRT C_R2 vs A (wdl-15, Syzygy-offline engine 6f8896a2): 3+0.03, 1 thread, concurrency 1, H0 -10 / H1 0, max 500 pairs, state `_n5-check/build/n5/recovery/C_R2-vs-A-time-sprt-3s.jsonl` (8 pairs at 23:16).
* My own duplicate net SPRT (C and C_R2 vs A) was stopped at 23:15 before its first pair (own PIDs only) to avoid a second concurrent timed test.
* Reference package archived read-only: `work/n51-night-2026-12-12/reference` (REFERENCE.json with sha256: engine 6f8896a2..., wdl-15.bnn 62d46835..., candidates B/C/C_R2).

## Implemented (untested = marked)
* TM07 (UCI option `TM07`, default 0): from depth 5 soft-limit extension on score drop >=40 cp (x1.25, >=100 cp x1.5), changed root best move (x1.2, x1.1 if changed one iteration earlier), aspiration fail-low (x1.15), cap x1.8; mate scores excluded; hard limit untouched. Commit 79e4b8d. Bench 8 with wdl-15 = 184,152 nodes, identical to reference (tree identical when off). `tests/test_tm07.py` written, **not yet run** (waiting for a quiet CPU; first run failed on a relative exe path only).
* SPRT: **not started** (CPU reserved for Codex's SPRT).

* GuardKingPressure (option 1 binary, 2 graded) ported from the user's package `Blackthink-N5-N6-Koenigssicherheit` (patch for bb33250, uci.cpp hunk ported by hand) + graded variant (2 attacked ring squares: RFP/futility margins x1.5; >=3: no RFP/NMP/futility). Bench 8 / wdl-15: off 184,152 (identical to reference), binary 279,785, graded 203,522 nodes. **Technically checked (bench only), no strength result.**
* GuardRootLMR (package anti-blunder, default off, bench 204,720). GuardSEEChecks rejected by the package author, not included; GuardTime not included (TM07 covers it).
* Packages extracted read-only to `work/n51-night-2026-12-12/packages` (UCI watchdog, Rust prototype, native optimisation, blunder development, king safety) - not yet reviewed beyond the two search patches.

* ThreatFutility / ThreatLMR / ThreatOrdering (own implementation, separate switches, default off). Confirmed threat = after a FAILED null move (s < beta) the null child's hash move is a SEE-winning capture; stored per ply. A quiet move "addresses" it if it moves the threatened piece, blocks a slider line, or newly defends the (so far undefended) threatened square (pure square geometry, no board copy, no move generation). ThreatFutility: not futility-pruned; ThreatLMR: r-1 when r>=2 (integer search, no half plies); ThreatOrdering: +4096 for such quiets. Singular re-search saves/restores the ply's threat. **Technically checked: bench 8 wdl-15: off 184,152 (identical), ThreatFutility 184,152, ThreatLMR 184,470, ThreatOrdering 181,056; no strength result.** Binary `bt-n51/out/bt-n51-night2.exe` (not PGO, idle-priority build).

* 20 dormant compile-time options are now runtime UCI options (default 0): ContHist, LmrHist, CorrHist, CorrExcl, CorrMinor, CorrMajor, CorrCont2, LmrAdapt, Singular, IIR, LMP, Razor, ProbCut, HistPrune, QDelta, CaptHist, BadCaptOrder, LmrCut, LmrFrac, NodeTM. **Technically checked: bench 8 wdl-15 with all off = 184,152 (identical to reference); each option changes the tree except CorrExcl/Minor/Major/Cont2, HistPrune, NodeTM (probably need their parent option, e.g. CorrHist).** No strength result for any of them; earlier campaigns may have rejected some, so none is adopted without a new SPRT.
* `tools/n51_prescreen.py`: node-based pre-screen (base vs candidate options, fixed nodes, changed moves re-judged by deeper own search, gross-miss counts). Untested so far.

## Next
GuardKingPressure, Threat* (ThreatFutility/LMR/Ordering), CorrHist/Singular runtime switches, N6 data/trainer analysis; SPRT queue after Codex's SPRT ends.
