# N6 campaign status (auto, read-only monitor)

Updated 2026-12-13 18:02:52 local

- free disk C: 25.2 GiB
- GPU util/mem/temp: 0 %, 2728 MiB, 49.50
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
{"train": 2811698, "validation": 311162, "raw_train_rows_s": 704.2322634741444, "games": 38912, "unfinished": 3}
{"train": 2884447, "validation": 319211, "raw_train_rows_s": 704.5946508121765, "games": 39936, "unfinished": 3}
{"train": 2954876, "validation": 327269, "raw_train_rows_s": 704.3950657584256, "games": 40960, "unfinished": 3}
{"train": 3028032, "validation": 335239, "raw_train_rows_s": 704.6842937315976, "games": 41984, "unfinished": 3}
{"train": 3100769, "validation": 345155, "raw_train_rows_s": 703.5570236020553, "games": 43008, "unfinished": 3}
{"train": 3174606, "validation": 353698, "raw_train_rows_s": 703.9533273752792, "games": 44032, "unfinished": 3}
{"train": 3250666, "validation": 361012, "raw_train_rows_s": 704.8082458388609, "games": 45056, "unfinished": 3}
{"train": 3325078, "validation": 368759, "raw_train_rows_s": 705.3526010425783, "games": 46080, "unfinished": 3}
```

No release, deployment, merge or strength claim. Teacher C_R2 is unproven in strength (SPRT vs WDL15 inconclusive).
