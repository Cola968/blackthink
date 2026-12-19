# Dev status (auto, 15 min)

2026-12-19 14:24:17 local. Measurements are local/relative; nothing promoted/released.

- CPU 69% | GPU 25 %, 38.38 W, 55.99 | C: free 71 GB | flags ['PAUSE'] | ctl9/RUNNING True
- no-progress checks in a row: 1 (alarm at 3)

## orchestrator (auto.log)
```
2026-12-19 13:26:51 waiting for lease cpu_tc held by pid 59228 (owner queue6, note 't1-a11w-vs-a10w', cmd '"C:\\Users\\astad\\Documents\\Codex\\2026-12-06\\du-bist-f-r-unabh-ngige\\work\\python\\cpython-3.12.16-windows-x86_64-none\\python.exe" -u C:\\Users\\astad\\Documents\\Codex') [requested selfplay units 8, waited 1214s, stage selfplay-12]
2026-12-19 13:31:55 waiting for lease cpu_tc held by pid 59228 (owner queue6, note 't1-a11w-vs-a10w', cmd '"C:\\Users\\astad\\Documents\\Codex\\2026-12-06\\du-bist-f-r-unabh-ngige\\work\\python\\cpython-3.12.16-windows-x86_64-none\\python.exe" -u C:\\Users\\astad\\Documents\\Codex') [requested selfplay units 8, waited 1518s, stage selfplay-12]
2026-12-19 13:36:59 waiting for lease cpu_tc held by pid 59228 (owner queue6, note 't1-a11w-vs-a10w', cmd '"C:\\Users\\astad\\Documents\\Codex\\2026-12-06\\du-bist-f-r-unabh-ngige\\work\\python\\cpython-3.12.16-windows-x86_64-none\\python.exe" -u C:\\Users\\astad\\Documents\\Codex') [requested selfplay units 8, waited 1822s, stage selfplay-12]
2026-12-19 13:42:04 waiting for lease cpu_tc held by pid 59228 (owner queue6, note 't1-a11w-vs-a10w', cmd '"C:\\Users\\astad\\Documents\\Codex\\2026-12-06\\du-bist-f-r-unabh-ngige\\work\\python\\cpython-3.12.16-windows-x86_64-none\\python.exe" -u C:\\Users\\astad\\Documents\\Codex') [requested selfplay units 8, waited 2127s, stage selfplay-12]
2026-12-19 13:47:07 waiting for lease cpu_tc held by pid 59228 (owner queue6, note 't1-a11w-vs-a10w', cmd '"C:\\Users\\astad\\Documents\\Codex\\2026-12-06\\du-bist-f-r-unabh-ngige\\work\\python\\cpython-3.12.16-windows-x86_64-none\\python.exe" -u C:\\Users\\astad\\Documents\\Codex') [requested selfplay units 8, waited 2430s, stage selfplay-12]
2026-12-19 13:52:11 waiting for lease cpu_tc held by pid 59228 (owner queue6, note 't1-a11w-vs-a10w', cmd '"C:\\Users\\astad\\Documents\\Codex\\2026-12-06\\du-bist-f-r-unabh-ngige\\work\\python\\cpython-3.12.16-windows-x86_64-none\\python.exe" -u C:\\Users\\astad\\Documents\\Codex') [requested selfplay units 8, waited 2734s, stage selfplay-12]
2026-12-19 13:55:34 orchestrator start pid 240524 champion h512-a11w (full), confirmed baseline h512-a11w
2026-12-19 13:59:29 orchestrator start pid 223536 champion h512-a11w (full), confirmed baseline h512-a11w
```

## Idle log (GPU idle <10% with cause; tools/n6_idle_log.py)
```
idle-20261219.csv: 177 samples, GPU idle 69 (69 min at 60 s sampling)
  tc_or_lock_holder                    32 min
  orch_between_stages_or_dead          16 min
  gpu_stage_not_gpu                    15 min
  pause_hold                            6 min
```

## Development areas
| Area | Branch | Last commit | Uncommitted files |
|---|---|---|---|
| 1 NNUE (Gen11+) | claude/n6-nnue-repair | cf56d72 15 minutes ago N6 dev status | 12 |
| 2 King Mirroring | claude/n6-king-mirror | 1796ad2 57 minutes ago N6: km train runner --use-leases (gpu_train/exp | 0 |
| 3 Staged Move Picker | claude/n6-staged-picker | 7e12cfc 4 hours ago Staged move picker (opt-in StagedPicker option, de | 0 |
| 4 Correction History | claude/n6-corr-history | fb29b9f 4 hours ago N6: CorrHist=2/3 (pawn / pawn+non-pawn(+minor) cor | 0 |
| 5 Search (LMRDiv/FutMargin queue3) | claude/n6-search-candidates | 4d00a04 23 hours ago N6: expose FutMargin/SEEQ/SEEC/RazorMargin as UCI | 0 |
| 7 SPSA | claude/n6-spsa | be2001c 4 hours ago N6: SPSA tuner (seeded, checkpoint/resume, dry-run | 0 |
| 6 H768/H1024 | claude/n6-big-nnue | 4521254 4 hours ago N6: runtime hidden size up to 1024 (H512 bit-ident | 3 |
| 8 QA/Perf | claude/n6-qa-perf | 37596ed 4 hours ago N6 QA/perf tooling: regression harness, profiler,  | 0 |
| R Resource mgr | claude/n6-resource-mgr | d61df3d 25 minutes ago N6: GPU/CPU overlap policy in lease manager (be | 0 |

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
