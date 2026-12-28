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
| spsa1 | 60 search constants, 3+0.03, 11000 pairs, net AVG3 | running | |
| h768-all | H768 warm start, all 125.7 M own positions, 22 epochs, lr 7e-4 | running | |

## Plan
1. spsa1 -> build n5 -> timed match vs n4 and vs baseline
2. h768-all vs AVG3 in the same engine, timed match
3. 18:00-22:00 new data with bt_gen (new engine); 29.12. 09:20 train on old + new data; afternoon A/B tests
4. **29.12. from 16:30: final independent match candidate vs baseline** (10+0.1, 8 workers, openings-final-3000, unused seeds), then 60 s test; no new hypotheses after 16:00
