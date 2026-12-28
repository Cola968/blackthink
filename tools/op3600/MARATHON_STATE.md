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
- Quiet night profile: NOT confirmed by the owner -> all compute pauses 22:00-09:20 unless C/NIGHT_CONFIRMED contains a number <= 4 (written only after the owner's word)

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
| tuned-a4 | rounded spsa1 values as UCI options vs defaults, same binary n6a4 and net a4s8-e07, 5+0.05, SPRT 0/5, max 4000, seed 6202 | queued 18:24 | |
| w20-a4s8 | A4 net with 20 % game result (epoch 7) vs a4s8-e07, same binary, 5+0.05, SPRT 0/5, max 3000, seed 6303 | queued 18:24 | |
| h768-all | H768 warm start, all 125.7 M own positions, 22 epochs, lr 7e-4 | stopped after epoch 4 in favour of a4-768; CPU sample loss 0.003013 (AVG3 0.003041) | PARKED |
| a4-768 | new BT-A4 net (pairwise, 16-32-1), 30 epochs, finished 16:38 | OVERFITTED: EMA validation best at epoch 4 (v14 0.002777, v16 0.002935), epoch 30 0.002896/0.003044, training loss 0.0019. Epoch 4 exported (engines/a4-768-e04.bnn c2d4732a..., nonzero groups 0.605), parity max 1.0 cp | DONE |
| a4s8 | same recipe, 8 epochs, finished 17:32 | best EMA epoch 7: v14 0.002734, v16 0.002891 (a4-768 epoch 4: 0.002777/0.002935); exported engines/a4s8-e07.bnn aa9a4245..., parity checked | DONE |
| a4s8-wdl20 | as a4s8, target 80 % score + 20 % game result; validation loss is not comparable, only a match decides | finished 18:16, epoch 7 exported, parity max 1.0 cp | DONE |
| a4e4-avg | A4 epoch 4 vs AVG3 | replaced before its start by a4s8-avg | NOT RUN |
| a4s8-avg | A4 a4s8 epoch 7 (n6a4) vs AVG3 (n6avg), same source 800cbb8a, each build with the PGO profile of its own architecture, 5+0.05, SPRT 0/10, max 4000 games, seed 6101 | 1044 games W323 L269 D452, +18.0 +-12.9 (LOS 99.7 %), SPRT H1 accepted, 0 forfeits; estimate biased upwards by early stopping, one time control only | PASSED (SPRT) |
| a4s8-h512 | as a4s8 with 512 instead of 768 neurons (faster, fewer parameters), 8 epochs | queued 18:24 on the GPU | |
| night data | night/ = n6a4 bt_gen + a4s8-e07; test 30,526 positions in 20.6 s with 4 threads, 98.6 % unique, score/result correlation 0.742 | runs only in the loudness test and after the owner's release | READY |
| bt_gen | test 60,519 training records | 0 excluded positions, 98.9 % unique placements | OK |

## Plan
1. spsa1 -> build n5 -> timed match vs n4 and vs baseline
2. a4-768 vs AVG3 in the same engine, timed match
3. 18:00-22:00 new data with bt_gen (new engine); 29.12. 09:20 train on old + new data; afternoon A/B tests
4. **29.12. from 16:30: final independent match candidate vs baseline** (10+0.1, 8 workers, openings-final-3000, unused seeds), then 60 s test; no new hypotheses after 16:00
