# Dev status (auto, 15 min)

2026-12-19 11:23:09 local. Measurements are local/relative; nothing promoted/released.

- CPU 54% | GPU 39 %, 15.86 W, 50.78 | C: free 71 GB | flags none | ctl9/RUNNING True
- no-progress checks in a row: 0 (alarm at 3)

## orchestrator (auto.log)
```
2026-12-18 22:06:45 qc-11 exit 0
2026-12-18 22:06:47 gen 11 data: {'train_rows': 11358151, 'val_rows': 1272973, 'excluded_or_duplicate': 319054, 'dup_share': 0.0255, 'score_abs_median': 219, 'share_abs_lt100': 0.286, 'share_abs_gt600': 0.167, 'score_mean': 1.9}
2026-12-18 22:48:52 train-h512-a11 exit 0
2026-12-19 09:00:33 orchestrator start pid 163520 champion h512-a10w (provisional), confirmed baseline h512-a8f
2026-12-19 10:07:58 export-h512-a11 exit 0
2026-12-19 10:09:28 sprt-fixed-h512-a11 exit 0
2026-12-19 10:09:30 gen 11: REJECTED h512-a11: fixed-node SPRT H0; champion stays h512-a10w
2026-12-19 10:30:31 train-h512-a11w exit 0
```

## Idle log (GPU idle <10% with cause; tools/n6_idle_log.py)
```
idle-20261219.csv: 1 samples, GPU idle 0 (0 min at 60 s sampling)
```

## Development areas
| Area | Branch | Last commit | Uncommitted files |
|---|---|---|---|
| 1 NNUE (Gen11+) | claude/n6-nnue-repair | e4543a1 4 minutes ago N6: FutMargin=85 fixed-node vs TC discordance an | 7 |
| 2 King Mirroring | claude/n6-king-mirror | bf51c8a 63 seconds ago N6: king-mirror H512 training experiment orches | 0 |
| 3 Staged Move Picker | claude/n6-staged-picker | 7e12cfc 52 minutes ago Staged move picker (opt-in StagedPicker option, | 0 |
| 4 Correction History | claude/n6-corr-history | fb29b9f 55 minutes ago N6: CorrHist=2/3 (pawn / pawn+non-pawn(+minor)  | 0 |
| 5 Search (LMRDiv/FutMargin queue3) | claude/n6-search-candidates | 4d00a04 20 hours ago N6: expose FutMargin/SEEQ/SEEC/RazorMargin as UCI | 0 |
| 7 SPSA | claude/n6-spsa | be2001c 56 minutes ago N6: SPSA tuner (seeded, checkpoint/resume, dry- | 0 |
| 6 H768/H1024 | claude/n6-big-nnue | 4521254 51 minutes ago N6: runtime hidden size up to 1024 (H512 bit-id | 3 |
| 8 QA/Perf | claude/n6-qa-perf | 37596ed 44 minutes ago N6 QA/perf tooling: regression harness, profile | 0 |
| R Resource mgr | claude/n6-resource-mgr | 052762f 46 seconds ago N6: lease-based resource manager (n6_leases), i | 0 |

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
