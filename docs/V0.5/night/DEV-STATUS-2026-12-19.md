# Dev status (auto, 15 min)

2026-12-20 17:33:53 local. Measurements are local/relative; nothing promoted/released.

- CPU 65% | GPU 10 %, 17.61 W, 55.38 | C: free 63 GB | flags ['PAUSE'] | ctl9/RUNNING True
- no-progress checks in a row: 23 (alarm at 3)

## orchestrator (auto.log)
```
2026-12-20 10:44:57 sprt-stc-h512-a13c0 exit 0
2026-12-20 10:45:00 gen 13: PROMOTED (provisional) h512-a13c0 over h512-a12c0
2026-12-20 10:53:11 long-confirm-h512-a13c0 exit 0
2026-12-20 11:26:27 train-h512-a13v1 exit 0
2026-12-20 11:28:18 export-h512-a13v1 exit 0
2026-12-20 11:36:38 sprt-fixed-h512-a13v1 exit 0
2026-12-20 11:36:41 gen 13: REJECTED h512-a13v1: fixed-node SPRT H0; champion stays h512-a13c0
2026-12-20 11:43:55 orchestrator start pid 265276 champion h512-a13c0 (full), confirmed baseline h512-a13c0
```

## Idle log (GPU idle <10% with cause; tools/n6_idle_log.py)
```
idle-20261220.csv: 1025 samples, GPU idle 778 (778 min at 60 s sampling)
  tc_or_lock_holder                   499 min
  pause_hold                          238 min
  gpu_stage_not_gpu                    40 min
  orch_between_stages_or_dead           1 min
```

## Development areas
| Area | Branch | Last commit | Uncommitted files |
|---|---|---|---|
| 1 NNUE (Gen11+) | claude/n6-nnue-repair | c7fe8bf6 15 minutes ago Research package builder for ChatGPT, C++ pari | 1 |
| 2 King Mirroring | claude/n6-king-mirror | 1796ad27 28 hours ago N6: km train runner --use-leases (gpu_train/expo | 0 |
| 3 Staged Move Picker | claude/n6-staged-picker | 7e12cfcb 31 hours ago Staged move picker (opt-in StagedPicker option,  | 0 |
| 4 Correction History | claude/n6-corr-history | fb29b9f5 31 hours ago N6: CorrHist=2/3 (pawn / pawn+non-pawn(+minor) c | 0 |
| 5 Search (LMRDiv/FutMargin queue3) | claude/n6-search-candidates | 4d00a048 2 days ago N6: expose FutMargin/SEEQ/SEEC/RazorMargin as UCI  | 0 |
| 7 SPSA | claude/n6-spsa | be2001cb 31 hours ago N6: SPSA tuner (seeded, checkpoint/resume, dry-r | 0 |
| 6 H768/H1024 | claude/n6-big-nnue | 45212541 31 hours ago N6: runtime hidden size up to 1024 (H512 bit-ide | 3 |
| 8 QA/Perf | claude/n6-qa-perf | 37596ed3 31 hours ago N6 QA/perf tooling: regression harness, profiler | 0 |
| R Resource mgr | claude/n6-resource-mgr | aa44b066 23 hours ago Overlap pilot (24 h): lease policy window + 3-wa | 1 |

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
