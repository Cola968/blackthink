# N6 campaign status (auto, read-only monitor)

Updated 2026-12-13 17:17:41 local

- free disk C: 27.4 GiB
- GPU util/mem/temp: 3 %, 1697 MiB, 49.23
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
{"train": 812585, "validation": 92504, "raw_train_rows_s": 664.505935247513, "games": 11264, "unfinished": 1}
{"train": 884013, "validation": 101045, "raw_train_rows_s": 663.7374047992805, "games": 12288, "unfinished": 1}
{"train": 956673, "validation": 110351, "raw_train_rows_s": 665.0996565093557, "games": 13312, "unfinished": 1}
{"train": 1033224, "validation": 117153, "raw_train_rows_s": 666.9416022553356, "games": 14336, "unfinished": 1}
{"train": 1107788, "validation": 124303, "raw_train_rows_s": 668.3901560762948, "games": 15360, "unfinished": 1}
{"train": 1181791, "validation": 131708, "raw_train_rows_s": 668.6486483387199, "games": 16384, "unfinished": 1}
{"train": 1257939, "validation": 139259, "raw_train_rows_s": 670.415252668179, "games": 17408, "unfinished": 2}
{"train": 1331714, "validation": 147252, "raw_train_rows_s": 672.7831683659448, "games": 18432, "unfinished": 2}
```

No release, deployment, merge or strength claim. Teacher C_R2 is unproven in strength (SPRT vs WDL15 inconclusive).
