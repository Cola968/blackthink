# N6 H512 25M acceptance — Codex status

Snapshot: 2026-12-14 07:37 Europe/Berlin  
Branch: `codex/n6-h512-25m-acceptance`  
Mode: preparation only; no engine build, suite run, SPRT, benchmark, or training started by Codex.

## Handoff and resource gate

Claude's existing status report on `claude/n51-night` was updated 07:23:45 local. It reports 7,088 completed 64-game chunks, C: 20.4 GiB free, RTX 4070 at 94% utilization / 2,817 MiB / 61.02 °C, and H512 training metrics at step 1,200. Datagen output had reached 32,629,340 train rows and 3,643,857 validation rows at about 762.4 raw train rows/s. This confirms downstream training has started, but is not a final handoff.

No H512-25M handoff manifest or explicit exclusive CPU release has been provided to Codex. The frozen H512 acceptance plan therefore blocks all CPU-intensive acceptance tasks. No SPRT, engine search suite, feature test, or datagen speed benchmark has been started. GPU training remains Claude's.

A quick local process snapshot showed two newly started bash processes, 16 `bt_selfplay` processes were not re-counted in this snapshot, and Windows process command-line access remains restricted. Do not infer direct process ownership from names alone or terminate any process.

## Prepared acceptance sequence

After a timestamped Claude handoff and exclusive CPU release:

1. Verify handed-off engine/network/report/config hashes, training provenance, CUDA device, and exact independent-holdout exclusion evidence.
2. Run production-engine NNUE parity for the handed-off H512 net.
3. Score the frozen 504-position suite and verified independent holdout at both 25k nodes and 12 ms; one thread, same effective UCI settings, separate output files.
4. Apply the existing gross-miss judge and report fixed/new/remaining errors and per-category counts, with legal bestmove/PV checks and median NPS.
5. If all technical gates pass, compare directly against the frozen N5.1 reference under paired, identical time conditions. An undecided test is INCONCLUSIVE.
6. Only after network acceptance, evaluate Correction History, Singular Extensions, and Continuation History individually as specified in the acceptance plan. Datagen throughput benchmarks come after these tests and only if CPU capacity is explicitly free.

No quality gate is waived. No claim is made that the 8/504 target or noninferiority has passed.

## Next action

Wait for the final 25M artifact manifest, Q3/parity/holdout evidence, and explicit CPU release. Continue preparation only. No extra monitor was started; Claude's existing GitHub monitor remains the status source.


## Preparation update — 2026-12-14 07:40 Europe/Berlin

- Confirmed locally: the 504 suite has 504 unique FENs and SHA-256 `34d56200d7bbaaa191011eb5a4b094e1dad84aefabb93f40abd02aae82a7d692`; the prospective holdout has 515 unique FENs and SHA-256 `4555d25df74f59a2ca18612dff17c7669fd95452a2740102f99bd28be0f5cc2c`. Holdout independence still requires the 25M training-manifest exclusion proof.
- Source review found that `CorrHist`, `Singular`, and `ContHist` are compile-time constants in the inspected `_n5-check/src/search.hpp`, not advertised UCI options. The existing `search_queue.py` UCI arms must not be used unchanged; otherwise a requested treatment may be rejected or silently fail to represent the feature. Per-feature binaries/isolated source variants must be prepared from the exact handed-off source after the H512 network gates and CPU release.
- Added the acceptance-input template `docs/V0.5/N6-H512-25M-acceptance-inputs.template.json`. Candidate hashes and release timestamp remain intentionally empty pending Claude's formal handoff.
- No tests/builds/engine processes were launched. Claude's GPU training remains active per the 07:23 monitor; no exclusive CPU release has arrived.


## Acceptance update — 2026-12-14 06:54:19 UTC UTC

- Claude's machine-readable handoff is `ready`, `cpu_release_confirmed=true`; final monitor reports epoch 3, step 4,596, and GPU idle. The CPU release marker says 07:3x (minute-level, not a fully precise timestamp). No active `bt_selfplay` or `fastchess` process was present, GPU was 1%, and short process CPU deltas were zero before test start.
- Verified H512 network SHA-256 `38f96fade3a34fc59a6ddb3173727b22fd9e2035401c39cd9730e1f184f767f9`; Q3 report SHA `847355be7d5caa9c06e0573dc80f9ddd9d19e6fd0c3a6c8fa6b995eb000f970a`; pack manifest SHA `d98ff8ffc709a694f76441ad072941676abcbee8fa02f97d62c9fc0036c9b02f`. N5.1 engine SHA and C_R2 SHA match frozen references; Stockfish 19 judge SHA is `45bc8e4969147db9c2eb533810637994619bff0eacc81ccfd9854394901bcbd0`.
- Full holdout overlap audit passed: 0 overlap among 515 holdout keys in 27,957,117 packed train/validation records. Audit report: `_n6-acceptance/holdout-audit-H512-25M-515-20261214T0746.json`.
- Productive engine/Python Q3 exact parity passed on 1,019 unique suite positions, 0 mismatches: `_n6-acceptance/parity-H512-25M-20261214T0749.json`.
- 504 fixed-node gate (25k): N5.1 C_R2 baseline 18 gross misses; H512-25M 25; 9 rescued, 16 new, net +7 gross misses; exact McNemar p=0.230. H512 fails the ≤8/504 target. 12 ms segment is still running; no other compute task is active.


## Acceptance update — 2026-12-14 07:03:49 UTC UTC

