# N6 campaign status (auto, read-only monitor)

Updated 2026-12-14 05:08:13 local

- free disk C: 21.3 GiB
- GPU util/mem/temp: 0 %, 1732 MiB, 43.73
- campaign.json present: True
- finished chunks (64 games each): 5760
- metrics: (missing)

## chain25m.log (last 14)
```
2026-12-14 04:54:43 pack -> /c/Users/astad/Documents/Codex/2026-12-06/du-bist-f-r-unabh-ngige/work/n51-night-2026-12-12/n6pilot/pilots/teacher-43ee459a3707-813196dc3eef/broad-25m-try1
{"schema": 1, "format": "BTDATA1", "record_bytes": 32, "status": "quarantine-not-training-approved", "rows": {"train": 25108039, "validation": 2849078}, "source_campaign_sha256": "b74962f8c5500ee17b30dadb395b1f3dc2a65ad5d7eb76c00abaf780ef782720", "excluded_keys_sha256": "3ffb8f9f9a664a135c6580d6c7937730aa8a7249f10e5bebd613ba97578c93e8", "duplicates": 1024662, "excluded": 29, "release_approved": false}
Traceback (most recent call last):
  File "<string>", line 1, in <module>
FileNotFoundError: [Errno 2] No such file or directory: '/c/Users/astad/Documents/Codex/2026-12-06/du-bist-f-r-unabh-ngige/work/n51-night-2026-12-12/n6pilot/pilots/teacher-43ee459a3707-813196dc3eef/broad-25m-try1/manifest.json'
2026-12-14 04:57:42 unique train rows 
../n51-night-2026-12-12/n6pilot/chain25m.sh: line 18: [: : integer expression expected
2026-12-14 04:57:42 datagen raw target 52450000 (try 2)
{"train": 26139820, "validation": 2923318, "raw_train_rows_s": 767.0406026672308, "games": 363520, "unfinished": 15}
{"train": 26212223, "validation": 2932251, "raw_train_rows_s": 765.3092244694061, "games": 364544, "unfinished": 15}
{"train": 26286243, "validation": 2940523, "raw_train_rows_s": 766.7378087814666, "games": 365568, "unfinished": 15}
{"train": 26360147, "validation": 2947733, "raw_train_rows_s": 769.0222333304162, "games": 366592, "unfinished": 15}
{"train": 26433528, "validation": 2955850, "raw_train_rows_s": 769.5428405083295, "games": 367616, "unfinished": 15}
{"train": 26507705, "validation": 2963552, "raw_train_rows_s": 768.837184575098, "games": 368640, "unfinished": 15}
```

No release, deployment, merge or strength claim. Teacher C_R2 is unproven in strength (SPRT vs WDL15 inconclusive).
