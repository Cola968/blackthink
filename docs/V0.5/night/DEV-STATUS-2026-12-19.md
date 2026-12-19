# Dev status (auto, 15 min)

2026-12-19 15:09:34 local. Measurements are local/relative; nothing promoted/released.

- CPU 65% | GPU 9 %, 10.21 W, 49.18 | C: free 71 GB | flags none | ctl9/RUNNING False
- no-progress checks in a row: 1 (alarm at 3)

## orchestrator (auto.log)
```
2026-12-19 14:45:42 external calibration of h512-a11w (full); pairs/opponent 50
2026-12-19 14:45:42 waiting for lease: queued behind ticket cpu_tc of pid 59228 (owner queue6, note 't2-rc-vs-a8f') [requested cpu_tc units 16, waited 0s, stage external-stash-37]
2026-12-19 14:50:46 waiting for lease: queued behind ticket cpu_tc of pid 59228 (owner queue6, note 't2-rc-vs-a8f') [requested cpu_tc units 16, waited 303s, stage external-stash-37]
2026-12-19 14:53:23 orchestrator start pid 28964 champion h512-a11w (full), confirmed baseline h512-a11w
2026-12-19 14:53:23 external calibration of h512-a11w (full); pairs/opponent 50
2026-12-19 14:53:23 waiting for lease cpu_tc: fairness window ends in 736s [requested cpu_tc units 16, waited 0s, stage external-stash-37]
2026-12-19 14:54:08 orchestrator start pid 253192 champion h512-a11w (full), confirmed baseline h512-a11w
2026-12-19 14:54:08 external calibration due (promotions since last external run: 2) but automatic trigger is OFF (auto/ext_calibration.json external_calibration=off); counter kept, request manually with auto/EXTERNAL_NOW
```

## Idle log (GPU idle <10% with cause; tools/n6_idle_log.py)
```
idle-20261219.csv: 222 samples, GPU idle 78 (78 min at 60 s sampling)
  tc_or_lock_holder                    32 min
  gpu_stage_not_gpu                    24 min
  orch_between_stages_or_dead          16 min
  pause_hold                            6 min
```

## Development areas
| Area | Branch | Last commit | Uncommitted files |
|---|---|---|---|
| 1 NNUE (Gen11+) | claude/n6-nnue-repair | 9d72021 5 minutes ago N6: deployed recovery guard, owner-tagged HOLD,  | 3 |
| 2 King Mirroring | claude/n6-king-mirror | 1796ad2 2 hours ago N6: km train runner --use-leases (gpu_train/export | 0 |
| 3 Staged Move Picker | claude/n6-staged-picker | 7e12cfc 5 hours ago Staged move picker (opt-in StagedPicker option, de | 0 |
| 4 Correction History | claude/n6-corr-history | fb29b9f 5 hours ago N6: CorrHist=2/3 (pawn / pawn+non-pawn(+minor) cor | 0 |
| 5 Search (LMRDiv/FutMargin queue3) | claude/n6-search-candidates | 4d00a04 24 hours ago N6: expose FutMargin/SEEQ/SEEC/RazorMargin as UCI | 0 |
| 7 SPSA | claude/n6-spsa | be2001c 5 hours ago N6: SPSA tuner (seeded, checkpoint/resume, dry-run | 0 |
| 6 H768/H1024 | claude/n6-big-nnue | 4521254 5 hours ago N6: runtime hidden size up to 1024 (H512 bit-ident | 3 |
| 8 QA/Perf | claude/n6-qa-perf | 37596ed 5 hours ago N6 QA/perf tooling: regression harness, profiler,  | 0 |
| R Resource mgr | claude/n6-resource-mgr | eb9d911 6 minutes ago N6: overlap economics study (real selfplay/train | 0 |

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