- 504 fixed-node result: baseline 18 gross misses, H512 25; 9 rescued / 16 new, exact paired McNemar p=0.230.
- 504 time result (12 ms): baseline 16 gross misses, H512 25; 7 rescued / 16 new, exact paired McNemar p=0.093.
- H512 misses the ≤8/504 gate at both budgets. The extra errors are spread mainly across conversion and quiet-defense categories, with additional king-safety and draw-defense misses. Detailed FEN/move/loss rows are in the saved suite report. I will not start the strength SPRT or feature ablations while this required suite gate fails.
- Independent 515 holdout scoring is still in progress. This is the only active acceptance job; the Stockfish judge CPU time advanced during the latest snapshot. No datagen benchmark or other test overlaps it.


## Holdout score complete — 2026-12-14 07:06:27 UTC UTC

- Independent 515-set audit passed with 0 train/validation overlaps across 27,957,117 packed rows; suite hash and pack manifest hash are pinned in the audit report.
- Holdout gross misses at 25k: N5.1 baseline 14, H512 11 (11 rescued, 8 new). At 12 ms: baseline 12, H512 12 (8 rescued, 8 new). These are descriptive counts, not a strength result.
- H512 still fails the required 504 development suite (25 vs 18 at 25k; 25 vs 16 at 12 ms). The strength SPRT and search-feature SPRTs remain blocked by the plan's suite acceptance gate. No feature or speed experiment has started.
- Holdout report: `_n6-acceptance/H512-25M-vs-N5.1-holdout-20261214.json`.


## Search-feature test readiness correction

The earlier source review examined the older local `_n5-check/src` tree, not the exact handed-off N5.1 engine. I ran a read-only UCI option query against the pinned handoff binary (SHA `5f101e92...`). It advertises `HistGravity` (default 1), `ContHist` (0), `CorrHist` (0), and `Singular` (0) as runtime options. The previous note claiming these were unavailable UCI switches does not apply to this binary and has been corrected in the input template.

H512 failed the 504 suite gate. Any requested feature screen will therefore use the frozen N5.1 C_R2 baseline as its search/net control and change exactly one feature at a time; it cannot convert the H512 failure into a pass or authorize promotion. Continuation History treatment explicitly sets `HistGravity=1, ContHist=1`, with control `HistGravity=1, ContHist=0`.


## Targeted blunder follow-up and search option check — 2026-12-14 07:12:10 UTC UTC

- The 16 newly introduced 504-set gross errors are identical at 25k and 12 ms. Categories: convert 4, draw defence 4, quiet defence 4, king 2, strategy 1, tactics 1.
- At 100k nodes the H512 best move changed from its 25k choice in 14/16; at 500k it changed in 16/16 and matched the N5.1 move in 12/16. Median H512-minus-C_R2 score difference over these positions at 500k was -2 cp. This supports a strong depth/search interaction but does not prove that the NNUE is error-free; four moves still differed at 500k. Diagnostic file: `_n6-acceptance/blunder-followup-H512-20261214.json`.
- Read-only UCI preflight against the actual frozen engine confirms runtime `CorrHist`, `Singular`, `ContHist`, and `HistGravity` options (defaults 0, 0, 0, 1 respectively). This corrects the stale source-only assessment from the local older source tree.
- H512’s direct N5.1 strength SPRT remains blocked because the 504 acceptance target failed. The separately requested feature screens, if run, use frozen N5.1/C_R2 on both arms and alter only one runtime switch; they cannot rescue or pass H512.


## Search feature screen update — 2026-12-14 08:18 Europe/Berlin

- Preserved the failed initial CorrHist attempt for diagnosis: the harness failed before any game because python-chess rejected `Ponder` as an automatically managed UCI option. Its log/PGN were zero bytes and no pair state was recorded; that attempt is not evidence for or against CorrHist. Only my own stuck test session was stopped.
- Restarted CorrHist against the frozen N5.1 binary and C_R2 network on both arms, one thread and 128 MB Hash, 3+0.03, paired balanced 400-opening set, `claim_draw=False`; treatment changes only `CorrHist=1` versus `CorrHist=0`. Removed the redundant `Ponder` configuration because the engine default is false and python-chess owns that option.
- Active run uses resumable JSONL state and paired PGN under `_n6-acceptance/search-sprts/`; current outcome is pending. No H512 candidate or network is under this feature screen.
- H512’s 504-suite gate remains failed (25/504 at both 25k and 12 ms), so H512 strength testing and any H512 feature promotion remain blocked. Search feature results on the frozen N5.1 control cannot waive this gate.
- CPU/GPU snapshot before restart showed the handoff’s GPU still idle (prior fresh sample 1%); current resource usage is not being augmented by any second test. No datagen benchmark has started.


## 15-minute progress — 2026-12-14 08:33 Europe/Berlin

- CorrHist paired screen remains the only compute job. At the snapshot it had 48/400 completed pairs (96 games), W/D/L 17/61/18, 0 forfeits, Elo estimate -3.6 with 95% interval [-40.6,+33.3], LLR -0.24 against bounds [-2.94,+2.94]. Status: INCONCLUSIVE; no acceptance or rejection. State is append-only/resumable at `_n6-acceptance/search-sprts/CorrHist-N5.1-C_R2-3+0.03.jsonl`; opening set has 400 balanced lines (hash recorded locally in prior report).
- The initial attempted run recorded 0 pairs due the managed-Ponder-option startup error; the corrected run omits only that invalid option and keeps the declared test parameters unchanged. No engine behavior changed.
- Frozen H512 acceptance remains: exact Q3 parity 1,019/1,019; 504 gate 25/504 at both budgets (target <=8 missed); independent holdout 11 vs 14 at 25k and 12 vs 12 at 12 ms. Therefore H512 is not accepted. The H512-versus-N5.1 strength result and H512 NPS are not yet measured; no result is inferred from holdout counts.
- Resources: single SPRT concurrency, one engine thread per arm; no datagen/build/second test. RTX 4070 sampled at 1%, 5.31 W, 44.36 C, 1,835 MiB. No numerical CPU total was captured; test throughput remains isolated from other planned CPU jobs.
- Next: let CorrHist reach a valid SPRT bound or its 400-pair cap, then run Singular and Continuation History independently if time and CPU window permit; test H512 strength only as a clearly diagnostic result without waiving the failed 504 gate. Datagen speed tests stay last.


