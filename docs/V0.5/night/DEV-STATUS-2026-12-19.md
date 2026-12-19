# Dev status (auto, 15 min)

2026-12-19 12:53:44 local. Measurements are local/relative; nothing promoted/released.

- CPU 26% | GPU 86 %, 121.26 W, 76.16 | C: free 71 GB | flags ['PAUSE'] | ctl9/RUNNING False
- no-progress checks in a row: 1 (alarm at 3)

## orchestrator (auto.log)
```
2026-12-19 10:09:28 sprt-fixed-h512-a11 exit 0
2026-12-19 10:09:30 gen 11: REJECTED h512-a11: fixed-node SPRT H0; champion stays h512-a10w
2026-12-19 10:30:31 train-h512-a11w exit 0
2026-12-19 12:07:28 export-h512-a11w exit 0
2026-12-19 12:14:08 sprt-fixed-h512-a11w exit 0
2026-12-19 12:25:49 sprt-stc-h512-a11w exit 0
2026-12-19 12:25:53 gen 11: PROMOTED (provisional) h512-a11w over h512-a10w
2026-12-19 12:33:53 long-confirm-h512-a11w exit 0
```

## Idle log (GPU idle <10% with cause; tools/n6_idle_log.py)
```
idle-20261219.csv: 89 samples, GPU idle 11 (11 min at 60 s sampling)
  gpu_stage_not_gpu                    11 min
```

## Development areas
| Area | Branch | Last commit | Uncommitted files |
|---|---|---|---|
| 1 NNUE (Gen11+) | claude/n6-nnue-repair | 2b910f7 12 minutes ago N6: midday results 2026-12-19 (search candidate | 7 |
| 2 King Mirroring | claude/n6-king-mirror | bf51c8a 2 hours ago N6: king-mirror H512 training experiment orchestra | 0 |
| 3 Staged Move Picker | claude/n6-staged-picker | 7e12cfc 2 hours ago Staged move picker (opt-in StagedPicker option, de | 0 |
| 4 Correction History | claude/n6-corr-history | fb29b9f 2 hours ago N6: CorrHist=2/3 (pawn / pawn+non-pawn(+minor) cor | 0 |
| 5 Search (LMRDiv/FutMargin queue3) | claude/n6-search-candidates | 4d00a04 22 hours ago N6: expose FutMargin/SEEQ/SEEC/RazorMargin as UCI | 0 |
| 7 SPSA | claude/n6-spsa | be2001c 2 hours ago N6: SPSA tuner (seeded, checkpoint/resume, dry-run | 0 |
| 6 H768/H1024 | claude/n6-big-nnue | 4521254 2 hours ago N6: runtime hidden size up to 1024 (H512 bit-ident | 3 |
| 8 QA/Perf | claude/n6-qa-perf | 37596ed 2 hours ago N6 QA/perf tooling: regression harness, profiler,  | 0 |
| R Resource mgr | claude/n6-resource-mgr | 784ce43 12 minutes ago N6: lease-integrated orchestrator/watchdog/queu | 0 |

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
