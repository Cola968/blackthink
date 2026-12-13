# N6 campaign status (auto, read-only monitor)

Updated 2026-12-13 18:17:56 local

- free disk C: 25.1 GiB
- GPU util/mem/temp: 0 %, 2487 MiB, 45.56
- campaign.json present: True

## chain.log (last 12)
```
2026-12-13 16:34:44 calib workers=8 rc=0 wall=83s tail='{"train": 37989, "validation": 3864, "raw_train_rows_s": 462.0490594445915, "games": 512, "unfinished": 0}\n{"status": "raw-quarantine", "target_reached": true, "rows": {"train": 37989, "validation": 3864}, "unique_train_rows": null, "release_approved": false}\n'
2026-12-13 16:36:21 calib workers=12 rc=0 wall=98s tail='{"train": 57052, "validation": 5286, "raw_train_rows_s": 586.5446774366525, "games": 768, "unfinished": 0}\n{"status": "raw-quarantine", "target_reached": true, "rows": {"train": 57052, "validation": 5286}, "unique_train_rows": null, "release_approved": false}\n'
2026-12-13 16:38:23 calib workers=16 rc=0 wall=122s tail='{"train": 75819, "validation": 7418, "raw_train_rows_s": 623.2179728800289, "games": 1024, "unfinished": 0}\n{"status": "raw-quarantine", "target_reached": true, "rows": {"train": 75819, "validation": 7418}, "unique_train_rows": null, "release_approved": false}\n'
2026-12-13 16:38:23 calibration {'8': {'wall_s': 82.51600000000326}, '12': {'wall_s': 97.64000000001397}, '16': {'wall_s': 122.01599999997416}} -> workers=8
2026-12-13 16:38:23 pilot5 attempt 1
2026-12-13 16:41:12 superseded: first pilot start (workers=8 via wrong wall-time selection, no teacher params, C_R2 hard-coded) was killed by me; dirs campaign/ and pilot-out/ kept unused. Using n6_teacher_launch from c3659d6.
2026-12-13 16:41:12 chain v3 start; native engine 813196dc3eef
2026-12-13 16:42:13 CPU free (no n5/n6.exe, sprt.py, fastchess, stockfish, candidate.exe)
2026-12-13 16:42:13 calibration {'8': {'wall_s': 82.5, 'raw_train_rows_s': 462.0490594445915}, '12': {'wall_s': 97.6, 'raw_train_rows_s': 586.5446774366525}, '16': {'wall_s': 122.0, 'raw_train_rows_s': 623.2179728800289}} -> workers=16
2026-12-13 16:42:13 teacher launcher dry-run ok (original combo SPRT resolved, H1 replay passed)
2026-12-13 16:43:15 CPU free (no n5/n6.exe, sprt.py, fastchess, stockfish, candidate.exe)
2026-12-13 16:43:15 teacher launch attempt 1
```

## pilot5 output (last 8)
```
{"train": 3469772, "validation": 385146, "raw_train_rows_s": 704.5439846921245, "games": 48128, "unfinished": 4}
{"train": 3543429, "validation": 393545, "raw_train_rows_s": 704.286336083115, "games": 49152, "unfinished": 4}
{"train": 3615960, "validation": 402389, "raw_train_rows_s": 704.2443177891674, "games": 50176, "unfinished": 4}
{"train": 3689979, "validation": 410708, "raw_train_rows_s": 704.7619383412509, "games": 51200, "unfinished": 4}
{"train": 3762049, "validation": 421026, "raw_train_rows_s": 705.301294207251, "games": 52224, "unfinished": 4}
{"train": 3836886, "validation": 429003, "raw_train_rows_s": 706.3581476684088, "games": 53248, "unfinished": 4}
{"train": 3908800, "validation": 436996, "raw_train_rows_s": 706.9939568738419, "games": 54272, "unfinished": 4}
{"train": 3982602, "validation": 446697, "raw_train_rows_s": 707.5865912321723, "games": 55296, "unfinished": 4}
```

No release, deployment, merge or strength claim. Teacher C_R2 is unproven in strength (SPRT vs WDL15 inconclusive).