## 15-minute progress — 2026-12-14 08:48 Europe/Berlin

- CorrHist screen: 100/400 pairs (200 games), W/D/L 33/119/48, 0 forfeits; Elo estimate -26.1, 95% interval [-55.2,+2.6], LLR -1.45 within SPRT bounds [-2.94,+2.94]. INCONCLUSIVE. Continue with the same state and parameters; no feature result is being called a win or loss yet.
- Active settings remain same frozen N5.1 binary and C_R2 network in both arms; only CorrHist differs (1 vs 0), 1 thread, Hash 128, Move Overhead 0, 3+0.03, balanced 400-opening file, claim_draw=False, alpha/beta 0.05, H0=0/H1=10 Elo, max 400 pairs. Ponder is omitted because it is false by default and managed by python-chess.
- GPU sample 2%, 5.30 W, 44.47 C, 1,835 MiB; no other compute test or training launched. CPU total utilization was not sampled; no competing job exists in this session.
- H512 remains unaccepted at 25/504 gross misses at each budget. Its SPRT is still planned as diagnostic after the feature screen, explicitly unable to waive that gate. H512 NPS has not been measured. Datagen benchmark remains deferred.


## 15-minute progress — 2026-12-14 09:03 Europe/Berlin

- CorrHist paired screen: 149/400 pairs (298 games), W/D/L 55/174/69, no forfeits. Elo -16.3, 95% interval [-40.3,+7.5], LLR -1.44 within [-2.94,+2.94]. INCONCLUSIVE. Continue the same saved state; no acceptance.
- Active resources: one paired screen, one thread per engine, same pinned N5.1 binary and C_R2 net; 400-opening paired set, 3+0.03, claim_draw=False, only CorrHist varies. RTX 4070 sample 1%, 5.22 W, 44.61 C, 1,580 MiB.
- H512 remains 25/504 gross misses at 25k and 12 ms, so the <=8 criterion is unmet. Independent holdout is mixed (11 vs 14 at 25k; tie 12 vs 12 at 12 ms); it does not compensate for the dev-gate failure. No H512-vs-N5.1 result or NPS measurement yet.
- No active datagen, build, training, second SPRT, or benchmark was started. Next work remains completion of this feature test, then individual Singular/ContHist screens; H512 strength remains diagnostic only and cannot pass the quality gate. Datagen speed testing remains deferred until prior tests finish and CPU is free.


## 15-minute progress — 2026-12-14 09:18 Europe/Berlin

- CorrHist: 195/400 pairs (390 games), W/D/L 77/217/96, 0 forfeits; Elo -16.9, 95% interval [-38.4,+4.4], LLR -1.85 within [-2.94,+2.94]. INCONCLUSIVE. Continue the unchanged test and append-only state; no pass/fail decision yet.
- RTX 4070 sampled at 2%, 5.16 W, 44.50 C, 1,585 MiB, showing no GPU workload. This session has only the one paired search screen and no other intensive job; CPU total percentage was not directly measured.
- H512 technical/quality status unchanged: parity passed, independent holdout mixed, development 504-suite failed at 25/504 for both limits versus the <=8 target. A direct H512-vs-N5.1 match remains for diagnostic measurement only, and cannot waive the failed suite gate.
- No datagen speed test or NPS benchmark yet. Those remain after the search screens and only if the CPU is free.


## 15-minute progress — 2026-12-14 09:33 Europe/Berlin

- CorrHist: 233/400 paired openings (466 games), W/D/L 95/259/112, 0 forfeits. Elo -12.7, 95% interval [-32.4,+6.9], LLR -1.77 inside [-2.94,+2.94]: INCONCLUSIVE. The saved JSONL/PGN paths and parameters remain unchanged.
- RTX 4070 sampled 2%, 5.38 W, 44.55 C, 1,585 MiB. No GPU-heavy work or other CPU test is active; current CPU workload is only the one-thread-per-engine match.
- H512 remains below acceptance: 25 gross misses versus the <=8 limit in both 25k and 12 ms gates; independent holdout remains 11 vs 14 and 12 vs 12. Do not promote or report noninferiority. A diagnostic H512-vs-N5.1 SPRT and H512 NPS are still pending.
- No datagen benchmark has started. Next: finish CorrHist to a real boundary or 400-pair cap, then sequence the requested feature screens and H512 diagnostic comparison based on remaining time.


## CorrHist SPRT completed — 2026-12-14 09:46 Europe/Berlin

