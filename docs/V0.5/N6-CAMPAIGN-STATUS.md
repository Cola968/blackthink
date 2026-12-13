# N6 campaign status (auto, read-only monitor)

Updated 2026-12-13 17:02:38 local

- free disk C: 27.4 GiB
- GPU util/mem/temp: 39 %, 2291 MiB, 55.52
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
{"train": 222083, "validation": 26139, "raw_train_rows_s": 667.5683799376492, "games": 3072, "unfinished": 0}
{"train": 294482, "validation": 34511, "raw_train_rows_s": 662.0407001299658, "games": 4096, "unfinished": 1}
{"train": 369257, "validation": 43206, "raw_train_rows_s": 658.2691561907219, "games": 5120, "unfinished": 1}
{"train": 442804, "validation": 51952, "raw_train_rows_s": 653.144534533611, "games": 6144, "unfinished": 1}
{"train": 516548, "validation": 60361, "raw_train_rows_s": 658.2872721965165, "games": 7168, "unfinished": 1}
{"train": 590333, "validation": 68063, "raw_train_rows_s": 664.5297908736146, "games": 8192, "unfinished": 1}
{"train": 664218, "validation": 76128, "raw_train_rows_s": 663.5752259458899, "games": 9216, "unfinished": 1}
{"train": 738053, "validation": 84152, "raw_train_rows_s": 661.1642339337506, "games": 10240, "unfinished": 1}
```

No release, deployment, merge or strength claim. Teacher C_R2 is unproven in strength (SPRT vs WDL15 inconclusive).
