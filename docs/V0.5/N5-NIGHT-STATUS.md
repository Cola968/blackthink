# N5 night status

Updated: 2026-12-13 09:23 MEZ  
Branch: `codex/n5-acceptance-w39`; `main` untouched.

## Current decision and completed test

- A / WDL15 remains the selected N5 network. Candidate C_R2 had the best 504-position diagnostic score, but its direct paired time-SPRT versus A finished at the 500-pair cap without a decision; no new net has adequate game-strength evidence to replace A.
- Completed test: same bb33250 binary, one thread and 16 MB hash, C_R2 versus WDL15, paired colors/openings, `3+0.03`, `claim_draw=False`, H0 −10 Elo vs H1 0 Elo, α=β=0.05, 500 pairs / 1,000 games.
- Result: W/D/L 218/552/230; pentanomial [21,131,210,115,23]; Elo −4.2, 95% CI [−18.2,+9.8], LLR +0.16 (bounds −2.94,+2.94), zero forfeits. **INCONCLUSIVE.** Keep A.
- The durable state was checked after completion: 500 lines, 500 unique pair indices, zero duplicates. The daemon restart briefly produced two duplicate indices during a duplicate resume; the duplicate runner was stopped, its two redundant rows were dropped by the harness loader, and the original results were resumed. The final state is clean.
- No training/datagen or other CPU-heavy work is active. TM07 is a default-off source patch, unbuilt. Do not start its build until the confirmed test is fully ended (it is ended now).

## 504-position diagnostic screen

| Net | Gross misses at 25k / 12 ms | Within 50 cp at 25k / 12 ms | Median NPS at 25k / 12 ms |
|---|---:|---:|---:|
| A / WDL15 | 19 / 16 | 438 / 445 | 3.409M / 3.380M |
| B | 21 / 18 | 429 / 437 | 2.959M / 3.131M |
| C | 18 / 18 | 439 / 436 | 2.930M / 3.129M |
| C_R2 | **15 / 11** | **441 / 445** | 2.966M / 3.075M |

C_R2 leads this diagnostic suite, but the result is not an Elo estimate. A complete independently evaluated 515-position holdout suite was not found. Historical blunder positions remain diagnostics, not standalone net-selection gates.

## Selected artifacts and UCI check

- Search binary bb33250: `_n5-check/build/n5/n5.exe`, SHA-256 `694076e667baa2789d6d9b23a6947d1bd777a626183d79d8e7ca419e105af09e`.
- Selected network A/WDL15: `_n5-check/build/n5/recovery/N5-WDL15-TB-offline/wdl-15.bnn`, SHA-256 `62d46835cd935d89960fbf58a2490d967483f38a3ad76f0128b1fbb92ec0ea19`.
- Syzygy-enabled engine: `_n5-check/build/n5/recovery/N5-WDL15-TB-offline/blackthink.exe`, SHA-256 `6f8896a2e91d2990db3543f39e27ec35cec9d72b52e5d6f0173c961bc75aabd9`; external tables at `..\\syzygy-345`.
- Fresh UCI handshake confirmed `EvalFile loaded: hidden 256`, `SyzygyPath loaded`, and `readyok` with Threads=1, Hash=16, OwnBook=false, Syzygy50MoveRule=true. The adapter is an experimental root-only probe; do not describe it as a complete in-search Syzygy implementation.
- A/WDL15 remains selected; no candidate package, tag, or deployment is activated.

## Resources and next work

- Six-second process deltas after the SPRT: no `n5` engines or other heavy test workers; only unrelated low activity. GPU: 0%, 1,565 MiB, 42.23°C, 4.47/200 W. CPU total counter remains inaccessible, so no whole-system percentage is claimed.
- TM07 default-off candidate was built and its focused gates passed (details below). Its clock-SPRT is paused: two external `bt-n51-night3` processes (PIDs 9076, 21188) remained CPU-active. I stopped my own run after two paired games; those four games are marked contended and excluded. Do not interrupt the external processes. Resume a fresh, clean-state SPRT only after they exit. No NNUE training, production datagen, release tag, or Lichess deployment.
- Full paths, candidate provenance, TM07 patch notes and test artifacts are in `docs/N5_NIGHT_HANDOFF.md` and the local `_n5-check/build/n5/recovery/` tree.


## TM07 candidate update — 02:08 MEZ

- Patch and helper scripts are on `codex/n5-acceptance-w39`; source commits: `36c2e99`, `d842ae2`, `b8f584a`, `d44e7fc`, `9b05b63`; build/test scripts: `6e77435`, `2eda51a`.
- Candidate: `_n5-check/build/n5/tm07/candidate.exe`, SHA-256 `86c77d6b809927eb5f3a2b671afc85c9ba6badd366617988b8c31236d9b1abaa`; compiled by clang 23.1.7 for Zen 3/AVX2, static, LTO/PGO, 32 MiB stack reserve. Baseline bb33250 and WDL15 hashes are unchanged.
- Functional/build gates: perft, search, futility, UCI, and SEE passed; SEE differential 632 captures / 400 positions / 0 mismatches. UCI showed TM07 default 0 and EvalFile hidden 256 loaded. Fixed-node parity at 5,000 nodes was exact on/off: bestmove e2e4, +8 cp, depth 5, 4,303 nodes, identical PV. Short clock check finished in 0.0467 s with ~0.198 s soft budget and 100 ms allowance. This is a focused functional check, not a time-limit proof across controls.
- Time SPRT: planned H0 −10 / H1 0 Elo, α=β=.05, max 500 pairs, paired 3+0.03, one thread/16 MB, same bb33250 binary with WDL15 and only TM07 toggle. At start, 2 unknown-owner `bt-n51-night3` workers were consuming CPU; I stopped this run for fairness. Two preliminary pairs (four games) are preserved separately but CONTENDED/EXCLUDED; no Elo conclusion. Current 6 s CPU-time deltas: PID 9076 +2.97 s; PID 21188 +2.92 s. No candidate engine remains. Do not touch those external processes.
- Next: wait until external workers end naturally, then start a new SPRT using a fresh `*-clean` state/PGN/log. Do not resume or include the contended games. If unable to get a clean interval, leave TM07 unqualified and default off.
- Current confirmed network remains A/WDL15; C_R2 direct test remains INCONCLUSIVE. No release/deployment authorization has been exercised.