- Result: H0 accepted (FAIL) after 289 paired openings / 578 games (400-pair maximum). W/D/L from candidate perspective: 112/325/141; no forfeits. Elo estimate -17.4, 95% interval [-34.6,-0.4], ordered LLR -2.95 crossing lower bound -2.94. CorrHist is rejected for this N5.1/C_R2 setup; do not promote it.
- Frozen engine SHA-256 5f101e9260f516e0de9bde658f3d76045801d3ead2be402bc7102dd670277410; C_R2 SHA-256 43ee459a3707ca1514bb5b161385e5ee569449c6a7e4eb3fb2f74651d8d923d5. Candidate and baseline were the same binary/net; only CorrHist=1 vs 0 differed. Threads=1, Hash=128 MB, Move Overhead=0, 3+0.03, balanced 400-opening paired set, claim_draw=False, H0=0/H1=10, alpha/beta=.05, minimum 30 pairs.
- Resumable pair-state SHA-256 893dcfb5c73e4a1d6f8cd504fedefbf15deb3a742a492a17489e4d8507844611; PGN SHA-256 7fbbc61ef203a618d6c2bd5c8b60bbc1d17d05027a6d1e692c0b8b2c00d12627. Paths: _n6-acceptance/search-sprts/CorrHist-N5.1-C_R2-3+0.03.jsonl and .pgn.
- Original managed-Ponder startup failure produced no pairs; the corrected run was uninterrupted and used the unchanged test plan. The zero-pair failed artifact remains as a zero-byte .log only and is not included in the decision.
- H512 remains unaccepted: 25/504 on both 25k and 12 ms versus <=8. Next, perform the requested H512-vs-N5.1 strength check as diagnostic only (it cannot waive that gate), then continue the remaining isolated Singular and Continuation History tests if the time window permits. Datagen throughput remains last.


## 15-minute progress — 2026-12-14 10:03 Europe/Berlin

- CorrHist completed with H0 accepted (FAIL), 289 pairs / 578 games, 112/325/141 W/D/L, 0 forfeits, Elo -17.4 [-34.6,-0.4], LLR -2.95. It is rejected for N5.1+C_R2. Full state and PGN hashes are recorded in the previous section.
- Direct H512-25M vs frozen N5.1+C_R2 diagnostic is active (not an acceptance pass): 33/400 pairs, 66 games, W/D/L 25/27/14, 0 forfeits, Elo +58.5 with 95% interval [-3.4,+124.3], LLR +0.54 within [-2.94,+2.94]. This is highly uncertain and explicitly INCONCLUSIVE. Only EvalFile differs; same N5.1 engine SHA, 1T, Hash 128, Move Overhead 0, 3+0.03, paired balanced openings, claim_draw=False.
- H512 remains failed on the required 504 suite (25/504 at both budgets vs <=8); the direct match cannot reverse that result. The independent holdout remains 11 vs 14 at 25k and 12 vs 12 at 12 ms.
- RTX 4070 sampled 1%, 5.14 W, 44.45 C, 1,585 MiB. No other compute-heavy job or datagen test is active. Singular and Continuation History screens are still pending after the diagnostic match; NPS remains pending.


## 15-minute progress — 2026-12-14 10:18 Europe/Berlin

- H512-25M vs N5.1+C_R2 diagnostic: 95/400 pairs (190 games), W/D/L 67/82/41, 0 forfeits, Elo +47.8 with 95% interval [+12.3,+84.4], LLR +1.31 within [-2.94,+2.94]. Still INCONCLUSIVE. Continue without changing parameters.
- Identical frozen engine on both arms; only EvalFile changes (H512 SHA 38f96fade3a34fc59a6ddb3173727b22fd9e2035401c39cd9730e1f184f767f9 versus C_R2 SHA 43ee459a3707ca1514bb5b161385e5ee569449c6a7e4eb3fb2f74651d8d923d5). 1 thread, Hash 128, Move Overhead 0, paired balanced 3+0.03, claim_draw=False, max 400.
- This positive early estimate is not a decision, is not a noninferiority proof, and cannot waive H512's failed 504 gate (25/504 at both limits versus <=8). No promotion.
- GPU sample 1%, 5.30 W, 44.47 C, 1,585 MiB. No competing test/datagen/training. CorrHist is rejected (H0) as documented; Singular and Continuation History remain queued.


## 15-minute progress — 2026-12-14 10:33 Europe/Berlin

- H512-25M vs N5.1+C_R2 diagnostic: 137/400 pairs (274 games), W/D/L 103/105/66, 0 forfeits, Elo +47.2, 95% interval [+16.2,+79.0], LLR +1.70 within [-2.94,+2.94]. Still INCONCLUSIVE. Early positive result is not an acceptance decision.
- Hashes/settings unchanged: N5.1 engine SHA 5f101e9260f516e0de9bde658f3d76045801d3ead2be402bc7102dd670277410; H512 net 38f96fade3a34fc59a6ddb3173727b22fd9e2035401c39cd9730e1f184f767f9; baseline C_R2 43ee459a3707ca1514bb5b161385e5ee569449c6a7e4eb3fb2f74651d8d923d5. Threads=1, Hash=128, Move Overhead=0, 3+0.03, balanced paired openings, claim_draw=False; only EvalFile differs.
- Critical caveat unchanged: H512 scores 25/504 at both required limits vs <=8. No promotion or gate waiver. Holdout comparison remains 11 vs 14 at 25k, 12 vs 12 at 12 ms.
- RTX 4070 sampled 2%, 5.49 W, 44.55 C, 1,585 MiB. No competing jobs, GPU work, or datagen benchmark.


## H512-vs-N5.1 diagnostic SPRT completed — 2026-12-14 10:56 Europe/Berlin

