# N6 H512 practical time curve and clock-management evidence

Date: 2026-12-14 (Europe/Berlin)

## Fixed-time curve

Completed 4,032 searches: all 504 development FENs, both frozen engines/nets, and `go movetime` 50/100/200/500 ms. Each search used one thread, Hash 128 MB, Move Overhead 0. H512 and N5.1 used the same frozen binary, with the respective network loaded and confirmed. The combo arm additionally enabled HistGravity, Futility, SEEPrune, TM07, ThreatOrdering, ThreatLMR, Syzygy root probing and the 50-move rule; NodeTM was explicitly 0. UCI confirmed both EvalFile and SyzygyPath loads before search. This is a fixed-movetime search comparison; TM07/NodeTM time scaling is intentionally inactive under `go movetime`.

The common gross-miss rule is the existing Stockfish 500k judge: reference score at least -150 cp and a selected move at least 150 cp below it. Existing forced-move scores were reused; 82 missing unique (position, move) scores were filled by one serial Stockfish process, one thread/128 MB, `go nodes 500000 searchmoves <move>`. All candidate moves received a score. Stockfish SHA-256: `45bc8e4969147db9c2eb533810637994619bff0eacc81ccfd9854394901bcbd0`.

| Engine/net | Time | Gross misses | Mean nonnegative loss | Mean depth | Median wall time | Median last-iteration NPS |
|---|---:|---:|---:|---:|---:|---:|
| N5.1 + C_R2 | 50 ms | 14/504 | 18.6 cp | 10.91 | 63.2 ms | 2.84 M |
| N5.1 + C_R2 | 100 ms | 14/504 | 17.1 cp | 12.28 | 110.8 ms | 2.88 M |
| N5.1 + C_R2 | 200 ms | 11/504 | 14.5 cp | 13.64 | 205.8 ms | 2.83 M |
| N5.1 + C_R2 | 500 ms | 7/504 | 10.2 cp | 15.46 | 507.4 ms | 2.79 M |
| H512-25M | 50 ms | 12/504 | 18.6 cp | 10.82 | 63.3 ms | 2.47 M |
| H512-25M | 100 ms | 9/504 | 15.1 cp | 12.19 | 110.8 ms | 2.46 M |
| H512-25M | 200 ms | 6/504 | 12.5 cp | 13.54 | 206.0 ms | 2.44 M |
| H512-25M | 500 ms | 3/504 | 9.9 cp | 15.36 | 507.2 ms | 2.39 M |

H512 has fewer gross misses at all four practical time limits, with the difference growing to 4 fewer misses at 500 ms. This is a development-suite fixed-time result, not an Elo estimate or the official fixed-node quality gate. H512's median last-completed-iteration NPS is 13â€“14% lower under this combo profile; average completed depth is close (within 0.1â€“0.12 ply). UCI `info` nodes/depth/NPS refer to the last completed iteration when an iteration is interrupted; external wall time is reported separately.

Bestmove changes between adjacent budgets (50â†’100 / 100â†’200 / 200â†’500 / 50â†’500): N5.1 55/45/41/103; H512 47/40/46/100. Median absolute score shifts over those intervals: N5.1 6/6/6/12 cp; H512 9/7/10/15 cp. Shifts of at least 100 cp: N5.1 3/8/6/28 positions; H512 11/8/13/40. H512's scores move more across budgets despite solving more gross misses at longer time; these data do not establish an instability trigger as a useful time-management signal by themselves.

## Clock-management configuration and behavior