## 02:23 MEZ checkpoint

TM07 remains built and functionally gated as documented above, but the paired time-SPRT is still **paused before a clean measurement**. A new six-second sample showed PID 9076 (+2.77 CPU s) and PID 21188 (+3.16 CPU s), both `bt-n51-night3`. Their ownership is unknown, so I have not interrupted them. The two preliminary pairs remain excluded. No own search/game/test process is active. The clean SPRT starts only after these workers end and a low-load sample confirms the host is available.


## 02:38 MEZ checkpoint

TM07 code/build/functional gates unchanged and successful; no clean time-SPRT result exists. A 6-second sample still showed PID 9076 (+3.08 CPU s) and PID 21188 (+2.88 CPU s), both external `bt-n51-night3`. Candidate/fastchess process check is empty. Preserve the two contended preliminary pairs as excluded; the new clean SPRT remains unstarted. No GuardKingPressure implementation is available in this branch or found by the repository search. Continue waiting without touching external processes.


## 02:53 MEZ checkpoint

TM07 remains functionally qualified only; no uncontended game result. Fresh six-second CPU sample: PID 9076 (+2.73 CPU s), PID 21188 (+3.16 CPU s), both external `bt-n51-night3`. GPU: 0%, 1,565 MiB, 42.64°C, 4.45/200 W. Windows total CPU counter remains unavailable. No own engine/test process is running. Clean time-SPRT is waiting for these external workers to finish.


## 03:08 MEZ checkpoint

TM07 remains functionally checked but its clock-SPRT has not started cleanly. The external `bt-n51-night3` workers are still active: PID 9076 (+3.06 CPU s/6 s), PID 21188 (+2.83 CPU s/6 s). GPU snapshot: 0%, 1,568 MiB, 42.74°C, 4.52/200 W. Total CPU counter unavailable. No own engine/test process is running. Clean SPRT waits; no live activation or release action.


## 03:23 MEZ checkpoint

TM07 code/build/functional gates unchanged; game-strength test still not started on clean resources. Latest sample: external `bt-n51-night3` PID 9076 (+2.88 CPU s/6 s), PID 21188 (+3.06 CPU s/6 s). GPU: 0%, 1,568 MiB, 42.37°C, 4.41/200 W. Total CPU counter unavailable. No own engine/test process active; do not interrupt the external jobs.


## 03:38 MEZ checkpoint

TM07 remains built and functional gates remain green; there is still no clean game-strength result. External `bt-n51-night3` PID 9076 (+3.25 CPU s/6 s) and PID 21188 (+2.70 CPU s/6 s) remain active. GPU: 0%, 1,568 MiB, 42.18°C, 4.45/200 W. Total CPU counter unavailable. No own test or game process active. Wait for external queue completion before a new-state time-SPRT.


## 03:53 MEZ checkpoint

TM07 remains functionally tested and default-off; no uncontended time-SPRT result. Fresh sample: external `bt-n51-night3` PID 9076 (+2.97 CPU s/6 s), PID 21188 (+2.92 CPU s/6 s). GPU: 0%, 1,566 MiB, 42.16°C, 4.57/200 W. Total CPU counter unavailable. No own engine/test process active. Do not start the clock-SPRT until these external workers finish.


## 04:08 MEZ checkpoint

TM07 remains functionally qualified only; no clean clock-SPRT has run. Latest six-second CPU sample: external `bt-n51-night3` PID 9076 (+2.94 CPU s), PID 21188 (+3.02 CPU s). GPU: 0%, 1,567 MiB, 42.21°C, 4.43/200 W. Total CPU counter unavailable. No own engine/test process active; continue to wait for external work to finish.


## 04:23 MEZ checkpoint

TM07 remains functionally qualified only; no clean clock-SPRT. External `bt-n51-night3` PID 9076 (+2.81 CPU s/6 s) and PID 21188 (+3.11 CPU s/6 s) remain active. GPU snapshot: 0%, 1,588 MiB, 43.59°C, 28.84/200 W (power draw rose while utilization reported 0; no GPU task from this session). Total CPU counter unavailable. No own engine/test process active.


## 04:38 MEZ checkpoint

The former external PIDs 9076/21188 exited or were replaced; fresh `bt-n51-night3` PIDs 164 and 4292 started around 04:32 MEZ and remain active (six-second deltas about +3.03/+2.83 CPU s). This indicates external work continued/restarted; no SPRT may overlap. GPU: 0%, 1,566 MiB, 42.82°C, 4.55/200 W. No own engine/test process active. Keep waiting.


## 04:53 MEZ checkpoint

TM07 is still functional-only, time-SPRT not started cleanly. External `bt-n51-night3` PID 164 (+3.03 CPU s/6 s) and PID 4292 (+2.89 CPU s/6 s) remain active. GPU: 0%, 1,568 MiB, 42.71°C, 4.49/200 W. Total CPU counter unavailable. No own engine/test process active; do not interrupt external work.


## 05:23 MEZ checkpoint

TM07 remains built and functional gates remain green; no uncontended clock-SPRT yet. External `bt-n51-night3` PID 164 (+3.19 CPU s/6 s) and PID 4292 (+2.78 CPU s/6 s) still active. GPU: 1%, 1,566 MiB, 42.34°C, 4.61/200 W. Total CPU counter unavailable. No own engine/test process active. Await actual external-queue completion.


## 05:53 MEZ checkpoint

TM07 remains functionally tested only; the clean clock-SPRT has not started. External `bt-n51-night3` PID 164 (+2.72 CPU s/6 s) and PID 4292 (+3.25 CPU s/6 s) are active. GPU: 0%, 1,566 MiB, 42.21°C, 4.52/200 W. Total CPU counter unavailable. No own engine/test process active.


## 06:08 MEZ checkpoint