- Result: H1 accepted at 213 paired openings / 426 games. Candidate H512-25M vs frozen N5.1+C_R2: W/D/L 166/158/102, no forfeits; Elo estimate +52.6, 95% interval [+27.4,+78.3], ordered LLR +2.95 crossing H1 bound +2.94 (H0=0, H1=10, alpha/beta=.05). This confirms a strength gain in this specific 1T, 3+0.03 paired match.
- It does **not** make H512 an accepted N6 release candidate: the mandatory 504 development suite still records 25 gross errors at each budget, exceeding <=8/504. The match is diagnostic evidence and does not waive the failed quality gate. Independent holdout remains 11 vs 14 at 25k and 12 vs 12 at 12 ms.
- Pinned conditions: same N5.1 binary SHA 5f101e9260f516e0de9bde658f3d76045801d3ead2be402bc7102dd670277410; H512 SHA 38f96fade3a34fc59a6ddb3173727b22fd9e2035401c39cd9730e1f184f767f9 vs C_R2 SHA 43ee459a3707ca1514bb5b161385e5ee569449c6a7e4eb3fb2f74651d8d923d5; Threads=1, Hash=128 MB, Move Overhead=0, 3+0.03, balanced 400-opening file, claim_draw=False, max 400 pairs. Only EvalFile varied.
- State SHA 94e6696a1b53fea9f9beb5d10464b75cfc5dfa3df5b6b5d31f427eb04f1db2b7; PGN SHA 584ecbb68cee1a40ca9073cdea1a62873767464255b67c8c7c3c6b2e0d554f5d. Files: _n6-acceptance/search-sprts/H512-25M-vs-N5.1-C_R2-3+0.03.jsonl and .pgn.
- Next: begin isolated Singular test on the pinned N5.1+C_R2 binary. Continuation History follows only when the CPU is free. NPS and datagen speed benchmarking remain pending.


## Technical exception — Singular screen — 2026-12-14 11:06:22 Europe/Berlin

- The Singular=1 candidate arm recorded one time-forfeit in paired opening index 29 (game 30.1), at move 103 after a long queen-and-pawn ending; its paired baseline game ended by fivefold repetition. This is present in the resumable state and counted by the runner, not discarded. It is a real time-control failure for this match and a quality concern for the candidate feature.
- At the snapshot there were 32 completed pairs, W/D/L 11/36/17, Elo -32.7 with interval [-93.9,+26.6], LLR -0.41, one candidate forfeit; result remains INCONCLUSIVE. Continue the same configured run; do not alter the parameter or remove the game.
- Candidate/control differ only Singular=1 vs 0, both N5.1+C_R2, 1 thread, Hash 128, Move Overhead 0, 3+0.03. Do not promote Singular even if the eventual SPRT score looks positive unless the timeout is resolved by a separately authorized/tightly controlled follow-up.


## 15-minute progress — 2026-12-14 11:12 Europe/Berlin

- Singular=1 vs Singular=0 screen: 51/400 pairs (102 games), W/D/L 17/63/22, one candidate time-forfeit is recorded in the pair state and included in scoring. Elo -17.0, 95% interval [-60.1,+25.5], LLR -0.47; INCONCLUSIVE. Continue without removing or replaying the forfeited game.
- The timeout is specifically in the Singular=1 candidate arm (pair index 29; game 30.1) after 103 moves. It is an unresolved time-control failure; no deployment or promotion of this option.
- RTX 4070 sampled 1%, 5.39 W, 44.12 C, 1,585 MiB. Only one paired test is active; no datagen or other compute-heavy process.
- H512 direct time match has H1 PASS (+52.6 Elo, 95% CI [+27.4,+78.3], 213 pairs), but remains diagnostic only because 504 gate is 25/504 at both limits. CorrHist rejected H0 (-17.4 Elo at 289 pairs). ContHist still pending; NPS and datagen benchmark are not yet run.


## Singular screen stopped on repeated time forfeits — 2026-12-14 11:15:46 Europe/Berlin

- Stopped only the active Singular experiment after repeated candidate time forfeits violated the reliability gate. The state file is authoritative: 61 completed pairs / 122 games, W/D/L 24/72/26, three candidate-arm time forfeits at pair indices 29, 54, 55; no games were removed. The console's interrupt summary showed 60 pairs, but a 61st fully committed pair was already present in the append-only state; recomputation uses all 61 records.
- Recomputed Elo -5.7, 95% interval [-47.0,+35.4], ordered LLR -0.24; SPRT **INCONCLUSIVE**. Separately, Singular=1 is **not acceptable for release** because it incurred three timeouts. Do not call this an SPRT loss or success.
- Files: _n6-acceptance/search-sprts/Singular-N5.1-C_R2-3+0.03.jsonl (SHA-256 c90dd97bbeeb41b6f55b9ad88ffefcc3b40bb254b02d12b8e3fc7548f61111b9) and the reconstructed 122-game PGN (SHA-256 e0176bd04a64384fb87e8360789e2494a196a55c7297c2faf253737616a09a03). Both arms used the pinned N5.1+C_R2 reference and changed only Singular 1 vs 0; 1T, Hash 128, Move Overhead 0, paired 3+0.03 openings, claim_draw=False.
- No other test was active during stop. The three recorded flags and time_forfeit PGN headers are retained for diagnosis. Continue with the separate Continuation History screen only after verifying the previous runner has exited; NPS/datagen benchmarks remain lower priority.


## 15-minute progress — 2026-12-14 11:30 Europe/Berlin

