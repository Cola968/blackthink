# N6 campaign status (auto, read-only monitor)

Updated 2026-12-13 17:32:45 local

- free disk C: 25.3 GiB
- GPU util/mem/temp: 0 %, 1729 MiB, 44.90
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
{"train": 1477162, "validation": 164861, "raw_train_rows_s": 677.1555815959083, "games": 20480, "unfinished": 2}
{"train": 1552181, "validation": 171435, "raw_train_rows_s": 678.4687066657582, "games": 21504, "unfinished": 3}
{"train": 1627360, "validation": 180076, "raw_train_rows_s": 678.6889681204987, "games": 22528, "unfinished": 3}
{"train": 1701245, "validation": 187028, "raw_train_rows_s": 681.8392834931459, "games": 23552, "unfinished": 3}
{"train": 1774178, "validation": 196690, "raw_train_rows_s": 683.9486160946258, "games": 24576, "unfinished": 3}
{"train": 1847736, "validation": 204069, "raw_train_rows_s": 685.8708721799737, "games": 25600, "unfinished": 3}
{"train": 1923131, "validation": 212060, "raw_train_rows_s": 687.6311529299637, "games": 26624, "unfinished": 3}
{"train": 1996263, "validation": 220757, "raw_train_rows_s": 689.4796964205362, "games": 27648, "unfinished": 3}
```

No release, deployment, merge or strength claim. Teacher C_R2 is unproven in strength (SPRT vs WDL15 inconclusive).