TM07 is still only functionally qualified; no clean clock-SPRT result. Another automatic PID rotation occurred: current `bt-n51-night3` PIDs 17096 (+2.91 CPU s/6 s) and 18948 (+2.97 CPU s/6 s) are active. GPU: 0%, 1,566 MiB, 42.18°C, 4.54/200 W. Total CPU counter unavailable. No own engine/test process active.


## 06:23 MEZ checkpoint

TM07 is still functionally checked only; clean game-strength test is pending. External `bt-n51-night3` PID 17096 (+2.81 CPU s/6 s) and PID 18948 (+3.14 CPU s/6 s) remain active. GPU: 1%, 1,566 MiB, 42.26°C, 4.84/200 W. Total CPU counter unavailable. No own engine/test process active.


## 07:38 MEZ checkpoint

TM07 remains functional-only, with clock-SPRT waiting on external CPU. Current `bt-n51-night3` PIDs 17096 (+3.00 CPU s/6 s) and 18948 (+2.88 CPU s/6 s) are active. GPU: 0%, 1,566 MiB, 42.23°C, 4.53/200 W. Total CPU counter unavailable. No own engine/test process active; no other experiment running.


## 07:53 MEZ checkpoint

TM07 remains functionally checked only; clean game-strength test is blocked. External `bt-n51-night3` PID 17096 (+3.02 CPU s/6 s) and PID 18948 (+2.89 CPU s/6 s) remain active. GPU: 0%, 1,566 MiB, 42.32°C, 4.57/200 W. Total CPU counter unavailable. No own engine/test process active.


## 08:23 MEZ checkpoint

TM07 remains functionally checked only; its clean clock-SPRT has not run. External `bt-n51-night3` PID 17096 (+2.91 CPU s/6 s) and PID 18948 (+3.03 CPU s/6 s) remain active. GPU: 0%, 1,569 MiB, 42.23°C, 4.62/200 W. Total CPU counter unavailable. No own engine/test process active; continue to wait for queue completion.


## 08:38 MEZ checkpoint

TM07 remains functional-only; no clean clock-SPRT. Current external `bt-n51-night3` PIDs 6068 (+3.08 CPU s/6 s) and 30152 (+2.84 CPU s/6 s) remain active. GPU: 0%, 1,569 MiB, 41.81°C, 4.55/200 W. Total CPU counter unavailable. No own engine/test process active. With under two hours left, begin no test unless the external queue clears promptly enough for a meaningful paired run.


## 08:53 MEZ checkpoint

TM07 remains functionally checked only; no clean clock-SPRT. External `bt-n51-night3` PID 6068 (+2.89 CPU s/6 s) and PID 30152 (+2.95 CPU s/6 s) remain active. GPU: 0%, 1,567 MiB, 40.59°C, 4.57/200 W. Total CPU counter unavailable. No own engine/test process active. With about 1h37 remaining, preserve time for finish documentation unless the external queue clears imminently.


## 09:23 MEZ checkpoint

TM07 remains functional-only; no clean clock-SPRT. External `bt-n51-night3` PID 6068 (+2.94 CPU s/6 s) and PID 30152 (+2.95 CPU s/6 s) still active. GPU: 0%, 1,312 MiB, 41.09°C, 4.45/200 W. Total CPU counter unavailable. No own engine/test process active. About 67 minutes remain; if the external queue does not clear promptly, final handoff will mark the time-SPRT NOT RUN due resource contention.


## 09:33 MEZ checkpoint

TM07 remains functionally checked only; its clean clock-SPRT has not run. The same external `bt-n51-night3` processes (PIDs 6068 and 30152) are still active; a fresh 6-second sample measured +2.83 and +3.12 CPU seconds. GPU snapshot: 0%, 1,311 MiB, 41.52°C, 4.52/200 W. The total Windows CPU counter remains unavailable. No Codex engine, fastchess, training, or datagen process is running. Preserve the two earlier contended pairs as excluded. With less than an hour remaining, do not overlap this external work; hand TM07 off as unqualified/default-off unless the workers finish immediately and leave time for a meaningful clean test.


## 09:47 MEZ checkpoint

TM07 clock-SPRT remains unstarted on clean resources. `bt-n51-night3` PIDs 6068 and 30152 are still active; at 09:45 they consumed +3.03/+2.83 CPU seconds in six seconds. GPU remains idle (0%, 1,311 MiB, 41.52°C, 4.46/200 W). No Codex engine/build/test/training process is running. The clean test is blocked by external CPU load; the previous two pairs remain excluded. No new strength claim or candidate selection.


## 10:02 MEZ checkpoint

External `bt-n51-night3` load ended, confirmed by two samples before test start; the system six-second profile showed only small unrelated activity. Started the clean TM07 paired clock-SPRT at 09:51:48 MEZ with fresh `*-clean` state/PGN/log files. Same frozen `n5.exe` and WDL15 on both arms; candidate has TM07=1 and baseline default 0; Threads=1, Hash=16, OwnBook=false, Move Overhead=0, `3+0.03`, one concurrent pair, 400 balanced openings, `claim_draw=False`, H0 −10/H1 0, α=β=.05, max 500 pairs/min30. At 10:01:46, 31 unique pairs were durably recorded and the runner remained active; no decision yet. Current state is ongoing, no Elo verdict yet. Two prior contended pairs remain in the separate non-clean files and excluded.


## 10:17 MEZ checkpoint

Clean TM07 vs bb33250 time-SPRT is running from the fresh `*-clean` state, no external `bt-n51-night3` load has reappeared, and six-second process deltas show only the two test engines at ~3 CPU seconds each. At 10:16:31, 80 unique paired results were durably saved. No statistical boundary has been reported; interim verdict is pending, not PASS. Parameters/artifacts are recorded in the 10:02 entry. The 504-net screen and C_R2-vs-A result are unchanged; A/WDL15 remains the strongest supported network. GPU at last sample was idle. No tag, deployment, main changes, training or datagen.


## Final overnight checkpoint — 2026-12-13 10:27 MEZ