- Frozen N5.1 reference: engine SHA-256 `5f101e9260f516e0de9bde658f3d76045801d3ead2be402bc7102dd670277410`; C_R2 SHA-256 `43ee459a3707ca1514bb5b161385e5ee569449c6a7e4eb3fb2f74651d8d923d5`.
- Prepared combo profile sets TM07=1 and leaves NodeTM=0 (explicitly 0 in this curve). The frozen binary advertises both options; their default is 0. The actual configured live Lichess file still points to a V0.4 binary and does not activate this N5.1 profile. Its visible settings contain UCI Move Overhead 100 ms and wrapper move_overhead 2,000 ms; those settings were not altered. No live configuration was changed.
- In the inspected search implementation, NodeTM scales the soft threshold using the best root move's share of root nodes and its stability. TM07 starts at completed depth 4, and uses score drops, aspiration fail-low, and best-move changes, while excluding mate/tablebase score bands. They scale only the soft limit; the hard deadline remains unchanged. Both are guarded to regular game-clock searches (`go wtime/btime`), so fixed-movetime and fixed-node searches do not test their dynamic effect.
- A six-position regular-clock probe used actual `go wtime/btime`, Move Overhead 0, one thread/128 MB, and all four TM07/NodeTM combinations. The raw file has 50 rows: six distinct positions per net/profile plus two repeated H512 index-169 checks. Example: H512 index 442 used 767 ms at depth 20 with both options off and 1,443 ms at depth 21 with both on, choosing the same move. A stable H512 control (index 6) used 1,030 ms/depth 37 with NodeTM off and 384 ms/depth 32 with it on, same move. This confirms clock allocation changes; the sample is too small and unequal in time to infer a strength gain.
- In the tested 30-second/30-moves-to-go/no-increment setup, the calculated base and soft limit are 1,000 ms and hard limit 3,000 ms. The stop check is evaluated on the engine's periodic node cadence and the soft limit is applied after a completed iteration. Fixed-movetime uses a hard=soft limit of `movetime - overhead` and bypasses TM07/NodeTM scaling.

## Decisions and next work

The longer-time curve shows that time can reduce misses, but H512 remains far above the official â‰¤8/504 threshold at the separate 25k-node gate; no gate is being redefined. The available evidence does not justify adding a new heuristic. Next is a matched-average-time regular-clock comparison of baseline versus the already implemented TM07 policy, with the prepared production option set, then an independent position check. Only a positive result can justify a paired time SPRT. NodeTM remains off unless its separate controlled comparison supports enabling it.

The official N5.1/H512 +52.6 Elo result and frozen artifacts were not changed. No training, datagen, holdout opening, production deployment, or release was performed.

## Artifacts

- Fixed-time results: `_n6-acceptance/time-curve-504-combo.jsonl` (4,032 unique records), SHA-256 `cd7fcffbf7e4ee6be08deb6c043fd8d10c5f16263be937364716db6c9a613024`.
- Forced Stockfish additions: `_n6-acceptance/time-curve-combo-stockfish-forced.jsonl` (82 unique positions/moves), SHA-256 `5d1c2f1424b6146ba8223ca8dd54b62773ca32009b08acf37c1e2beba6794519`.
- Runner source: `tools/n6_time_curve_504.cpp`; combo runner SHA-256 `4e51527e38f574dfe0aa689be4ec8c229e9ef0720b8be8f7617d7a611831c393`.
- The run used engine SHA-256 `5f101e9260f516e0de9bde658f3d76045801d3ead2be402bc7102dd670277410`, N5.1 net SHA-256 `43ee459a3707ca1514bb5b161385e5ee569449c6a7e4eb3fb2f74651d8d923d5`, and H512 net SHA-256 `38f96fade3a34fc59a6ddb3173727b22fd9e2035401c39cd9730e1f184f767f9`.



Supplemental paired probe result: among the six paired positions with NodeTM held at 0, turning TM07 on changed the selected move in 0/6 positions for each net. Mean wall time was 545.2 vs 540.7 ms for N5.1 and 1,086 vs 1,020 ms for H512 (off vs on). This sample is too small to establish a quality or strength result.


Exploratory instability association (not a real-time test): define a flag as a bestmove change or absolute score shift >=40 cp between independent fixed-time runs. Of H512's 12 gross misses at 50 ms, the flag was present in 5 positions at 100 ms; 3 of those 5 were no longer gross misses at 100 ms, while all 7 positions without the flag remained gross misses. At 500 ms, 10 of the 11 flagged-at-50 positions were no longer gross misses; the one unflagged-at-50 gross miss remained. This association motivates a controlled regular-clock test but does not prove a live TM07 signal will fix those cases.


