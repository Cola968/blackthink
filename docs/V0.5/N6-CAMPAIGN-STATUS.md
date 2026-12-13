# N6 campaign status (auto, read-only monitor)

Updated 2026-12-13 20:03:22 local

- free disk C: 24.2 GiB
- GPU util/mem/temp: 33 %, 2462 MiB, 52.59
- campaign.json present: True

## chain.log (last 12)
```
2026-12-13 16:38:23 calibration {'8': {'wall_s': 82.51600000000326}, '12': {'wall_s': 97.64000000001397}, '16': {'wall_s': 122.01599999997416}} -> workers=8
2026-12-13 16:38:23 pilot5 attempt 1
2026-12-13 16:41:12 superseded: first pilot start (workers=8 via wrong wall-time selection, no teacher params, C_R2 hard-coded) was killed by me; dirs campaign/ and pilot-out/ kept unused. Using n6_teacher_launch from c3659d6.
2026-12-13 16:41:12 chain v3 start; native engine 813196dc3eef
2026-12-13 16:42:13 CPU free (no n5/n6.exe, sprt.py, fastchess, stockfish, candidate.exe)
2026-12-13 16:42:13 calibration {'8': {'wall_s': 82.5, 'raw_train_rows_s': 462.0490594445915}, '12': {'wall_s': 97.6, 'raw_train_rows_s': 586.5446774366525}, '16': {'wall_s': 122.0, 'raw_train_rows_s': 623.2179728800289}} -> workers=16
2026-12-13 16:42:13 teacher launcher dry-run ok (original combo SPRT resolved, H1 replay passed)
2026-12-13 16:43:15 CPU free (no n5/n6.exe, sprt.py, fastchess, stockfish, candidate.exe)
2026-12-13 16:43:15 teacher launch attempt 1
2026-12-13 18:41:18 teacher launch rc=0
2026-12-13 18:41:18 chain end
2026-12-13 18:45:15 CPU free (no n5/n6.exe, sprt.py, fastchess, stockfish, candidate.exe)
```

## pilot5 output (last 8)
```
{"train": 4860638, "validation": 545745, "raw_train_rows_s": 714.834403807997, "games": 67584, "unfinished": 4}
{"train": 4935504, "validation": 554726, "raw_train_rows_s": 714.9298413833857, "games": 68608, "unfinished": 4}
{"train": 5007687, "validation": 564198, "raw_train_rows_s": 714.4790194627324, "games": 69632, "unfinished": 4}
{"status": "raw-quarantine", "target_reached": true, "rows": {"train": 5007687, "validation": 564198}, "unique_train_rows": null, "release_approved": false}
{"checked_games": 512, "total_games": 69632, "scope": "sampled legal trajectories, WDL and record identity/order, not full training approval", "release_approved": false}
{"schema": 1, "format": "BTDATA1", "record_bytes": 32, "status": "quarantine-not-training-approved", "rows": {"train": 4873840, "validation": 553770}, "source_campaign_sha256": "b74962f8c5500ee17b30dadb395b1f3dc2a65ad5d7eb76c00abaf780ef782720", "excluded_keys_sha256": "3ffb8f9f9a664a135c6580d6c7937730aa8a7249f10e5bebd613ba97578c93e8", "duplicates": 144271, "excluded": 4, "release_approved": false}
{"stage": "pilot-broad", "unique_train_rows": 4873840, "goal": 4250000, "pack": "C:\\Users\\astad\\Documents\\Codex\\2026-12-06\\du-bist-f-r-unabh-ngige\\work\\n51-night-2026-12-12\\n6pilot\\pilots\\teacher-43ee459a3707-813196dc3eef\\broad-rawtarget-5000000", "elapsed_s": 7081, "target_source_required": 750000}
{"status": "broad-pilot-ready-targeted-source-pending", "broad_pack": "C:\\Users\\astad\\Documents\\Codex\\2026-12-06\\du-bist-f-r-unabh-ngige\\work\\n51-night-2026-12-12\\n6pilot\\pilots\\teacher-43ee459a3707-813196dc3eef\\broad-rawtarget-5000000", "required_target_unique": 750000, "release_approved": false}
```

No release, deployment, merge or strength claim. Teacher C_R2 is unproven in strength (SPRT vs WDL15 inconclusive).
