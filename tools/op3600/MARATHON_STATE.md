# MARATHON_STATE - Operation 3600 V5.1

## Identity and time
- Campaign ID: op3600-20261228 | model Opus 5.6 | status RUNNING
- Owner start approval: message 2026-12-28 about 13:52 CET ("endgueltige Startfreigabe"); prior gates continue as own correctness work
- Start 2026-12-28 13:52 CET (12:52 UTC). **Fixed deadline 2026-12-29 22:00 CET (21:00 UTC)**, never shifted
- Worktree bt-m36, branch claude/operation-3600-campaign. Campaign folder gen2-run/n7/operation3600/camp (C)
- Owner 14:0x: plays Roblox occasionally -> supervisor suspends the GPU job, ends and re-queues timed jobs while RobloxPlayerBeta runs

## Safety (independent of Claude)
- C/supervisor.py (pid in supervisor.pid, log supervisor.log): lanes cpu/gpu, queue/<lane>/*.json, night 22:00-09:20 stop, deadline, temperature, GPU 100 W / 80 / 83 C, Roblox, disk.
  Self test of the rules passed. Stop a lane: file STOP-cpu / STOP-gpu. Restart after a crash/reboot: pythonw supervisor.py in C
- thermal guard: bt-nr/tools/n7_thermal.py (affinity steps from 82 C, pause 85 C)
- Owner decision 28.12. ~14:35: prepare four night workers, loudness test about 21:30, reduce to 3 or 2 if too loud. **Final release only after that test.**
  21:30-22:00 the supervisor ends day jobs and runs the real night job (900-night-gen, 4 workers). Switch: `nacht.cmd test 3`; stop: `nacht.cmd aus`; release: `nacht.cmd ok N` (owner's word only)
- **Quiet night profile RELEASED by the owner 28.12. about 21:26: 4 workers until 29.12. 09:20**, GPU stays off at night (NIGHT_CONFIRMED = 4). Two reserve jobs (901, 902) restart the generator if it ends. backup.sh copies everything to D:. 29.12. 09:20: spsa2 resumes by itself

## References (immutable, D:\Blackthink-Referenzen-20261228)
- Baseline = MAX-A2 binary ee56e54b... + Mirror AVG3 net 49aef591... + options (cfg/base.json)

## Gates
- P0 done, gate 1 done (five findings are obsolete in the new core, see tests/test_engine.cpp)
- Gate 2: the cloud pool (4.6 M positions) overlaps protected sets and is NOT used. exclude-keys.hex: 341,372 unique keys, contains all 600 sealed positions.
  Own new data are filtered with C/exclude-all.hex (plus colour/mirror variants of the sealed set)
- Gate 3: replaced by an own lazy accumulator (incremental = full refresh in the randomised test)
- Gate 4: H768 is judged by a timed match of the finished nets

## Experiments
| ID | What | Result | Status |
|---|---|---|---|
| s0-nodetm | MAX-A2 + NodeTM=1 TMStopPct=70 vs MAX-A2, 5+0.05 | 396 games +24.6 +-21.3, ended early | INCONCLUSIVE |
| n1-base | new search core n1 (untuned) vs baseline, 5+0.05 | 406 games W191 L52 D163, +124 +-24 | PROMISING |
| spsa1 first run | tuner bug (stop flag) | discarded | INVALID |
| spsa1 | 60+ search constants, 3+0.03, 11000 pairs, net AVG3 | finished 17:51, values in spsa/s1.txt (tuned with AVG3, not with A4) | DONE |
| tuned-a4 | rounded spsa1 values as UCI options vs defaults, same binary n6a4 and net a4s8-e07, 5+0.05, SPRT 0/5, max 4000, seed 6202 | 458 games W175 L68 D215, +82.7 +-19.4, SPRT H1, stopped early | PASSED (SPRT) |
| w20-a4s8 | A4 net with 20 % game result (epoch 7) vs a4s8-e07, same binary, 5+0.05, SPRT 0/5, max 3000, seed 6303 | 1070 games W254 L331 D485, -25.1 +-13.3, SPRT H0, 2 time losses (my builds ran beside it) -> labels stay score only | REJECTED |
| h768-all | H768 warm start, all 125.7 M own positions, 22 epochs, lr 7e-4 | stopped after epoch 4 in favour of a4-768; CPU sample loss 0.003013 (AVG3 0.003041) | PARKED |
| a4-768 | new BT-A4 net (pairwise, 16-32-1), 30 epochs, finished 16:38 | OVERFITTED: EMA validation best at epoch 4 (v14 0.002777, v16 0.002935), epoch 30 0.002896/0.003044, training loss 0.0019. Epoch 4 exported (engines/a4-768-e04.bnn c2d4732a..., nonzero groups 0.605), parity max 1.0 cp | DONE |
| a4s8 | same recipe, 8 epochs, finished 17:32 | best EMA epoch 7: v14 0.002734, v16 0.002891 (a4-768 epoch 4: 0.002777/0.002935); exported engines/a4s8-e07.bnn aa9a4245..., parity checked | DONE |
| a4s8-wdl20 | as a4s8, target 80 % score + 20 % game result; validation loss is not comparable, only a match decides | finished 18:16, epoch 7 exported, parity max 1.0 cp | DONE |
| a4e4-avg | A4 epoch 4 vs AVG3 | replaced before its start by a4s8-avg | NOT RUN |
| a4s8-avg | A4 a4s8 epoch 7 (n6a4) vs AVG3 (n6avg), same source 800cbb8a, each build with the PGO profile of its own architecture, 5+0.05, SPRT 0/10, max 4000 games, seed 6101 | 1044 games W323 L269 D452, +18.0 +-12.9 (LOS 99.7 %), SPRT H1 accepted, 0 forfeits; estimate biased upwards by early stopping, one time control only | PASSED (SPRT) |
| a4s8-h512 | as a4s8 with 512 instead of 768 neurons (faster, fewer parameters), 8 epochs | finished 18:52, best v14 0.002806 v16 0.002946; on 200k labels 0.0052 vs 0.0047 for H768: clearly worse loss | PARKED |
| label study | 4,074 new own positions, teacher n7 + a4s8-e07 vs its own 200k search, error in sigmoid units x1e-6: 2.5k 2946, 5k 2427, 10k 2021, 40k 1227 (in-game 2.5k with warm tables 2521); adaptive deepening of 33 % to 10k gives only 2349 at the cost of uniform 5k. Older equal-size trainings: 10k vs 2.5k +5.3 [-3.6,+14.3] | 5,000 nodes chosen (judgement, not proven by Elo) | DONE |
| yardstick | deepval.py: loss against the 200k labels (3,683 positions, never trained on). a4-768 epoch 30 is NOT worse there than a4s8 epoch 7 (-0.00019 [-0.00050,+0.00012]), so the old validation sets may mislead -> match decides | in use | |
| n7 | tuned constants as defaults (69), engines/n7, test_engine 0 failures | OK | |
| n7-base | n7 (new core, tuned) + a4s8-e07 vs frozen reference MAX-A2 + AVG3, 5+0.05, 1000 games fixed in advance, seed 6404 | W625 L70 D305, **+217.4 +-17.4**, 0 time losses | STRONG, fixed size; one time control, final match 29.12. still decides |
| e30-e07 | a4-768 epoch 30 vs a4s8 epoch 7, engine n7, SPRT -3/3, max 2000, seed 6505 | 2000 games W509 L487 D1004, +3.8 +-8.9, SPRT undecided | INCONCLUSIVE, about equal: the overfitting seen on the old validation sets costs no measurable strength |
| a4s8-h1024 | 1024 neurons, 8 epochs, finished 19:33 | epoch 7: v14 0.002722 v16 0.002864 (H768 0.002734/0.002891), but worse on the 200k labels (0.00510 vs 0.00466); bench about 7 % slower; parity max 1.0 cp | PARKED |
| h1024-h768 | H1024 epoch 7 vs a4s8-e07, engine n7, 5+0.05, SPRT -3/3, max 1400, seed 6606 | 1400 games W340 L387 D673, -11.7 +-10.8, SPRT not closed (LLR -2.31) | no gain -> 768 neurons stay |
| a4-night | GPU job 20-a4-night, starts 29.12. 09:20: merge_train.py = night data + pack-all, dedup, holdout check, then A4 H768 with the a4s8 recipe (8 epochs, from scratch; only the data differ) | queued 28.12. 21:33 | |
| spsa2 | second tuning round from the tuned values, now with the A4 net, 3+0.03, 11000 pairs, spsa/s2.txt | running, iteration 3000+ of 11000 at 21:24, pauses 21:30, resumes 29.12. 09:20 | |
| a4s8-p25 | as a4s8 with loss exponent 2.5 (reg 1e-4 because the loss is smaller) | worse on the 200k labels (0.00498-0.00504 vs 0.00466), own loss differs so old validation is not comparable; no match | PARKED |
| night data | night/ = bt_gen2 (n7) + a4s8-e07, 5,000 nodes, openings r/s/e 45/43/12 % of the starts, one file per opening type and depth, 200th game logged; test 201,276 positions: replay of 13 games (832 records) no problem, 0 holdout hits, 0 duplicates left. merge_data.py = exact dedup against all data + holdout check before training | runs only in the loudness test and after the owner's release | READY |
| bt_gen | test 60,519 training records | 0 excluded positions, 98.9 % unique placements | OK |
| h512-h768 | H512 epoch 7 (parked on loss only, never played) vs a4s8-e07, engine n7, 5+0.05, SPRT -3/3, max 1600, 12 workers, seed 7101; net_match.py exports, checks parity, plays | queued 28.12. for 29.12. 09:20 BEFORE spsa2: decides the width of the second GPU run. Point >= 0 -> train H512 on the night data | |
| A4 saturation | the A4 nets never exceed about 950 cp (queen up 928, queen + two rooks up 894; AVG3 1796 / 4353); all labels are <= 1000; KQ-K without mate at 200k nodes. Hidden in our matches by the 600 cp resign rule | FOUND 28.12. 23:30. Fix in the engine first (material term above ~600), test WITHOUT the resign rule; details KONKURRENZANALYSE-2.md | cause proven: old generator DROPS abs(score)>1000 (no clipping). Correction: the A4 net does mate KQ-K/KR-K in play. Jobs 046-049b, 060-063 (cpu), 30-ft-decided (gpu) queued for 29.12.; rules in SAETTIGUNG.md. spsa2 now starts about 11:00; stop it by hand about 12:30-13:00 so that 060-063 can run |

## Plan
(29.12. details, hypotheses and stop rules: KONKURRENZANALYSE.md)
1. spsa1 -> build n5 -> timed match vs n4 and vs baseline
2. a4-768 vs AVG3 in the same engine, timed match
3. 18:00-22:00 new data with bt_gen (new engine); 29.12. 09:20 train on old + new data; afternoon A/B tests
4. **29.12. from 16:30: final independent match candidate vs baseline** (10+0.1, 8 workers, openings-final-3000, unused seeds), then 60 s test; no new hypotheses after 16:00

## Owner instruction 28.12. late evening
Fix errors independently (crashed jobs, faulty scripts, bad data files) at every check, including the night checks, without asking first. All limits stay: 4 workers until 09:20, GPU off at night, temperature rules, no deletion of data or checkpoints, no champion or main change. Report every fix.

## Night production result 29.12. 09:20
Stopped on time after 11 h 50 min: 27.24 M training + 0.27 M validation positions (r 13.97 M, s 13.03 M, e 0.24 M), about 355,000 games, W/D/B 31/39/30 %, 45-47 C, GPU idle.
check_gen: 1,764 logged games replayed, 137,874 records; one flagged record was an error of the check script (same squares occupied twice, once in check), fixed. Holdout hits 0 (full check in the
merge), labels re-searched: correlation 0.985, sign flips 14 of 1,500. 23 % of the positions above 600, none above 1000 (saturation, see SAETTIGUNG.md); synthetic endgames only 0.9 %.

## Day plan 29.12.
CPU: 045 H512 (until ~09:50), 046 suite, 047 decided data, 048 A4-AVG3 without adjudication, 049 capture limit, 049b material term, ~11:05 spsa2 until ~12:50 (stop by hand), then tuned2 vs n7, 060-063, nets.
GPU: a4-night (8 epochs), then ft-decided. ~15:15 combined candidate vs n7. No new hypotheses after 16:00. 16:30 final match vs frozen reference. Deadline 22:00.
- 09:54 H512 vs H768: -6.7 +/- 9.6 (1,600 games, SPRT undecided) -> by the rule 768 stays, no H512 training on night data.
- 09:58 endgame suite, 20k nodes, 651 positions: A4 561 won, AVG3 574, A4+EvalMat 569, A4+EvalMat+EvalMop 575. A4 weaknesses: KBB-K 18/40 (AVG3 40/40, EvalMop 38/40) and slow wins with a large advantage (about 70 moves, AVG3 31-48). Difference 2 points, below the 5-point rule. EvalMat costs middlegame conversion (112 of 120 instead of 117) -> dropped, match 049b parked; EvalMop alone goes on.
- a4-night after 4 of 8 epochs: 200k-label loss 0.003791 vs a4s8-e07 0.004662 (paired difference -0.00087 [-0.00113, -0.00062]); the night labels come from the same teacher, so only the match counts.
- 047 decided data is slow (12 threads clear 4 MB hash + history tables per position, memory bandwidth); next time fewer threads or no full clear.
- Speed work: four-row refresh + captured-piece prefetch, bit-identical (437,634 nodes at depth 14), tests pass; speed NOT measurable during 047, uncommitted until measured.
- 10:08 handover to Ram Dotman (owner's order) runs in handover-57/, draft release ram-handover-20261229.
- 10:18 047 done: 3.00 M decided positions (600..3000). pack-night manifest checked: 151,255,141 train rows, holdout hits 0 in all 20 files.
- 10:30 speed work (four-row refresh, captured-piece prefetch): 713.9k vs 712.8k nodes/s, five alternating runs, bit-identical -> +0.2 %, below 3 %, REJECTED and reverted.
- Queue change: 049c a4-night e08 vs a4s8-e07 (5+0.05, SPRT 0/5, max 2400, seed 7301) before spsa2.
- 10:32 the night release of 28.12. is used up: NIGHT_CONFIRMED removed, night jobs 900-902 parked. No compute after 22:00 without a new owner release.
- 10:36 A4 vs AVG3 without adjudication (same binary): +18.7 +/- 14.6 (800 games, W232 L189 D379). Won after own score >= +4 for three moves: A4 232/251 (92 %), AVG3 189/200 (95 %); >= +6: 232/238, 189/191. Suite 2 points apart -> by the rule NOT shown that A4 converts worse; the saturation costs little in games.
- 10:42 a4-night finished: deep-label loss 0.0038 for epochs 4-8 (equal within error), e08 goes to the match 049c. ft-decided running.
- 10:44 handover to Ram Dotman complete (issue 57, 16 assets, checked by download). Own night rows hit exclusion tiers A/B 0.2 % (90 % trivial endings with <= 6 men) and tier C (old match games) 0.8 %.
- 11:01 QsMoves 64 vs 3: -1.2 +/- 10.8 (1,200 games) -> the three-capture limit stays.
- 11:28 **a4-night e08 vs a4s8-e07: +63.7 +/- 17.8 (452 games, W164 L82 D206), SPRT 0/5 H1**, stopped early, so probably somewhat too high. a4-night is the new best net (no champion promotion).
- ft-decided (from a4s8, low lr, night + decided data): deep-label loss 0.003804, like a4-night (0.003822) after 6 minutes of training.
- **Plan change 11:30** (fresh data is the strongest lever): spsa2 stopped at iteration 3,700 and parked; its rounded values are tested as they are (050b, on the night net). Queue: 050a suite (night, night+EvalMop, ft-decided), 050b, 050c ft2 (a4-night + decided data) vs night, 050d 12 M new positions with the better net (14 threads), GPU 50-g3 waits for them; then g3 vs best net about 15:00. 060-063 only if time is left.
- 11:32 suite 20k nodes: night 552, night+EvalMop 558, ft-decided 548 of 651. EvalMop KBB-K 14/40 instead of 5/40, class C 117 vs 119. At least 5 points better, games still needed: 055-mop.
- 11:29 fastchess hung after the finished 049c match (18 min lost); match.py now ends such a process 30 s after the final result (tested).
- 11:54 s2p-night (spsa2 values as they are): +5.2 +/- 11.9 (1,000 games), SPRT undecided -> not adopted; second 1,000 games on the ft2 net (056-s2p), pooled with these.
- 12:12 **ft2 e03 (a4-night + decided data) vs a4-night e08: +21.2 +/- 12.8 (822 games, W218 L168 D436), SPRT -3/3 H1**, stopped early. ft2-e03 is the new best net (no champion promotion). 050d generator uses it as teacher, 6.6 M/h, end about 14:05.
- 12:28 GPU was idle while waiting for data: 45-ft2long (ft2 pack, 8 more epochs, lr 2e-4) inserted before 50-g3; preselection by deepval, then a match only if there is room. New tests on the CPU after the generator: 055-mop, 056-s2p, g3 net match takes precedence.
- deepval: ft2-e03 0.003891 vs a4-night-e08 0.003822 (difference not significant) although ft2 wins the match -> deepval only detects large differences and no longer selects between good nets; matches decide.
- Queue after the generator (~14:05): 055-mop (~22 min, during g3 training), 055b g3 e04 vs ft2 (SPRT -3/3, max 1400, seed 7306), 056-s2p, 060-063 if time is left.
- 12:48 schedule check: 050d 3.63 M of 12 M after 35.6 min = 6.1 M/h, end about 14:10; g3 match over by about 15:05, 056-s2p about 15:30, combined candidate about 15:55. No test may start after 16:00/16:05 (not_after in the job files). Final match fixed in advance at 3,000 games (10+0.1, 8 workers), estimate 2.3-3.3 h, not shortened. ft2long finished (13.8 min), optional match only if there is room.
- 13:28 on schedule: 050d 7.7 M of 12 M, 6.17 M/h, end about 14:10. Final jobs prepared in parked/: 000-final (cfg/final.json vs base, 10+0.1, 3,000 games, 8 workers, seed 9401, openings-final-3000) and 001-final60 (60+0.6, 200 games, seed 9402); cfg/final.json is written when the candidate is fixed (about 16:00), jobs go to queue/cpu at 16:30.
- Dotman 13:11: external A/B complete in the cloud (small packs): 25 % external positions vs own only +4.1 [-8.1,+16.2] (600 games 5+0.05), fixed nodes -5.2 [-28.7,+19.1] -> no gain shown; not used here.
- 13:30 the final opening file holds move lists, fastchess needs EPD: converted to openings-final-3000.epd (all moves legal), launch tested with 8 short games (test-finalbook, not evaluated); final jobs point to it.
- 14:10 050d done: 12.00 M new positions (r 6.15 s 5.75 e 0.10 M), 167,228 games, W/D/B 31/40/29 %, 117.8 min, 6.1 M/h, 5,000 nodes, teacher ft2-e03. 055-mop running since 14:10, g3 training in epoch 4 of 4.
- 14:25 check_gen data3: 840 games replayed (62,768 records) 0 problems; 600,062 sampled records 0 in the holdout list; labels re-searched corr 0.980, sign flips 12 of 1,500; merge: 0 holdout hits in 16 files.
- 14:32 EvalMop 6 on ft2 net: +1.7 +/- 11.7 (1,000 games) -> no gain shown, not adopted.
- 14:57 **g3 e04 (12 M fresh positions, teacher ft2) vs ft2 e03: +15.6 +/- 11.0 (1,158 games, W297 L245 D616), SPRT -3/3 H1**, stopped early -> new best net (no champion promotion).
- 15:19 spsa2 values on ft2 net: +3.8 +/- 11.3 (1,000 games); pooled with s2p-night +4.5 +/- 8.2 (2,000 games) -> interval contains 0, not adopted.
- No part passed besides the net, so no combined-candidate match: candidate = n7 engine, default options, g3-e04.
- 15:25 last training before 16:00: 60-g3long (g3 pack, 8 more epochs, lr 2e-4), match 061b vs g3 (SPRT -3/3, max 1400, seed 7307). Adopted only on H1, otherwise g3-e04 is the final candidate. 060b suite for ft2 and g3.
- cfg/final.json provisionally = n7 engine + g3-e04 (replaced only if g3long passes).
- 15:30 HindDown off +9.0 +/- 16.7, 15:44 HistFut off -2.1 +/- 16.6 (500 games each) -> below +15, no extension, defaults stay. 062/063 expired unplayed.
- 15:33 suite 20k: ft2 556, g3 553 of 651 (same level; KQ-KR 11/40 vs 20/40, KBB-K 19 vs 15).
- 16:14 g3long e08 vs g3 e04: -1.5 +/- 9.8 (1,400 games), SPRT undecided -> not adopted: longer training on the same data gives nothing, fresh data did.
- 16:22 **FINAL CANDIDATE FIXED: engines/n7/blackthink.exe (bf29ae41) + g3-e04 (73fa6381), default options**, copy with checksums in final/candidate-g3-e04. 000-final started (3,000 games, 10+0.1, seed 9401), 001-final60 follows. No further selection or tuning.
- 17:22 final match interim (not a result): 1,204 of 3,000 games, W872 L27 D305, +302.6 +/- 18.5, 0 faults; expected end about 18:50.
- 17:25 002-stash37 queued after 001-final60 (start only until 20:45): candidate vs Stash 37 (list value CCRL blitz 3421), 10+0.1, 1,000 games fixed in advance, seed 9403. External orientation only, not a CCRL rating. match.py accepts engines without a net file; launch tested with 4 games.
- 18:22 final match interim (not a result): 2,400 of 3,000 games, W1732 L57 D611, +299.9 +/- 13.2, 0 faults; expected end about 18:52.
- Dotman 17:26: external positions relabelled by our engine vs the same positions with their original labels (both arms 25 % external) -5.2 [-12.2,+1.7] (1,800 games) -> not adopted; external data brought no proven gain in any of these cloud tests.
- 18:47 **FINAL MATCH: n7 + g3-e04 vs frozen reference (MAX-A2 + AVG3), 10+0.1, 3,000 games fixed in advance: W2162 D773 L65, 84.95 %, +300.7 +/- 11.7, 0 time losses, 0 disconnects.** Recounted from the PGN: 1,500 openings, each once per colour; hashes of both engines and nets unchanged afterwards. 001-final60 running since 18:48.
- Evening: code read for the next round (CODE-REVIEW-29-12.md), nothing changed, candidate stays frozen.
- 29.12. evening: owner approved a follow-up campaign of 72 h from 30.12. 09:20 (KAMPAGNE-2-PLAN.md), content at my discretion; nights 30.12.-02.01. released 22:00-09:20 with up to five CPU workers, no GPU; the night 29./30.12. is not released.
- 20:0x owner plays Roblox: 002-stash37 pauses and resumes by the supervisor; latest restart moved from 20:45 to 21:50 so that a paused match is not dropped. If it is not complete by 22:00 the partial result is reported as incomplete.
- 19:49 **final-60s: candidate vs frozen reference, 60+0.6, 200 games fixed: W136 D62 L2, 83.5 %, +281.7 +/- 45.3, 0 faults.** Recounted from the PGN. 002-stash37 paused since 19:58 (owner plays Roblox).
- 20:25 plausibility check of final-stash37 (paused, 148 of 1,000 games, W110 D30 L8, 84.5 %): Stash ran at 1.6 M nodes/s, depth 16-25, no time losses, no errors, same checked binary as in the calibration of 21./22.12. There AVG3 scored 37.2 % (230 games, -91 Elo) at the same 10+0.1. Stash uses its clock almost completely (median 0.31 s left, 10 % of its games below 0.03 s), which may cost it something at this short control. Differences: 8 instead of 2 games in parallel, other openings, resign rule. Interim only.
- 20:42 **Owner release for the night 29./30.12., 22:00-09:20: max four CPU workers, no GPU** (external calibration first, then self-play data). NIGHT_CONFIRMED=4. Supervisor restarted with DEADLINE 2027-01-02 09:20; timed night jobs are now possible, but only jobs that state at most N workers (self-test ok; old version in parked/supervisor-20261229.py).
- 900-calib: frozen candidate vs Stash 37 (3421), SF 11 (3564), Obsidian 7.0 (3573), Koivisto 8.0 (3592), PlentyChess 0.3.0 (3593), Arasan 25.3 (3632), SF 12 (3657), SF 17 (3777); 1 CPU values read from the CCRL Blitz list of 25.12.2026. 32 rounds = 512 games, interleaved, fixed in advance, colour pairs, seed 9501.
  Protocol: 2'+1" on an i7-4770K, scaled with the Stockfish 10 bench (4770K 1,917,886 nodes/s, talkchess post 918869, not an official CCRL figure) under the real load of four copies; ponder off, hash 128 MB, 1 thread, 8moves_v3 book (8 moves, CCRL allows 12), own books and learning off. Deviations: no tablebases, adjudication at 6 pawns / dead draw, one tester and machine.
  Files checked by SHA-256. SF 12 is our own build from the official source; Koivisto comes from a third-party repository. Functional test: 16 games, all engines play, no time losses.
- 910-gen4 follows: g3-e04 as teacher, 5,000 nodes, four threads -> data4. One after the other so that the timed games are not disturbed. Evaluation: calib_eval.py.
- 21:35 found while recounting final-stash37: after the Roblox pause fastchess replayed the five open rounds 71-75, so the PGN holds eight games more than counted. Rule (independent of results): for the same round and colours the later game counts; the value with all games is given as well. stash_eval.py added.
- calib_eval.py hardened before the night match (notes from Dotman, issue 57): replayed games dropped by the same rule, pairs keyed by the full 16-ply book line, checks for colours, shared openings and incomplete pairs. Tested on the functional-test PGN; old version in parked/.
- 21:38 **final-stash37: candidate vs Stash 37, 10+0.1, 1,000 games fixed: W700 D252 L48, 82.6 %, +270.6 +/- 20.9, 0 time losses, 0 disconnects.** Recount from the PGN agrees (500 openings, each once per colour; pair bootstrap 250.8..292.0; all 1,008 games in the PGN +271.6). Hashes unchanged. 3421 + 271 = 3692 is arithmetic only, not a CCRL rating.
- 21:41 **OPERATION 3600 V5.1 CLOSED**, report ABSCHLUSSBERICHT.md. Target 3600 on the CCRL scale: open until the external calibration (900-calib, from 22:00) is evaluated. No champion change, no main change.
- 22:00 900-calib started; 22:08 check: factor 0.948 (tc 126.5+1.05) looked low against 1.15 of the test run. Cause measured (speedcheck2.py): free scheduling puts some of the four bench copies on shared cores (1 copy 1.13, 4 copies free 0.95 reproducibly, 4 copies on separate cores 1.10-1.15).
  Stopped at 22:08 with four finished games, which are kept in matches/calib-ccrl-abbruch2200 and not counted; the reason is the speed measurement only, not the results. Bench, speed probes and games now all run with one thread per physical core (mask 0x5555; fastchess resets it at each game start, calib_night.py sets it again within a second). Three functional tests of 16 games, no time losses. Restarted from game 1 with the same seed, engines, rounds and rules.
- 22:41 calibration check: factor 1.084, tc 110.7+0.92; 20 of 512 games, 0 time losses, 0 disconnects, CPU 46 C, masks correct. One of the four bench rounds was 15 % slower (1.77 against 2.05-2.15 M), so the time control has an uncertainty of a few per cent. In the games the engines run 12-17 % faster than in the aborted start (first 50 plies: G3 1.22 against 1.05 M, Stash 1.90 against 1.63 M), which confirms the separate cores. Mean game 4.5 min, expected end about 07:30-08:30, then 910-gen4 until 09:20.
- 29.12. late evening: external code review checked against the source: iteration-abort score/move mismatch confirmed (effect unknown, sample test before the day-1 production); train_a4.py fixed (validation names, new --steps with its own schedule; syntax checked only, GPU test on 30.12.). Follow-up campaign is called Operation 3700.
- 23:04 **handover G3-E04 to Ram Dotman (owner's order, private draft release ram-handover-g3e04-20261229)**: g3-e04.bnn, source 3c6515c8, exclude-all.hex, exclusion update (matches after 10:00, final openings, calibration book), SHA256SUMS; GitHub digests verified, issue 57 informed. Existing files only, no build, calibration not interrupted. Checkpoint not included (not named in the order).
- 23:19 handover part 2 (owner's order): G3 checkpoint step 12000/12948 with AdamW state, final EMA step 12948, architecture/training config, trainer; 12 of 12 GitHub digests verified, issue 57 informed. Owner lets Ram Dotman start cloud research and data production independently after passed checks (cloud only, no main, no champion). Calibration untouched, 50 of 512 games.
- 30.12. 00:08 owner's order: find out whether search reductions create nominal depth without tactical reliability, separate evaluation from search errors, check single internal gains against external engines. diag.py written, logic tested with a stand-in engine only (no extra engine load at night); 000-diag queued for 09:20. Calibration untouched, 91 of 512 games.
- 30.12. 00:17 **owner approved a separate experiment with public Leela data** (max 40 GB; candidate and own data unchanged). Licence ODbL 1.0 checked at the source; one file of 10.81 GB (test80 August 2022) is being downloaded to D:\Blackthink-extern-leela, throttled, SHA-256 check at the end. No conversion at night.
- 30.12. 00:19 leela/leela_conv.cpp (own reader, written from the format description): test on the first blocks of the partial file: 20,000 chains, 1,107,145 positions replayed, 0 illegal moves, score perspective consistent (mean |score+previous| 112 against |score-previous| 190), 59 % usable after our filters (quiet, not in check, not marked by the publisher, below 10,000). Open for the day: score scale against our net, holdout filter, trainer must read in parts (it loads everything into 12 GB video memory, about 300 M rows at most).
- 30.12. 00:30 **owner extended Operation 3700 (audit + external data arms A-D): OP3700-AUDIT.md is the working programme, read it first at 09:22.** Prepared at night, nothing heavy started: default-off options FhKeep/QsThr/TmPrev and GEN_SKIP_STALE in bt-m36/src (syntax check only, NOT built, NOT tested), leela/train_stream.py (reader tested on tiny data, GPU part untested), GPU function tests queued (000-test-steps, 001-test-stream, day only). First by day: build, node-count identity with options off, then the tests.
- Rules from the owner: externally trained nets, data and checkpoints strictly separate; no external labels in the regular line without explicit approval; document negative results on GitHub.
- 30.12. external file complete, size and SHA-256 verified (OK Wed Dec 30 00:32:32     2026 10809713086). Conversion by day only.
- 30.12. 09:40 Operation 3700 started. Calibration finished 09:00: 3536.2 [3520.4, 3552.5], random effects 3539.4 [3510.6, 3568.2], 512 games, 0 faults (MORGENBERICHT-30-12.md). Supervisor restarted with night cap 5 (self-test ok), NIGHT_CONFIRMED=5. Queue: 000-diag; GPU 010-new/011-mix/012-old (24,000 steps each); then 005-export, cmp matches, op37-fix, op37-tmprev; night 910-gen4 with bt_gen8 (GEN_SOFT 3000, hard 24000). The external file is being converted to D:\Blackthink-extern-leela\conv.
- 30.12. 10:00 owner objected to 343 of 512 early decisions (all 181 decisive games, 162 draws). playon.py continues exactly these games to the real end (queue 001-playon, after 000-diag); test with 14 games at 3 % of the time ok, not counted. External and final matches from now on without adjudication.
- 30.12. 10:13 owner gave full technical lead (limits unchanged). Attack inputs BT-A5: train_thr.py, engines/n9 (plain version), parity ok; GPU 041/042 then external pilots 051-053; CPU order in OP3700-AUDIT.md section 9. Next: evaluate thr matches; if >= +15 at fixed nodes write the incremental version.
- 30.12. 10:27 external conversion done: 2.0 bn usable rows of 3.4 bn read (63.7 GB on D:, isolated), 7,570 protected positions excluded, 197 unreadable chains (en passant case, fix before a large run).
- 30.12. 10:36 diagnosis done: selectivity not shown as main cause, 8x nodes hardly help, knowledge of the net limits more. Attack inputs: validation error 8-15 % lower at equal training. engines/n10 = incremental version (node-identical to n9). Queue: playon, export, thr node matches, 005-thr1-time, data matches. GPU 042, 043 (half width), 051-053. Pin builds/benchmarks and trainers to core 0 while playon runs (scratch pin.py).
- 30.12. 11:55 playon done: net change 0 points, calibration stays 3536.2. Attack inputs: +74/+87 at fixed nodes, -16 at 5+0.05 (n10). engines/n11 = narrow rows (THRW) + shared net memory, node-identical. Use cfg/*-n11.json. Prep: THR=1 THRW=.. thr_match.py K. Queues see OP3700-AUDIT.md section 9 end. Next check 13:03.
- 30.12. 12:25 owner: priority narrow attack architecture, Elo per second. engines/n13 = incremental state, int8 kernel, fused sum, any width <= half, skips empty attack kinds (build: scratch bld3.sh; copy in tools). thr4 = width 192. cfg/*-n13.json. Queue: 01021-share, 01022 thr4 time, 0103 thr3 20+0.2, 0104 thr4 vs G3. GPU 055, 0540-0543, 056 (90k steps, decide width before it starts).
- 30.12. 12:55 owner wants several independent strength jumps: OP3700-EXPERIMENTE.md (24 experiments, order, rules). Branch claude/op3700-search, worktree bt-s37, engines/s1 (RepUp, QsChk, LmrLearn; default off). GPU 05401 pawn-king subnet, 05402 uncertainty head, 05403 loss exponent. CPU 0105, 01061-01063. Shared net memory gives no measurable gain: switch default off in the next build. Pin builds to core 0.
- 30.12. 13:05 thr9 (width 128) about 1 % worse than thr4 in validation, time match 01051; thr4 20+0.2 = 01052; 056 set to width 192. Next check 14:12.
- 30.12. 13:17 BT-P first form too slow (table hit rate), compact form pk2 (with attacks) / pk3 (alone) queued 05431/05432, weak_eval 05433. After pk2: finalize_pk.py + parity_pk.py (env as trained, PKATT=1 THR=1 THRW=192 PKH=64,64 PKW=192 PKK=0), engines/p1, match pk2 against thr4 at 5+0.05 (both on engines/p1), clean speed with bench_share.py/bench_par.py and hit rate with engines/pstat2048. thr3 20+0.2: +18.3 +- 20.3. 0104 thr4 vs G3 running.
- 30.12. 14:35 thr4 vs G3 -18.7 +- 14.4 (no external test). Cause: 30 % slower, trained from zero, without --reg 0.0004 that G3 had. New: thr11 = warm start from G3 (train/g3-thr192-init.pt, GPU 05421), match against G3 automatic (01055, prep_match.py); thr12 = fine-tuning on pack-g3; g3cont = control without attacks. 056 stays width 192, all kinds, now with reg; decide start (zero or G3) after thr11. CPU: 01052, thr7-thr4, pow26, thr11-g3, then search tests. Uncertainty head beats a simple table: build the search switch on the chosen net. Next check 15:36.