PV-prefix diagnostic: comparing 50 vs 500 ms, the mean common PV prefix was 3.01 plies for N5.1 and 3.03 for H512; a difference appeared before ply 4 in 342/504 and 330/504 positions. This is cross-budget variability, not per-iteration telemetry. It does not show a unique H512 instability; TM07 currently responds to root-move changes, not full-PV changes.


Gross-miss category counts: H512 at 50 ms had 4 convert, 1 draw-defence, 4 king-safety, 2 quiet-defence and 1 strategy miss; at 500 ms it had 2 convert and 1 quiet-defence miss. N5.1 moved from 6/1/3/4 in convert/draw-defence/king-safety/quiet-defence at 50 ms to 2/1/1/3 at 500 ms. This is specific to the fixed development suite and does not generalize to all play.


## Regular game-clock TM07 result — 2026-12-14 22:37 Europe/Berlin

Completed 504 paired H512 searches for TM07 off/on using `go wtime 30000 btime 30000 winc 0 binc 0 movestogo 30`, one thread, Hash 128 MB, Move Overhead 0, same combo search configuration, NodeTM=0. A matched-time baseline was measured at `go ... 30986` after one interpolation miss; the final mean-time difference is −0.15%, within the predeclared ±0.25% window.

| Arm | Mean external search time | Median | p95 | Mean last-iteration depth | Mean last-iteration NPS | Gross Stockfish-500k misses | Mean loss |
|---|---:|---:|---:|---:|---:|---:|---:|
| Baseline, TM07=0, clock 30,986 ms | 727.54 ms | 652.26 ms | 1,331.52 ms | 16.41 | 2.551 M | 4/504 | 8.08 cp |
| TM07=1, clock 30,000 ms | 728.61 ms | 653.57 ms | 1,354.43 ms | 16.28 | 2.358 M | 5/504 | 8.48 cp |

All 504 selected moves were scored with the common Stockfish 500k reference/cache. Across matched indices, bestmove differed in 5/504; absolute score differed by at least 40 cp in 16 and at least 100 cp in 5; completed depth differed in 112. TM07 used more time in 370 positions and less in 134; its mean extra time was 1.07 ms and median extra time 31.04 ms. It rescued no gross miss and introduced one relative to baseline. **Decision: do not adopt TM07 and do not start an SPRT.** This result does not affect the frozen +52.6 Elo H512-vs-N5.1 result or the separate fixed-node quality gate.

Observed external wall time exceeded the calculated hard limit in 4/504 TM07 searches (max +15.11 ms) and 2/504 matched baseline searches (max +11.82 ms). These were completed UCI searches and not game forfeits; still, the runner's stop cadence means a separate real-game bullet test is required before making any zero-time-loss claim.

## NodeTM follow-up status

A 3-position regular-clock smoke passed with NodeTM off/on and valid UCI bestmoves. A full NodeTM 504 paired run was started but stopped at the owner's priority change after 169/504 completed pairs (338 rows) to return CPU to Claude. The partial result is **INCOMPLETE and not scored**; it must not be used to claim quality or strength. No continuation is currently authorized.

Raw artifacts and hashes are recorded in the coordination file on `claude/n51-night`; the local NodeTM partial log remains `_n6-acceptance/nodetm-clock-paired-H512.jsonl` and contains no completed full-suite judgment.

Runner follow-up: source now also supports `--clock-profile node-paired` to compare NodeTM=0/1 under regular game-clock UCI without altering the engine. Added to `tools/n6_time_curve_504.cpp` in commit `3e9390429255f7521d04eea398f10349ce76427b`. The rebuilt runner passed a 3-position smoke (6 searches); the full comparison was interrupted by the owner after 169/504 pairs and remains INCOMPLETE.