The clean TM07 vs bb33250 clock-SPRT was stopped before the 10:30 work-window end, after 111 complete durable pairs (222 games), without reaching either SPRT boundary or the configured 500-pair cap. Final replay from the saved state: W/D/L 57/117/48; pentanomial [4,24,51,23,9]; Elo +14.1, 95% CI [−16.3,+44.7]; LLR +0.79 (bounds −2.94,+2.94); forfeits 0/0; **INCONCLUSIVE**. The four games from the earlier contended attempt are excluded. This is not evidence to enable TM07; leave it default-off. State and regenerated PGN are saved under `_n5-check/build/n5/tm07/TM07-vs-bb33250-time-sprt-3s-clean.*`; summary is in the matching `*-summary.log`. No N5 candidate supersedes A/WDL15, and no new Elo or CCRL claim is made. The clean test engines have exited. GPU last read was 0%, ~1.3 GiB, ~42°C, ~5 W/200 W; Windows total CPU counter was unavailable. Main, release tags and live deployment remain untouched.


## 10:44 MEZ update — resumed clean SPRT and Claude results

Per latest user instruction, the existing TM07 clean state was resumed at 10:40:17 from 111 durable pairs; same test binary, network, options, time control, concurrency, openings, SPRT bounds and original max-pairs=500. No old result was discarded. At 10:44:11, 124 pairs were durably recorded. No concurrent engine/SPRT family is active; current pair workers are the candidate and baseline only. GPU 0%, 1,202 MiB, 46.97°C, 6.55/200 W.

Read Claude's `claude/n51-night` report plus local `..\\n51-night-2026-12-12\\sprt` raw logs. Results: TM07 500 pairs, W/D/L 215/598/187, +9.7 Elo [-3.2,+22.7], LLR +0.93, INCONCLUSIVE; GuardKingPressure=2 H0 accepted at pair 274, W/D/L 73/337/138, −41.4 Elo [-60.3,−22.7], LLR −2.98, REJECT; ThreatOrdering 500 pairs, 208/612/180, +9.7 [-4.0,+23.5], LLR +0.83, INCONCLUSIVE; ThreatLMR timed out at 280 pairs, 111/352/97, +8.7 [-8.8,+26.2], LLR +0.43, PRELIMINARY/INCONCLUSIVE. GuardKingPressure=1, ThreatFutility, CorrHist, Singular, IIR and GuardRootLMR were skipped for time. No confirmed new search winner exists. The existing base features remain Lazy SMP/SEEPrune/HistGravity/Futility.

Diagnostic suite remains: WDL15 19/504 at 25k nodes and 16/504 at 12 ms; C_R2 15/504 at 25k and 11/504 at 12 ms. C_R2 vs A at 500 pairs was −4.2 Elo [-18.2,+9.8], LLR +0.16, INCONCLUSIVE. No independently scored 515-position holdout suite was found. Syzygy independent WDL/DTZ/50-move gate passed on 109 positions, while the historical tactical regression log still fails TroutBot at 1.5M, Ray-bot at both budgets, and COS8ys26-43. Syzygy remains root-probe experimental only. Do not mark the N5.1 package as release-qualified.


## 10:59 MEZ checkpoint — TM07 clean-SPRT resumed

The test remains active from the exact 111-pair checkpoint, with original parameters and original 500-pair limit. Durable state now has 170 unique pairs (59 new pairs since 10:40:17). Candidate/baseline are the only engine processes detected; no external `bt-n51-night3` or competing SPRT process. GPU last read 2%, 1,162 MiB, 47.66°C, 6.99/200 W. At the observed pace, 330 remaining pairs imply roughly 100 minutes, unless an SPRT boundary is reached earlier.

Claude's completed queue results remain: TM07 and ThreatOrdering inconclusive at 500 pairs; GuardKingPressure=2 rejected at −41.4 Elo; ThreatLMR preliminary/inconclusive at 280 pairs; remaining queued candidates skipped. Thus no new individual search patch is independently confirmed. Following the latest instruction, after TM07 resolves I will prepare the combined experimental candidate with eligible TM07, ThreatOrdering, ThreatLMR, and the checked root-only Syzygy adapter, then run diagnostics and one overall strength test; GuardKingPressure stays off, CorrHist/Singular/IIR deferred. Existing independent Syzygy gate passed 109 positions, but the historical tactical regression still has three failures. No independently scored 515-position holdout is present in the discovered test data; this remains a release gate. No release approval or deployment.


## 11:14 MEZ checkpoint — TM07 resume continues

The Clean-SPRT still uses the original 111-pair checkpoint and exact parameters; current durable count is 218/500. No decision has been reported. Candidate and baseline are the only chess engines running. A separate `RobloxPlayerBeta` process is active and consumed +9.69 CPU seconds in a 6-second sample at 11:12:57; it is untouched and documented as potential background load. GPU last sampled at 5%, 1,218 MiB, 48.46°C, 7.83/200 W. At the recent pace (~3 pairs/min), about 94 minutes remain to the 500-pair limit, barring an earlier boundary.

When the SPRT completes, follow the newest scope: build one separate experimental combined candidate using eligible TM07, ThreatOrdering and ThreatLMR plus root-only Syzygy; GuardKingPressure off; CorrHist/Singular/IIR deferred. Reuse valid diagnostics, run the 504 positions at both 25k nodes and 12 ms for WDL15/C_R2, and use only a truly independent holdout if found. Then perform one direct overall SPRT vs bb33250+WDL15 and one required regression pass. Release gates remain blocked by existing tactical failures and the missing scored independent holdout.


## 11:27 MEZ checkpoint — unchanged TM07 Clean-SPRT

Resumed state is at 259/500 durable pairs; same test configuration and all original 111 pairs retained. Latest printed checkpoint (pair 240): W/D/L 112/270/98, pentanomial [9,50,112,56,13], +10.1 Elo, 95% CI [−9.6,+29.9], LLR +1.49 (bounds ±2.94), forfeits candidate/baseline 2/0. No decision. Both candidate time-forfeits remain in the test. The Roblox CPU burst was no longer present in the last process sample; no other chess test is running. Continue without altering the test.

