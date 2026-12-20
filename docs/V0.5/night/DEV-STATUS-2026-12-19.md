# Dev status (auto, 15 min)

2026-12-20 19:19:36 local. Measurements are local/relative; nothing promoted/released.

- CPU 100% | GPU 21 %, 42.49 W, 57.75 | C: free 61 GB | flags none | ctl9/RUNNING False
- no-progress checks in a row: 5 (alarm at 3)

## orchestrator (auto.log)
```
2026-12-20 17:42:59 waiting for lease gpu_train held by pid 186344 (owner n7a_chain, note 'N7-A training h512-n7a-g13', cmd '"C:\\Users\\astad\\Documents\\Codex\\2026-12-06\\du-bist-f-r-unabh-ngige\\work\\python\\cpython-3.12.16-windows-x86_64-none\\python.exe" C:\\Users\\astad\\Documents\\Codex\\20') [requested selfplay units 12, waited 0s, stage selfplay-14]
2026-12-20 17:46:43 orchestrator start pid 200596 champion h512-a13c0 (full), confirmed baseline h512-a13c0
2026-12-20 17:46:44 waiting for lease gpu_train held by pid 186344 (owner n7a_chain, note 'N7-A training h512-n7a-g13', cmd '"C:\\Users\\astad\\Documents\\Codex\\2026-12-06\\du-bist-f-r-unabh-ngige\\work\\python\\cpython-3.12.16-windows-x86_64-none\\python.exe" C:\\Users\\astad\\Documents\\Codex\\20') [requested selfplay units 12, waited 0s, stage selfplay-14]
2026-12-20 17:48:58 orchestrator start pid 70756 champion h512-a13c0 (full), confirmed baseline h512-a13c0
2026-12-20 17:49:01 waiting for lease three-way held by pid 0 (owner None, note 'pilot rule: no simultaneous selfplay + fixed-node/Codex tests + GPU training', cmd 'pilot rule: no simultaneous selfplay + fixed-node/Codex tests + GPU training') [requested selfplay units 8, waited 0s, stage selfplay-14]
2026-12-20 17:54:06 waiting for lease three-way held by pid 0 (owner None, note 'pilot rule: no simultaneous selfplay + fixed-node/Codex tests + GPU training', cmd 'pilot rule: no simultaneous selfplay + fixed-node/Codex tests + GPU training') [requested selfplay units 8, waited 305s, stage selfplay-14]
2026-12-20 17:59:11 waiting for lease three-way held by pid 0 (owner None, note 'pilot rule: no simultaneous selfplay + fixed-node/Codex tests + GPU training', cmd 'pilot rule: no simultaneous selfplay + fixed-node/Codex tests + GPU training') [requested selfplay units 8, waited 609s, stage selfplay-14]
2026-12-20 18:01:37 lease selfplay granted to selfplay-14 after 756s
```

## Idle log (GPU idle <10% with cause; tools/n6_idle_log.py)
```
idle-20261220.csv: 1127 samples, GPU idle 779 (779 min at 60 s sampling)
  tc_or_lock_holder                   499 min
  pause_hold                          238 min
  gpu_stage_not_gpu                    41 min
  orch_between_stages_or_dead           1 min
```

## Development areas
| Area | Branch | Last commit | Uncommitted files |
|---|---|---|---|
| 1 NNUE (Gen11+) | claude/n6-nnue-repair | 5059f327 5 minutes ago Gen14 mirror chain (waits for unchanged c0 cont | 0 |
| 2 King Mirroring | claude/n6-king-mirror | 1796ad27 30 hours ago N6: km train runner --use-leases (gpu_train/expo | 0 |
| 3 Staged Move Picker | claude/n6-staged-picker | 7e12cfcb 33 hours ago Staged move picker (opt-in StagedPicker option,  | 0 |
| 4 Correction History | claude/n6-corr-history | fb29b9f5 33 hours ago N6: CorrHist=2/3 (pawn / pawn+non-pawn(+minor) c | 0 |
| 5 Search (LMRDiv/FutMargin queue3) | claude/n6-search-candidates | 4d00a048 2 days ago N6: expose FutMargin/SEEQ/SEEC/RazorMargin as UCI  | 0 |
| 7 SPSA | claude/n6-spsa | be2001cb 33 hours ago N6: SPSA tuner (seeded, checkpoint/resume, dry-r | 0 |
| 6 H768/H1024 | claude/n6-big-nnue | 45212541 33 hours ago N6: runtime hidden size up to 1024 (H512 bit-ide | 3 |
| 8 QA/Perf | claude/n6-qa-perf | 37596ed3 33 hours ago N6 QA/perf tooling: regression harness, profiler | 0 |
| R Resource mgr | claude/n6-resource-mgr | aa44b066 25 hours ago Overlap pilot (24 h): lease policy window + 3-wa | 1 |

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
