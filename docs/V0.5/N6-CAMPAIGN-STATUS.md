# N6 campaign status (auto, read-only monitor)

Updated 2026-12-13 18:33:00 local

- free disk C: 25.1 GiB
- GPU util/mem/temp: 0 %, 2431 MiB, 44.77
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
{"train": 4130080, "validation": 462849, "raw_train_rows_s": 709.3270014192378, "games": 57344, "unfinished": 4}
{"train": 4200439, "validation": 471529, "raw_train_rows_s": 709.4797621039895, "games": 58368, "unfinished": 4}
{"train": 4275226, "validation": 481156, "raw_train_rows_s": 710.5267673685057, "games": 59392, "unfinished": 4}
{"train": 4347019, "validation": 490021, "raw_train_rows_s": 711.1074941581953, "games": 60416, "unfinished": 4}
{"train": 4418876, "validation": 498672, "raw_train_rows_s": 711.7001625690392, "games": 61440, "unfinished": 4}
{"train": 4493024, "validation": 507312, "raw_train_rows_s": 712.4320464830042, "games": 62464, "unfinished": 4}
{"train": 4568918, "validation": 513896, "raw_train_rows_s": 713.3745688409297, "games": 63488, "unfinished": 4}
{"train": 4642984, "validation": 520763, "raw_train_rows_s": 713.9290917615994, "games": 64512, "unfinished": 4}
```

No release, deployment, merge or strength claim. Teacher C_R2 is unproven in strength (SPRT vs WDL15 inconclusive).
