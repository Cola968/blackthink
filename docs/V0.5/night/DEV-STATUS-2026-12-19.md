# Dev status (auto, 15 min)

2026-12-19 16:55:16 local. Measurements are local/relative; nothing promoted/released.

- CPU 28% | GPU 93 %, 124.15 W, 76.80 | C: free 69 GB | flags none | ctl9/RUNNING False
- no-progress checks in a row: 0 (alarm at 3)

## orchestrator (auto.log)
```
2026-12-19 14:54:08 external calibration due (promotions since last external run: 2) but automatic trigger is OFF (auto/ext_calibration.json external_calibration=off); counter kept, request manually with auto/EXTERNAL_NOW
2026-12-19 16:19:31 selfplay-12 exit 0
2026-12-19 16:21:15 orchestrator start pid 200280 champion h512-a11w (full), confirmed baseline h512-a11w
2026-12-19 16:21:35 waiting for lease cpu_tc held by pid 66136 (owner n6_interference_bench, cmd '"C:\\Users\\astad\\Documents\\Codex\\2026-12-06\\du-bist-f-r-unabh-ngige\\work\\python\\cpython-3.12.16-windows-x86_64-none\\python.exe" -u C:\\Users\\astad\\Documents\\Codex') [orchestrator gate, waited 0s]
2026-12-19 16:26:36 waiting for lease cpu_tc held by pid 66136 (owner n6_interference_bench, cmd '"C:\\Users\\astad\\Documents\\Codex\\2026-12-06\\du-bist-f-r-unabh-ngige\\work\\python\\cpython-3.12.16-windows-x86_64-none\\python.exe" -u C:\\Users\\astad\\Documents\\Codex') [orchestrator gate, waited 300s]
2026-12-19 16:31:37 waiting for lease cpu_tc held by pid 66136 (owner n6_interference_bench, cmd '"C:\\Users\\astad\\Documents\\Codex\\2026-12-06\\du-bist-f-r-unabh-ngige\\work\\python\\cpython-3.12.16-windows-x86_64-none\\python.exe" -u C:\\Users\\astad\\Documents\\Codex') [orchestrator gate, waited 601s]
2026-12-19 16:47:08 qc-12 exit 0
2026-12-19 16:47:09 gen 12 data: {'train_rows': 11306116, 'val_rows': 1260305, 'excluded_or_duplicate': 299229, 'dup_share': 0.024, 'score_abs_median': 218, 'share_abs_lt100': 0.287, 'share_abs_gt600': 0.166, 'score_mean': 0.7}
```

## Idle log (GPU idle <10% with cause; tools/n6_idle_log.py)
```
idle-20261219.csv: 325 samples, GPU idle 131 (131 min at 60 s sampling)
  gpu_stage_not_gpu                    71 min
  tc_or_lock_holder                    32 min
  orch_between_stages_or_dead          16 min
  pause_hold                           11 min
  waiting_for_lease                     1 min
```

## Development areas
| Area | Branch | Last commit | Uncommitted files |
|---|---|---|---|
| 1 NNUE (Gen11+) | claude/n6-nnue-repair | c87d58b 47 seconds ago N6 Gen-2 auto: gen 12 - STATUS | 4 |
| 2 King Mirroring | claude/n6-king-mirror | 1796ad2 3 hours ago N6: km train runner --use-leases (gpu_train/export | 0 |
| 3 Staged Move Picker | claude/n6-staged-picker | 7e12cfc 6 hours ago Staged move picker (opt-in StagedPicker option, de | 0 |
| 4 Correction History | claude/n6-corr-history | fb29b9f 6 hours ago N6: CorrHist=2/3 (pawn / pawn+non-pawn(+minor) cor | 0 |
| 5 Search (LMRDiv/FutMargin queue3) | claude/n6-search-candidates | 4d00a04 26 hours ago N6: expose FutMargin/SEEQ/SEEC/RazorMargin as UCI | 0 |
| 7 SPSA | claude/n6-spsa | be2001c 6 hours ago N6: SPSA tuner (seeded, checkpoint/resume, dry-run | 0 |
| 6 H768/H1024 | claude/n6-big-nnue | 4521254 6 hours ago N6: runtime hidden size up to 1024 (H512 bit-ident | 3 |
| 8 QA/Perf | claude/n6-qa-perf | 37596ed 6 hours ago N6 QA/perf tooling: regression harness, profiler,  | 0 |
| R Resource mgr | claude/n6-resource-mgr | 82a0c79 33 minutes ago N6: quiet-night mode (owner order 2026-12-19, t | 1 |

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