After the boundary/cap, follow N5.1 plan: experimental package with eligible TM07, ThreatOrdering, ThreatLMR, and tested Syzygy root-only; GuardKingPressure off; Correction History/Singular/IIR deferred. Reuse 504 suite data if settings apply, compare WDL15/C_R2 at 25k and 12 ms in the actual combined binary, locate a genuine independent holdout or report that gate as blocked, then one overall SPRT against bb33250+WDL15 and one regression pass. Frozen reference and no-deploy constraint remain.


## 11:42 MEZ checkpoint — TM07 resume at 307/500

The same clean test remains active and unchanged; 307 unique paired records are durable. At the 300-pair report: W/D/L 133/342/125, penta [11,65,144,65,15], Elo +4.6, 95% CI [−12.7,+22.0], LLR +1.23 (bounds ±2.94), candidate/baseline forfeits 2/0. No SPRT decision. The two time forfeits remain counted. No other chess-engine test was found; `RobloxPlayerBeta` was not present in the last sample. Continue to 500 or an SPRT boundary. The combined N5.1 candidate remains unbuilt until this completes.


## 12:00 MEZ checkpoint — unchanged TM07 Clean-SPRT

The original clean run continues with the same state and parameters. Latest durable JSONL record is idx 369 (370 paired records present including the original 111); the printed statistical checkpoint remains 360 pairs: W/D/L 153/416/151, pentanomial [14,82,168,80,16], Elo +1.0, 95% CI [−14.9,+16.9], LLR +0.91, candidate/baseline forfeits 2/0. No boundary decision. State file last write was 12:00:39 MEZ. Individual games are long, so current throughput is below the earlier rough estimate. Continue to the original 500-pair cap or valid SPRT decision; no other chess tests are running.


## 12:14 MEZ checkpoint — unchanged TM07 Clean-SPRT

The original resumed TM07 run remains active, with no parameter changes and no competing chess tests. Latest durable JSONL record idx 411 (412 paired records including index 0); latest printed checkpoint at 400 pairs: W/D/L 168/460/172, penta [16,94,185,88,17], Elo −1.7, 95% CI [−16.8,+13.4], LLR +0.55 (bounds ±2.94), forfeits candidate/baseline 2/0. No SPRT decision; 88 pairs remain to the 500-pair cap. Current game lengths make precise ETA unreliable.


## 12:30 MEZ checkpoint — unchanged TM07 Clean-SPRT

The resumed clean SPRT remains active with the original test settings and accumulated results. Latest durable JSONL record idx 465; latest printed checkpoint at 460 pairs / 920 games: W/D/L 190/536/194, penta [16,113,209,103,19], Elo −1.5, 95% CI [−15.5,+12.5], LLR +0.69 (bounds ±2.94), forfeits candidate/baseline 2/0. No SPRT decision; 40 pairs remain to the fixed 500-pair limit. No competing chess workload is running.


## 12:41 MEZ — TM07 SPRT complete

The resumed clean TM07 SPRT completed its original 500-pair limit, preserving the original 111 pairs and all resumed pairs. Final: 1000 games; W/D/L 208/581/211; pentanomial [17,122,229,111,21]; Elo −1.0, 95% CI [−14.4,+12.3]; LLR +0.85 with bounds ±2.94; candidate/baseline time forfeits 2/0. Verdict INCONCLUSIVE. Durable state has 500 records (idx 0–499); PGN written at completion. This is not a confirmed winner or a non-inferiority result. Proceeding with one isolated experimental combined candidate and the specified diagnostic/acceptance gates; release remains blocked by previously documented tactical failures and absent scored independent holdout.


## 12:52 MEZ — isolated N5.1 combo diagnostics

Built a separate static Zen-3/AVX2/LTO/PGO candidate from bt-n51 commit 4e362dbc7bc46daf894ace680e2f42e33888a8b1 plus the already tested Fathom root-only Syzygy adapter. Binary SHA-256: 5f101e9260f516e0de9bde658f3d76045801d3ead2be402bc7102dd670277410. WDL15 SHA-256 remains 62d46835cd935d89960fbf58a2490d967483f38a3ad76f0128b1fbb92ec0ea19. UCI EvalFile and Syzygy confirmations passed; 4-piece root probe returned g1g7, tbhits=1. Experimental options enabled for acceptance: TM07=1, ThreatOrdering=1, ThreatLMR=1; GuardKingPressure/CorrHist/Singular/IIR remain off.

504-suite candidate against cached oracle (same build/net/options; fixed move overhead zero): WDL15 18/504 gross at 25k and 17/504 at 12ms; C_R2 15/504 at 25k and 16/504 at 12ms. Compared with prior N5 WDL15 19/504 and 16/504, and N4b 23/504 and 20/504. C_R2 is the best diagnostic network, but the <=11 target is not met. The initial 12ms run with the engine default 30ms Move Overhead produced only ~2.4 average depth; it is retained as invalid configuration and was replaced by the correct overhead=0 run. No PV-less searches occurred in the corrected 12ms run. No independently scored holdout suite exists in this worktree; that gate remains blocked. Next: one C_R2 combined-candidate time SPRT against frozen bb33250+WDL15 (H0 −10, H1 0, same 3+0.03 conditions, 500-pair cap, claim_draw=False); no release/deploy without owner approval.


## 13:05 MEZ checkpoint — combined C_R2 SPRT

The single combined-candidate SPRT is active and unchanged: candidate N5.1 combo + C_R2 versus frozen bb33250 + WDL15, 3+0.03, concurrency 1, claim_draw=False, H0 −10/H1 0, 500-pair cap, balanced 400-opening set. At 40 pairs / 80 games: W/D/L 18/45/17, Elo +4.3, 95% CI [−49.1,+58.0], LLR +0.13 (bounds ±2.94), forfeits 0/0. Durable state file has 41 records, idx 0–40. No SPRT decision.


## 13:16 MEZ checkpoint — combined C_R2 SPRT

