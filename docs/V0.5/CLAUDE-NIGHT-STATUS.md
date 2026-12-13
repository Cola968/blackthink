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

## 2026-12-13 00:15 MEZ - process housekeeping and C_R2-vs-A SPRT custody
* Three of my own idle background trees from 11 Dec (n5_blunder_regress x2, n5_blunder_isolate; CPU time unchanged for 34 h, results already on disk) and the idle `n5_teacher_study.py` (result `n5-experiments/teacher-study-pilot1.json` complete, n=3000, sha256 d551dbb8..., copied to `n51-night-2026-12-12/archive/`) were terminated by PID. Nothing of Codex's or the Lichess bot was touched.
* 00:08:14 the Codex app server restarted; its children (C_R2-vs-A SPRT at pair 166/500, Lichess bot, QA workers) vanished. **Lichess bot is offline and stays offline until the morning acceptance (user instruction).**
* SPRT resume: I resumed it from its state file at 00:09 with identical arguments; Codex resumed it too at 00:11:27. Two writers -> pair idx 171 and 172 exist twice in the state (dedupe: first record wins, `sprt.py` ignores duplicates and regenerates the PGN from the state). I stopped my own run (pid 9240) at ~00:13; Codex's run (pid 8624/33204) continues. Integrity before the overlap: 171 pairs 0..170, no gaps/duplicates, colour swap in every pair, 0 forfeits, PGN 342 games = 171 pairs. Lock note: `build/n5/recovery/C_R2-vs-A-time-sprt-3s.LOCK` (advisory; a file cannot bind another process).
* No strength claim for C_R2 yet: last seen Elo +7.6 [-16.4,+31.6], LLR +0.84 (bounds +-2.94) at 160 pairs; H0 -10 / H1 0 non-inferiority test.