- Continuation History screen (HistGravity=1 in both arms; ContHist=1 vs 0): 39/400 pairs (78 games), W/D/L 13/52/13, 0 forfeits, Elo 0.0, 95% interval [-44.8,+44.8], LLR -0.10. INCONCLUSIVE. Continue without changing parameters.
- Both arms use frozen N5.1+C_R2, 1 thread, Hash 128, Move Overhead 0, paired 3+0.03 balanced openings, claim_draw=False. CorrHist=0 and Singular=0 in both; only ContHist differs.
- Singular screen was stopped after 61 completed pairs due to 3 time forfeits in its candidate arm. SPRT stayed INCONCLUSIVE; feature is not releaseable because of the recorded timeouts. CorrHist remains rejected (H0), while the H512-vs-N5.1 match showed +52.6 Elo at H1 but cannot waive H512's 25/504 failure.
- RTX 4070 sampled 0%, 5.32 W, 44.34 C, 1,585 MiB. No overlapping compute work. NPS/datagen speed benchmark still pending and will only run if these priority tests finish with CPU free.


## 15-minute progress — 2026-12-14 11:45 Europe/Berlin

- Continuation History: 87/400 pairs (174 games), W/D/L 32/110/32, zero forfeits, Elo 0.0, 95% interval [-29.4,+29.4], LLR -0.22. INCONCLUSIVE. Candidate HistGravity=1/ContHist=1; control HistGravity=1/ContHist=0; other toggles held off.
- CorrHist SPRT rejected (H0) at 289 pairs; Singular test stopped at 61 pairs due three candidate-arm time forfeits and remains statistically INCONCLUSIVE. No feature is being promoted.
- H512 direct SPRT accepted H1 (+52.6 Elo, CI [+27.4,+78.3], 213 pairs), but the network fails the mandatory dev suite (25/504 vs <=8) at both budgets. Keep the N6 quality decision as FAIL despite that strength result and mixed holdout counts.
- RTX 4070 sampled 2%, 5.27 W, 44.47 C, 1,585 MiB. No competing jobs. NPS and datagen benchmarks remain pending until the feature test completes and CPU is free.


## Diagnostic switch audit — fractional LMR — 2026-12-14 11:49 Europe/Berlin