The single combined-candidate SPRT remains active and unchanged: N5.1 combo + C_R2 vs frozen bb33250 + WDL15, 3+0.03, concurrency 1, claim_draw=False, H0 −10/H1 0, cap 500, balanced 400-opening set. At 80 pairs /160 games: W/D/L 36/92/32, pentanomial [3,21,31,19,6], Elo +8.7, 95% CI [−28.4,+46.0], LLR +0.38 (bounds ±2.94), forfeits 0/0. Durable state has 77 records (idx 0–76) as of 13:15:52 MEZ. No decision.


## 13:29 MEZ checkpoint — combined C_R2 SPRT

The single combined-candidate SPRT continues unchanged: N5.1 combo + C_R2 vs frozen bb33250 + WDL15, 3+0.03, concurrency 1, claim_draw=False, H0 −10/H1 0, cap 500, balanced 400-opening set. At 120 pairs /240 games: W/D/L 50/144/46, penta [3,28,57,26,6], Elo +5.8, 95% CI [−21.1,+32.8], LLR +0.57 (bounds ±2.94), forfeits 0/0. Durable state has 119 records at idx 118 at last check; test remains undecided.


## 13:35 MEZ checkpoint — combined C_R2 SPRT

The single combined-candidate SPRT continues unchanged: N5.1 combo + C_R2 vs frozen bb33250 + WDL15, 3+0.03, concurrency 1, claim_draw=False, H0 −10/H1 0, cap 500, balanced 400-opening set. At 140 pairs /280 games: W/D/L 62/162/56, penta [5,31,65,31,8], Elo +7.4, 95% CI [−18.5,+33.5], LLR +0.71 (bounds ±2.94), forfeits 0/0. Durable state has 139 records, idx 138 at last check. No decision.


## 13:40 MEZ checkpoint — combined C_R2 SPRT

The single combined-candidate SPRT continues unchanged: N5.1 combo + C_R2 vs frozen bb33250 + WDL15, 3+0.03, concurrency 1, claim_draw=False, H0 −10/H1 0, cap 500, balanced 400-opening set. At 160 pairs /320 games: W/D/L 77/183/60, penta [5,34,70,41,10], Elo +18.5, 95% CI [−6.1,+43.2], LLR +1.49 (bounds ±2.94), forfeits 0/0. Durable state has 160+ records, last check idx 158 before the latest pair; no SPRT boundary has been crossed.


## 13:52 MEZ checkpoint — combined C_R2 SPRT

The single combined-candidate SPRT is unchanged. At 200 pairs /400 games: W/D/L 96/227/77, penta [7,43,87,50,13], Elo +16.5, 95% CI [−5.8,+38.9], LLR +1.66 (bounds ±2.94), forfeits 0/0. Candidate remains statistically inconclusive; continue to the original 500-pair cap or a valid boundary.


## 14:06 MEZ — N5.1 live gate / N6 handoff

- The direct combined candidate SPRT remains active and untouched: one thread, 16 MB hash, 3+0.03 paired colors/openings, `claim_draw=False`, H0 −10 / H1 0 Elo, α=β=.05, max 500 pairs. Durable state has 253 pair records (indices 0–252); no final decision yet. The last runner summary at 240 pairs was W/D/L 114/268/98, pentanomial [9,56,100,60,15], +11.6 Elo, 95% CI [−9.0,+32.3], LLR +1.50; this is interim only. Processes 44996 (runner) and 34892 (N5 engine) were observed active. No N6 data job or GPU training has started during this SPRT.
- N6 request accepted. Local read-only checkout `..\bt-n6` is exactly commit `6cef61cb7f6fa94b51f158c2a06d881f55a40ea5` (branch work is detached there); launch script and pure-pack requirements have been inspected. A/B0 recipe is sequential and requires a verified 2.25M raw N5-40k pack, WDL15 checkpoint, actual N6 engine, hashes, exclusion keys and no old-validation leakage.
- The only discovered label arm so far, `..\n5-label-arms\armD`, contains 415,000 labels from N4/N4b-B1 (network hash `0f7ad3eade462c1653f29bdbb3442bb36fdb9da8e8f82446bbc65d668702de2f`), so it is explicitly unsuitable for pure N5 training. No data has been changed or relabeled. Locate and verify the already-generated N5-40k raw labels before packing; otherwise stop at this provenance gate rather than substitute N4 labels.
- Next: let the current SPRT end at its unchanged decision/500-pair limit, preserve final W/D/L/LLR and PGN, finish the single planned N5.1 regression gate, then prepare the pure N5 pack and execute the authorized sequential A0/B0 CUDA campaign if its provenance preflight passes. Q3 and fair strength/blunder comparisons follow exports. No release tag or deployment.


## 14:18 MEZ — Claude N6 chain handoff

- Correction to the 14:06 note: the complete N5-40k raw-label set is present at `_n5-check/build/n5/recovery/training/C-targeted/` (12 `labels/worker-*.jsonl`, final selection, run report). The top-level empty `worker-0.jsonl` files are not the label inputs; use the nested `labels/worker-00.jsonl` through `worker-11.jsonl` set selected by the chain. Run report records 2,250,000/2,250,000 labels, 0 rejects, about 42.4 labels/s per worker (~509/s aggregate), over about 2,138 s. Do not substitute the unrelated N4 armD set.
- Claude's automation is documented at commit `35e5e05f642b27494450c41851db7b6964079011` (files: `automation/n6_chain.py`, N6 status, exclusion-key generator). It waits for the Codex `n5.exe` process to disappear for three 20-second polls, then owns N6 engine build, pure pack, sequential A0/B0 CUDA training, Q3/export, and first quality screen. Codex will not start a parallel pack or training run.
- N5.1 paired SPRT remains active and unchanged; durable state is at 280 pairs at last local poll, with the last aggregate runner summary 260 pairs: W/D/L 126/290/104, penta [9,61,106,67,17], +14.7 Elo, 95% CI [−5.2,+34.7], LLR +1.92. No boundary yet.
- After N5.1's regular completion, Codex takes over the independent A0/B0 quality and strength acceptance. No overlapping SPRT; wait for Claude's training/export chain to finish. Run Q3, fixed-node/clock blunder screens, historical regressions, and fair paired strength comparisons on the same search binary. Keep any result INCONCLUSIVE unless its actual decision criteria are met. No release or deployment.