## 2026-12-13 00:30 MEZ - queued sequential SPRTs (nothing started yet)
* Detached chain `automation/n51_night_chain.py` (pid 34732) waits until no `n5.exe` runs for 60 s (i.e. Codex's C_R2 SPRT is finished), then: (1) `tests/test_tm07.py` on the frozen binary, (2) `n51_concurrency_calib.py` (K = 2/6/8/10 parallel single-thread benches; safe concurrency = largest of 3/4 whose per-engine NPS >= 95 % of the 2-engine value and spread <= 1.10), (3) `n51_sprt_queue.py` with `n51_queue_night1.json`.
* Frozen SPRT binary: `n51-night-2026-12-12/sprt-bin/bt-n51-night3.exe` (sha256 404346933e45...; wdl-15.bnn 62d46835...; non-PGO). Every candidate runs against the same binary with the option off; Syzygy disabled, 3+0.03, 1 thread, Hash 16, claim_draw off, balanced openings, max 500 pairs, bounds pre-registered **elo0=0, elo1=6, alpha=beta=0.05**; hard cutoff 09:50 MEZ.
* Order: TM07, GuardKingPressure=2, ThreatOrdering, ThreatLMR, GuardKingPressure=1, ThreatFutility, CorrHist, Singular, IIR, GuardRootLMR. The queue does not combine winners itself: confirmed H1 results are combined and re-tested in a follow-up queue.
* Nothing in this queue has run; no strength claim.

## 2026-12-13 14:20 MEZ - overnight SPRT results and N6 preparation
**Time-SPRT results (3+0.03, 1 thread, Hash 16, concurrency 1, no Syzygy, own queue, frozen `bt-n51-night3.exe` vs same exe with option off, bounds pre-registered elo0=0/elo1=6, cutoff 09:50):**
* TM07: INCONCLUSIVE after 500 pairs, Elo +9.7 [-3.2, +22.7], LLR +0.93.
* GuardKingPressure=2 (graded): **H0 accepted (rejected)**, -42.3 [-61.9, -23.0] at 260 pairs. Stays off. (Binary variant 1 not run; its bench tree is larger still.)
* ThreatOrdering: INCONCLUSIVE after 500 pairs, +9.7 [-4.0, +23.5], LLR +0.83.
* ThreatLMR: preliminary at 280 pairs, +8.7 [-8.8, +26.2], LLR +0.43 (cut off by time).
* Not run for lack of time: GuardKingPressure=1, ThreatFutility, CorrHist, Singular, IIR, GuardRootLMR.
* Concurrency calibration (8 cores): per-engine NPS vs 2 engines: 6 engines -23 %, 8 engines -31 %, 10 engines -39 %; spread 1.3-1.5 -> rule picked concurrency 1. A confirmed higher concurrency was NOT found; no change of conditions mid-SPRT.
* Codex C_R2 vs WDL15 (3+0.03, H0 -10/H1 0): INCONCLUSIVE after 500 pairs, -4.2 [-18.2, +9.8], LLR +0.16. Non-inferiority is NOT proven. Codex now runs the combination (C_R2 + TM07 + ThreatOrdering + ThreatLMR + Syzygy) vs WDL15, 233/500 pairs at 14:01.
**N6 (owner released training, branch chatgpt/n6-pure-nnue @ 6cef61c, worktree `work/bt-n6`):** inputs verified/prepared, nothing trained yet.
* Raw labels: 12 worker files `recovery/training/C-targeted/labels/worker-*.jsonl` (2,250,000 lines, fields selection_index/shard/row/score_cp), selection sha 9146b777..., source pack d2clean-v1 manifest 479e428c..., teacher exe 6f8896a2..., net 62d46835..., warm-start checkpoint wdl-15 `best.pt` sha 5bd67ee5....
* Exclusion keys (3,070 unique 25-byte keys: 504 suite, 515 prospective suite, regressions, critical list, all prefixes of the 400 openings): `n51-night-2026-12-12/n6/exclusion-keys.hex`, sha 3ffb8f9f..., generator `tools/n6_make_exclusion_keys.py`.
* Environment: torch 2.15.0+cu132, CUDA available (RTX 4070); **disk C: only 27 GB free** (watch checkpoint sizes).
* Detached `automation/n6_chain.py` waits for the Codex SPRT to finish (no n5.exe for 60 s), then: build n6.exe (idle priority) -> pure pack -> `n6_launch_ab.py --execute` (A0 H256, B0 H512, Q3 + engine parity) -> `n6_quality_gate dev` (A=WDL15 vs A0/B0, 504 suite 25k nodes and 12 ms; Stockfish only as an assessment judge, never for labels). Targets: stage 1 <=11/504, stage 2 <=5/504 (paired vs measured A baseline). No strength claim until it has run.

## 2026-12-13 14:15 MEZ - N6 chain v2: provenance gate, full-runner wait, restartable steps
* **Teacher provenance (verified, not just recomputed):** the original 2.25M/40k relabel run's own script (`_n5-check/tools/n5_relabel_c.py`, sha 5f0ad031...) pins `ENGINE_SHA256` 6f8896a2e91d2990... and `NET_SHA256` 62d46835cd935d89..., re-verifies them (plus selection 9146b777... and pack manifest 479e428c...) at every start, aborts on mismatch, and hard-codes `teacher/blackthink.exe` + `teacher/wdl-15.bnn` (copies dated 12 Dec 19:05, before the first label at 19:19). The chain now compares the files against those pins parsed from that script (also the offline package copies). Passed at 14:11. Limit: the label files themselves carry no hash, so the pin + start-verification + file dates is the available evidence.
* Wait condition now = no `n5.exe` AND no `sprt.py`/`sprt_replay.py` process (CIM command-line match), three consecutive checks 20 s apart.
* Restart behaviour: per-step markers in `n51-night-2026-12-12/n6/state`; the launcher's plan is executed step by step (widen, A0, B0, exports); the trainer resumes from `checkpoint.pt` by rerunning the same step; partial exports are redone; each step gets one automatic retry, then the chain exits non-zero (I am notified because it runs as a tracked background task).
* Still no training/strength result.

## Next
GuardKingPressure, Threat* (ThreatFutility/LMR/Ordering), CorrHist/Singular runtime switches, N6 data/trainer analysis; SPRT queue after Codex's SPRT ends.
