# Dev status (auto, 15 min)

2026-12-19 21:26:56 local. Measurements are local/relative; nothing promoted/released.

- CPU 94% | GPU 10 %, 7.91 W, 50.16 | C: free 65 GB | flags none | ctl9/RUNNING False
- no-progress checks in a row: 0 (alarm at 3)

## orchestrator (auto.log)
```
2026-12-19 20:35:56 train-h512-a12v3 exit 0
2026-12-19 20:37:47 export-h512-a12v3 exit 0
2026-12-19 20:43:37 sprt-fixed-h512-a12v3 exit 0
2026-12-19 20:43:39 gen 12: REJECTED h512-a12v3: fixed-node SPRT H0; champion stays h512-a12c0
2026-12-19 20:43:39 gen 13: teacher h512-a12c0 variant 0 {'epochs': 12, 'lr': 0.0003, 'prev': 1, 'games': 200000, 'nodes': 2500}
2026-12-19 21:18:43 recorded child pid 247772 (selfplay-13) is already gone
2026-12-19 21:18:43 orchestrator start pid 183520 champion h512-a12c0 (provisional), confirmed baseline h512-a11w
2026-12-19 21:18:49 removed stale lock of own killed supervisor sp-auto-13
```

## Idle log (GPU idle <10% with cause; tools/n6_idle_log.py)
```
idle-20261219.csv: 589 samples, GPU idle 212 (212 min at 60 s sampling)
  gpu_stage_not_gpu                   124 min
  tc_or_lock_holder                    33 min
  waiting_for_lease                    28 min
  orch_between_stages_or_dead          16 min
  pause_hold                           11 min
```

## Development areas
| Area | Branch | Last commit | Uncommitted files |
|---|---|---|---|
| 1 NNUE (Gen11+) | claude/n6-nnue-repair | ff2efa9 10 minutes ago Release plan v2: release combination 881f+A11W, | 3 |
| 2 King Mirroring | claude/n6-king-mirror | 1796ad2 8 hours ago N6: km train runner --use-leases (gpu_train/export | 0 |
| 3 Staged Move Picker | claude/n6-staged-picker | 7e12cfc 11 hours ago Staged move picker (opt-in StagedPicker option, d | 0 |
| 4 Correction History | claude/n6-corr-history | fb29b9f 11 hours ago N6: CorrHist=2/3 (pawn / pawn+non-pawn(+minor) co | 0 |
| 5 Search (LMRDiv/FutMargin queue3) | claude/n6-search-candidates | 4d00a04 30 hours ago N6: expose FutMargin/SEEQ/SEEC/RazorMargin as UCI | 0 |
| 7 SPSA | claude/n6-spsa | be2001c 11 hours ago N6: SPSA tuner (seeded, checkpoint/resume, dry-ru | 0 |
| 6 H768/H1024 | claude/n6-big-nnue | 4521254 11 hours ago N6: runtime hidden size up to 1024 (H512 bit-iden | 3 |
| 8 QA/Perf | claude/n6-qa-perf | 37596ed 11 hours ago N6 QA/perf tooling: regression harness, profiler, | 0 |
| R Resource mgr | claude/n6-resource-mgr | aa44b06 3 hours ago Overlap pilot (24 h): lease policy window + 3-way  | 1 |

Agents (sonnet, own worktrees, correctness only, no SPRT/GPU): 2 King Mirroring, 3 Staged Picker, 4 Corr History, 7 SPSA - started 2026-12-19 ~10:25. Areas 6 (H768/H1024 analysis) and 8 (profiling/QA) queued until an agent finishes (capacity/cost). Area 1 = orchestrator chain Gen11 (a11 rejected 10:09; W/F variants running), Area 5 = queue3 (LMRDiv=175, FutMargin=85 on A10W+Singular, fixed-node then 10+0.1).

## queue3 (LMRDiv/FutMargin on A10W+Singular)
```
2026-12-19 10:10:50 start fixed-lmr175
2026-12-19 10:17:54 done fixed-lmr175: INCONCLUSIVE final: pairs  400 games  800  W/D/L 162/516/122  penta [10, 76, 194, 104, 16]  Elo +17.4 [+3.1, +31.7]  LLR +2.80 (-2.94, 2.94)  forfeits c/b 0/0
2026-12-19 10:17:54 start fixed-fut85
2026-12-19 10:23:32 done fixed-fut85: H1 final: pairs  306 games  612  W/D/L 136/378/98  penta [8, 57, 142, 87, 12]  Elo +21.6 [+5.1, +38.2]  LLR +2.99 (-2.94, 2.94)  forfeits c/b 0/0
2026-12-19 10:23:32 start tc-fut85
2026-12-19 10:46:00 done tc-fut85: H0 final: pairs   98 games  196  W/D/L 21/144/31  penta [1, 23, 59, 15, 0]  Elo -17.7 [-40.1, +4.5]  LLR -2.94 (-2.94, 2.94)  forfeits c/b 0/0
2026-12-19 10:46:00 queue finished
```