## 14:31 MEZ checkpoint

- N5.1 combined-candidate SPRT remains unchanged and active. Durable JSONL: 333 paired records (indices 0–332); latest runner aggregate at 320 pairs: W/D/L 157/356/127, penta [12,74,130,80,24], +16.3 Elo, 95% CI [−2.0,+34.7], LLR +2.45 (H1 boundary +2.94), forfeits 0/0. No result or decision is claimed until the runner emits it.
- Claude's N6 chain log shows raw-data provenance check passed at 14:11:57; chain is waiting for N5. This session has not started an N6 pack or training job. Last GPU process sample showed only desktop/GUI consumers (3% utilization, 1,536 MiB), no CUDA training process.
- After N5 exits, the chain owns engine build, pack, A0/B0 CUDA training, Q3/export, and dev screen. Codex will wait for these artifacts before the independent acceptance workload; do not overlap the CPU SPRT or training.


## 14:39 MEZ live checkpoint

- N5.1 combined SPRT at 360 pairs /720 games: W/D/L 164/411/145; penta [14,86,151,85,24]; +9.2 Elo, 95% CI [−7.8,+26.2], LLR +1.89 (bounds −2.94,+2.94), forfeits 0/0. **INCONCLUSIVE so far; still running unchanged** to a valid SPRT decision or 500-pair limit.
- Claude's N6 chain remains responsible for pure-pack construction and sequential A0/B0 CUDA training. Raw data is already verified (2.25M labels, 0 rejects); Codex has not launched N6 training or another SPRT. When N5 ends, let Claude's chain finish its build/pack/train/Q3/dev steps before taking the CPU for independent A0/B0 acceptance.


## 14:52 MEZ checkpoint

- N5.1 combined SPRT at 400 pairs /800 games: W/D/L 179/460/161; penta [17,90,177,90,26]; +7.8 Elo, 95% CI [−8.1,+23.8], LLR +1.93 (bounds −2.94,+2.94), forfeits 0/0. **INCONCLUSIVE; continues unchanged** toward its regular boundary or 500 pairs. The durable JSONL has advanced to 405 unique pair records at the latest poll.
- N6 remains with Claude's automation; no duplicate data prep, GPU training, or SPRT has been launched here. After the chain completes, this session will perform the distinct A0/B0 acceptance screen and direct strength comparison without overlapping CPU jobs.


## 14:52 MEZ checkpoint

- N5.1 combined SPRT at 420 pairs /840 games: W/D/L 188/482/170; penta [19,93,186,95,27]; +7.4 Elo, 95% CI [−8.2,+23.1], LLR +1.96 (bounds −2.94,+2.94), forfeits 0/0. **INCONCLUSIVE; continues unchanged** toward its decision boundary or original 500-pair limit.
- Claude's N6 chain remains queued on N5 process exit. N6 data prep/training remains solely in Claude's chain. This session has not started new search tests or duplicate GPU work.


## 15:07 MEZ — N5.1 SPRT completed; Claude N6-A0 running

- N5.1 combined candidate vs bb33250 completed at its valid sequential boundary: 449 pairs /898 games, W/D/L 207/517/174; pentanomial [20,95,197,106,31]; +12.8 Elo, 95% CI [−2.4,+28.0], LLR +2.95, candidate/baseline forfeits 0/0. Sequential ordered replay accepted H1; 449 unique contiguous indices 0–448 and PGN/JSONL both durable. Artifacts: `_n5-check/build/n5/n51-combo/sprt/C_R2combo-vs-bb33250-clean.{jsonl,pgn}`. This supports the tested combined candidate against bb33250 under the registered SPRT; it does not satisfy the existing ≤11/504 blunder target (C_R2 recorded 15/504 at 25k) or establish independent holdout performance. No N5 release/tag/deployment.
- Claude's authorized N6 chain has started: N6 engine build rc=0 at 15:06:18; pure-pack rc=0 at 15:06:31; manifest/preflight passed (old_validation_used=false, WDL lambda=0, 0 duplicate network keys, 0 game overlap); actual Torch widening test passed, including checkpoint parity and gradient; WDL15 H256→H512 widen completed. A0 GPU training began at 15:06:39; current GPU sample 72% utilization, 2,069 MiB, 59.6°C. B0 is sequenced after A0. Codex has not started an overlapping job.
- Next: wait for Claude's A0/B0 training, Q3/export and development screen to complete. Then perform the independent candidate acceptance and strength measurements one at a time; do not repeat chain gates that passed unchanged. Preserve N6 holdout until the candidate choice is frozen. No tag or Lichess deployment.


## 15:19 MEZ — N6 A0/B0 Dev Gate complete

- Claude's sequential chain finished at 15:17:24; no N6 training or quality-dev process remains. A0 and B0 trained for 2 epochs /494 steps each; both Q3/export-parity gates passed. Net hashes: A0 `0be9dc5bf00495edade379ec8c3a1088bd8068f409e0244735be2e31a948449c`; B0 `33c8c18d8d2a067bdc53492b016232f9e61870050fd9aed3e60ec0ccbfacdbd7`; frozen N6 binary `7db2e10a188a4dab3ab42b44e9b6383b759fe247289403cdf69872bb8a808407`; A/WDL15 `62d46835cd935d89960fbf58a2490d967483f38a3ad76f0128b1fbb92ec0ea19`.
- Frozen categorized 504 dev suite against A/WDL15 (same N6 binary, Threads=1, Hash=128): 25k nodes — A baseline 19 gross errors, A0 22 (7 rescued /10 new), B0 22 (7 rescued /10 new); 12 ms — A 19, A0 19 (7 rescued /7 new), B0 22 (6 rescued /9 new). PV was present in all rows. Both candidates fail the improvement screen and ≤11 target; no dev milestone achieved. This is diagnostic performance, not Elo.
- The first two dev-gate attempts hit a suite-hash mismatch. The current retry ran to rc=0 against the pinned suite hash, and the report is durable at `n51-night-2026-12-12/n6/n6-dev.json`. The two earlier failures are retained in chain logs. Independent 515 holdout remains unopened.
- Next: sequential controlled time-SPRTs of A0 vs A and B0 vs A, using the exact same N6 binary, one thread/128 MB Hash, balanced 8-ply openings, `3+0.03`, claim_draw=false, H0 −10/H1 0 Elo, α=β=.05, max 500 pairs. No overlapping tests. The 504 dev screen gives no reason to favor B0, but both are being measured as requested. Holdout only after a candidate is selected; no release/deploy.