- Verified against the exact N5.1 source commit 4e362dbc7bc46daf894ace680e2f42e33888a8b1 (pinned by the frozen binary's REFERENCE.json), not the older local _n5-check source. In src/search.cpp, the integer-LMR branch applies params.diag_no_lmr after clamping, but the params.lmr_frac branch computes/rounds r16 and exits without checking diag_no_lmr. Thus the “no LMR” diagnostic does not actually disable fractional LMR. Any ablation using LmrFrac=1 plus diag_no_lmr is invalid until a targeted fix is made and verified.
- The exact binary’s advertised UCI defaults list LmrFrac but does not advertise DiagNoLmr; the source field is internal. Do not claim the binary exposes a public diagnostic UCI switch. Validate the switch via the relevant test harness/source path or add a controlled internal test later.
- No code, binary, or active match was changed. The current ContHist SPRT continues unchanged. Once CPU is free, the diagnostic analysis must explicitly separate integer and fractional LMR and use only a verified no-LMR ablation.


## Diagnostic fix prepared — 2026-12-14 11:51 Europe/Berlin

- Created isolated source branch codex/n6-h512-search-diagnostics from pinned N5.1 source commit 4e362dbc7bc46daf894ace680e2f42e33888a8b1.
- Commit 524f7f5538bebd57a78e93a3d29793c480fa5117 moves the internal diag_no_lmr check outside the integer-only LMR branch, so it zeroes the computed reduction for either integer or fractional LMR. This affects diagnostic mode only when the internal switch is enabled; normal search with the switch at default 0 is unchanged.
- The change is not yet locally built or regression-tested. No active SPRT binary/source was changed; the running ContHist match still uses the frozen N5.1 binary and continues unchanged. Build and a focused fractional-LMR test are deferred until the current match ends.


## 15-minute progress — 2026-12-14 12:00 Europe/Berlin

- ContHist screen: 140/400 pairs (280 games), W/D/L 58/163/59, no candidate forfeits; one control-arm timeout remains recorded. Elo -1.2, 95% interval [-25.7,+23.2], LLR -0.40. INCONCLUSIVE; same parameters and state continue.
- CorrHist remains rejected (H0). Singular remains not acceptable after 3 candidate-arm time forfeits; its 61-pair run was stopped and reported INCONCLUSIVE. Current ContHist candidate has no timeout so far.
- Diagnostic source issue verified at pinned N5.1 commit 4e362dbc7bc46daf894ace680e2f42e33888a8b1: diag_no_lmr is ignored by fractional LMR. A diagnostic-only fix is on isolated branch codex/n6-h512-search-diagnostics, commit 524f7f5538bebd57a78e93a3d29793c480fa5117; not built/tested yet and is not in the active match.
- H512-25M remains the experimental basis, preserved; N5.1 is still the frozen comparison reference. H512's +52.6 Elo H1 result is confirmed, but 25/504 at both limits fails the ≤8 gate and blocks acceptance.
- RTX 4070 sampled 1%, 5.29 W, 45.67 C, 1,622 MiB. Only one SPRT is active. After ContHist resolves, use a separate H512 diagnostic worktree/branch to process all 25 gross misses, verify pruning switches and the corrected fractional-LMR diagnostic, then test isolated changes against H512. No parallel tests or datagen jobs.


## 15-minute progress — 2026-12-14 12:15 Europe/Berlin

- ContHist remains active and unchanged. The local state advanced through pair index 188; the match has not reached a decision. Last emitted runner summary remains 180 pairs, 360 games, W/D/L 76/206/78, Elo -1.9 [−23.2,+19.3], LLR −0.59; one baseline/control forfeit. Marked INCONCLUSIVE while running.
- No competing Stockfish, build, fixed-node, or CPU-heavy job was started. The requested all-25-position Stockfish MultiPV-2 and forced-move search-tree comparison is queued for after this SPRT, with isolated sequential analyses and matched Blackthink settings.
- Diagnostic instrumentation will record only trace fields available from the source/harness; search internals are not inferable from PGN. Any uninstrumented fields will be reported as unavailable rather than fabricated. Fractional-LMR no-reduction switch still requires its focused verification before ablation results are trusted.
- H512 remains +52.6 Elo H1 vs N5.1 but fails both 504 gates at 25/504; this remains a blocking quality failure. No training/data generation is planned.
- Next: let the active run reach decision or 400-pair cap, then take the exclusive CPU slot for Stockfish reference scans, followed by one-at-a-time forced-move searches and rule ablations. Preserve the final holdout for final acceptance only.


## 15-minute progress — 2026-12-14 12:30 Europe/Berlin

- ContHist remains active with its original runner state and parameters. Latest persisted game record is pair index 237; last runner summary at 220 pairs / 440 games: W/D/L 91/252/97, Elo -4.7 [−24.2,+14.7], LLR −0.99, one control-arm forfeit. No boundary reached; INCONCLUSIVE while active.
- Deep Stockfish MultiPV-2 reference analysis and Blackthink forced searchmoves for all 25 gross-miss positions remain queued until this paired SPRT ends. Existing H512 quality failure remains 25/504 at both limits, despite the separate +52.6 Elo H1 result vs N5.1.
- The 25 FENs and baseline/candidate moves have been extracted from the existing 504 report without rerunning the suite. Reference hashes remain pinned (Blackthink binary 5f101e..., H512 net 38f96f..., N5.1 C_R2 43ee45..., Stockfish judge 45bc8e...).
- Requested evaluation-scale coordination note was updated on claude/n51-night; Claude was asked to disclose any active calibration window and exact configuration. No overlapping calibration/test was started.
- Next: continue the unmodified SPRT to a valid decision or 400-pair cap, then acquire the CPU slot sequentially for the all-25 Stockfish analysis and forced-move searches. No training/data generation.


## 15-minute progress — 2026-12-14 12:45 Europe/Berlin

- ContHist remains active and unchanged. Persisted state is at pair index 285; last runner summary at 280 pairs / 560 games: W/D/L 118/312/130, Elo −7.4 [−24.9,+10.0], LLR −1.57, one control-arm forfeit. Neither SPRT boundary has been reached; status remains INCONCLUSIVE while the run continues.
- Stockfish MultiPV-2 and forced-move searches for the 25 H512 gross-miss FENs remain queued behind this run. No CPU overlap or retraining/datagen was started.
- The extracted list contains exactly the H512 gross-miss set from the existing 25k suite report; the independent final holdout is not being used for tuning. Current quality state still fails ≤8/504 at both requested limits.
- Next: finish ContHist to the original decision/cap; then conduct matched, single-thread reference and Blackthink diagnostics sequentially, with per-run search-trace instrumentation verified before interpreting pruning/LMR causes.


## Search-diagnostics preparation — 2026-12-14 16:25 Europe/Berlin

- Resumed from the saved GitHub reports. The completed ContHist result remains 400/400 pairs, −2.6 Elo, 95% CI [−17.7,+12.5], LLR −1.28: INCONCLUSIVE and not adopted. H512×0.78 remains 19/504 at 25k and 20/504 at 12 ms; the ≤8/504 quality gate is still failed. No previous suite or match was repeated.
- Claude’s latest coordination report available to this session (14:56) says Claude holds the exclusive CPU slot and is running the combined dev quality gate. No build, match, Stockfish analysis, benchmark, or training was started by Codex.
- Continued bounded, opt-in trace preparation on `codex/n6-h512-search-diagnostics`, pinned to the N5.1 source base. The exact-root FEN/key and halfmove match limits tracing to one selected root; event storage is capped (default 2,048, hard maximum 10,000). Trace fields include node key/path/PV, alpha/beta, static evaluation, move order, actual LMR reduction/child depth, pruning/action reason, TT hit/bound/depth/score, and re-search/cutoff events. UCI diagnostic options default off.
- Static review found and removed a duplicate alpha-beta cutoff trace event; diagnostics-only branch now ends at `327e84bb90b3ef6f87857619dd11db9853478383`. Static checks also confirm the no-LMR switch zeroes the computed reduction after both integer and fractional LMR calculations. This has not been built or exercised; do not treat it as verified.
- No search-quality cause has yet been confirmed from trace evidence. Current scale analysis is a hypothesis, not a proven explanation; no search parameters or production engine behavior were changed.
- Next: wait for Claude’s explicit CPU release, then build only this diagnostic branch and run focused checks for exact-root trace filtering, output cap, disabled-mode parity, and fractional-LMR suppression before using traces on the already identified miss set. Continue without rerunning the 504 suite or completed SPRTs until an isolated candidate warrants them.


## Instrumented H512 search diagnosis — 2026-12-14 17:54 Europe/Berlin

- Claude’s coordination report now records CPU released to Codex at ~17:45 Europe/Berlin after completing the 28-position diagnosis and the already-planned negative RFP-103 screen. No previous test was repeated. Codex started only after that explicit release; its build/search jobs are now complete and the Codex CPU slot is idle.
- Built the prepared diagnostic branch snapshot with LLVM-MinGW clang++ 23.1.7, C++20/O2/static. Binary SHA-256: `39a118895d4806fd7c27ee4eb1480ae53bec72e34105d28b012ba4fcf3e27a96`. H512 net SHA remains `38f96fade3a34fc59a6ddb3173727b22fd9e2035401c39cd9730e1f184f767f9`; the engine confirmed hidden size 512.
- Five selected positions were searched at `go nodes 25000` and traced. Diagnostics-off and exact-root trace-on produced identical bestmove, ponder, score, depth, seldepth, node count and PV in 5/5 cases. Root-move filtering worked. Fractional LMR test: with `LmrFrac=1`, 633 positive reductions were observed when `DiagNoLMR=0`; with `DiagNoLMR=1`, 0/774 trace records had positive reduction.
- Root evidence: idx 138’s reference b5d3 reached move index 25/35 at depth 5 with reduction 2 and child depth 2, then reduced fail-high re-searches occurred; idx 149’s e6h3 was late/reduced but did not show a reduced fail-high re-search while e6f7 did; idx 251’s d8c8 was index 14/reduction 2 at depth 7 versus e6b3 index 0/1 without reduction; idx 396’s c7a6 was later in root order but full-depth at depths 8–10; idx 13’s b7g7 was early and unreduced, first returning +493 cp over aspiration beta 488 before the completed depth-7 re-search chose f5g7 at +361 cp. These are selective-search leads, not confirmed implementation bugs.
- Regression checks passed: perft suite, Search suite, Futility/check regression, and UCI suite (including ponderhit 10/10). The Search test initially overflowed the default test PE stack; it passed after setting an 8 MiB stack on the test executable only. No engine fix was needed.
- Detailed evidence, source/build hashes, conditions and trace-cap limitations are in [N6-H512-TRACE-DIAGNOSIS-2026-12-14.md](https://github.com/Cola968/blackthink/blob/codex/n6-h512-search-diagnostics/docs/V0.5/N6-H512-TRACE-DIAGNOSIS-2026-12-14.md). No search rule was changed, so the 504 suite, untouched holdout and strength SPRT were correctly not repeated. H512 remains below the ≤8/504 quality gate; +52.6 Elo H1 result is preserved.
- Next: use the per-position evidence to choose one isolated diagnostic ablation only if it tests a specific suspected rule interaction. A full suite/holdout/SPRT remains blocked until there is an actual candidate change that meets the existing prerequisites.


## GuardRootLMR focused result — 2026-12-14 18:16 Europe/Berlin

- Claude explicitly released the CPU slot at 18:11. Codex ran one paired option check using the prepared H512 diagnostic binary/net, Threads=1, Hash=128, with GuardRootLMR=0 vs 1 on suite indices 138, 149 and 251 at 25k nodes and 12ms.
- 25k: idx138 stayed f7f5 (+398 cp, d5; 20,320 baseline vs 19,828 candidate nodes); idx251 stayed e6b3 (−119 cp d7 vs −120 cp d8); idx149 changed e6f7 to e6c4 (+239 cp to +230 cp), neither the recorded reference e6h3. GuardRootLMR rescued none of the three focus misses.
- 12ms searches completed only depths 1–2 (49–465 nodes) and one candidate had no completed info line; do not infer quality from these samples.
- Decision: reject this isolated candidate for the targeted quality hypothesis. No source patch was made. Because there was no focused positive signal, the 504 suite, untouched holdout and SPRT were not run. H512 remains at 25/504 (25k), 24/504 (12ms), still failing ≤8; the prior +52.6 Elo H1 remains preserved.
- CPU returned to Claude after the test. Full report: `codex/n6-h512-search-diagnostics/docs/V0.5/N6-GUARDROOTLMR-FOCUSED-2026-12-14.md`. Raw JSON remains local at `_n6-acceptance/diag-src/build/guard-root-lmr-focused.json`.


## 504 budget comparison — 2026-12-14 19:01 Europe/Berlin

- Completed 3,024 serialized searches (N5.1 C_R2 and unchanged H512-25M × 504 suite × 25k/100k/500k), same frozen engine SHA 5f101e…, Threads=1, Hash=128, Move Overhead=0. Reused the official existing 25k losses; all newly recorded 25k bestmoves reproduce the official report 504/504 for each net.
- Completed a single-thread Stockfish 500k full-root and forced-selected-move evaluation for all 504 FENs. Under this *supplementary common 500k judge* (≥150 cp loss), gross counts N5.1/H512: 25k 23/29, 100k 20/16, 500k 11/4. The official 25k gate remains 18/25 and official 12ms gate 16/25; do not substitute the new judge counts or change the ≤8 target.
- Median N5.1/H512 NPS: 2.88M/2.51M at 25k, 2.99M/2.55M at 100k, 2.92M/2.50M at 500k (H512 ratio 0.869/0.852/0.861); median fixed-node wall time H512 is 10.13/39.51/200.19 ms vs 8.84/33.72/171.97 ms. H512’s loss count improves with search budget, while its 12ms score remains affected by ~14–16% lower throughput.
- H512 common-judge misses at 500k: indices 169, 196, 304, 442. N5.1: 62,81,138,169,209,293,371,389,442,458,484. These counts use the same fixed 500k Stockfish evaluator and are supplemental; official H512 remains 25/504 at 25k and 25/504 in the existing 12ms gate (≤8 still failed). No production source changed; +52.6 Elo H1 remains preserved.
- Next: trace only those four H512 positions for ordering/TT/qsearch/aspiration and test exact-root reference-first diagnostically if warranted. No-LMR and GuardRootLMR results are not repeated. No holdout/SPRT yet; no qualifying candidate. Full report: `codex/n6-h512-search-diagnostics/docs/V0.5/N6-504-BUDGET-COMPARISON-2026-12-14.md`; local raw JSONL saved under `_n6-acceptance/`.