## 15:35 MEZ — A0 direct strength test in progress

- A0 vs WDL15 is the only active SPRT. At latest poll: 50 durable pairs, 0–49. Last emitted aggregate at 40 pairs: W/D/L 13/48/19, penta [0,19,10,9,2], −26.1 Elo, 95% CI [−77.8,+24.4], LLR −0.32; one A0 time forfeit occurred in a 130-move game and is counted. Current forfeits remain 1 (candidate), 0 (baseline); test is early and inconclusive.
- Conditions: identical N6 executable for both arms (`7db2e10a...`), 1 thread, Hash128, Move Overhead0, OwnBook false, WDL15 A vs A0, paired colors, balanced 400-opening file (SHA-256 `af027ff37a4efdeab2645cd7426efaF026d4f2b870fe28b83d9b0454a55cb59a`), 3+0.03, H0 −10/H1 0, α=β=.05, max500, concurrency1. State/PGN: `_n6-acceptance/sprt/A0-vs-A.{jsonl,pgn}`.
- B0 comparison starts only after A0 reaches a decision or its cap. No other SPRT, training or N6 task is running from this session.


## 15:50 MEZ — A0 SPRT checkpoint

- A0 vs WDL15 at 100 pairs /200 games: W/D/L 39/115/46; penta [2,34,36,25,3]; −12.2 Elo, 95% CI [−42.5,+18.0], LLR −0.30 (bounds −2.94,+2.94). One candidate time forfeit remains counted; no additional forfeits. **INCONCLUSIVE, still running** under the fixed original setup.
- The 504 dev screen remains unfavorable (A0 22/504 at 25k, 19/504 at 12ms vs A=19/504 both). Do not use this interim score as a final Elo conclusion. B0 waits for A0's decision/cap; no concurrent SPRTs.


## 16:03 MEZ — A0 game test progress

- A0 vs WDL15 at 140 pairs /280 games: W/D/L 52/168/60; penta [3,44,54,36,3]; −9.9 Elo, 95% CI [−34.8,+14.8], LLR −0.31 (bounds −2.94,+2.94), forfeits 1/0. **INCONCLUSIVE.** State now continues past 140 pairs under the original 500-pair cap; no parameters changed.
- The dev screen has already ruled out an immediate tactical-quality improvement for A0/B0 (see prior entry). These paired games estimate relative strength only; they do not upgrade absolute CCRL claims or reopen holdout.


## 16:15 MEZ — A0 SPRT checkpoint

- A0 vs WDL15 at 180 pairs /360 games: W/D/L 78/206/76; penta [4,51,69,51,5]; +1.9 Elo, 95% CI [−20.3,+24.2], LLR +0.54 (bounds −2.94,+2.94), forfeits 1/0. **INCONCLUSIVE.** Continue unchanged; B0 remains queued until this single SPRT ends.


## 16:20 MEZ — A0 SPRT at 200 pairs

- A0 vs WDL15 at 200 pairs /400 games: W/D/L 87/228/85; penta [5,58,74,56,7]; +1.7 Elo, 95% CI [−20.0,+23.4], LLR +0.55 (bounds −2.94,+2.94), forfeits 1/0. **INCONCLUSIVE.** Keep the same test and let it reach its sequential boundary or 500-pair limit.


## 16:32 MEZ — N6 A0 stopped per owner; SCALE100 preflight blocked

- A0-vs-A was stopped at the owner's instruction after 220 durable pairs (440 games), preserving all original JSONL rows; no resume. Pair indices 0–219 are unique and contiguous. Final descriptive tally: W/D/L 99/244/97; pentanomial [7,63,81,59,10]; Elo +1.6, 95% CI [−19.8,+22.9], LLR +0.56; one A0 forfeit, zero baseline forfeits. Ordered SPRT is **INCONCLUSIVE**, not a win/loss decision. State SHA-256 `534cc31e972d30d73280dcb29c9b8c8e1ccd1d47c3ccdfd2fcf35394cc707511`; PGN reconstructed from state, SHA-256 `bfe05bfeea7fdadc83c605d1be2561518d2f8b6ccbb7403b1e797dedc9784b08`. B0-vs-A is skipped as instructed.
- Checked SCALE100 source at commit `7acb93c69a49d7bccfd4bb461724459eb220e696`. Its independent `replay` requires an actual campaign root with `campaign.json`, complete `chunk-*/block-0/games.tsv`, `worker.log`, and BTD shards. No such campaign root/chunks are present in this workspace; therefore no python-chess replay or observed exclusion-hit audit can be claimed.
- Available frozen exclusion file `..\\n51-night-2026-12-12\\n6\\exclusion-keys.hex`: 3,070 lines, all valid 50-hex-character (25-byte) keys, all unique; SHA-256 `3FFB8F9F9A664A135C6580D6C7937730AA8A7249F10E5BEBD613BA97578C93E8`. This validates key-file structure only, not SCALE100 pack exclusion.
- No `fastchess`, `n6.exe`, or `bt_selfplay.exe` was returned by the process query. Several low-CPU Python processes remain; WMI command-line inspection was denied, so their ownership/purpose and total host CPU load could not be established. They were left untouched. No new selfplay was launched. CPU is released from this session, but verify host exclusivity and supply the actual SCALE100 campaign root before running replay/pack QC.
