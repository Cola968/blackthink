# N6 campaign status (auto, read-only monitor)

Updated 2026-12-13 21:06:25 local

- free disk C: 23.9 GiB
- GPU util/mem/temp: 33 %, 2481 MiB, 56.15
- campaign.json present: True
- finished chunks (64 games each): 1104
- metrics: (missing)

## chain25m.log (last 14)
```
    if __name__=='__main__':main()
                            ^^^^^^
  File "C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work\bt-pilot5\tools\n6_scale100.py", line 347, in main
    elif a.mode=='run':run(a)
                       ^^^^^^
  File "C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work\bt-pilot5\tools\n6_scale100.py", line 126, in run
    lock=a.root/'owner.lock';lock.mkdir()
                             ^^^^^^^^^^^^
  File "C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work\python\cpython-3.12.16-windows-x86_64-none\Lib\pathlib.py", line 1311, in mkdir
    os.mkdir(self, mode)
FileExistsError: [WinError 183] Eine Datei kann nicht erstellt werden, wenn sie bereits vorhanden ist: 'C:\\Users\\astad\\Documents\\Codex\\2026-12-06\\du-bist-f-r-unabh-ngige\\work\\n51-night-2026-12-12\\n6pilot\\campaigns\\teacher-43ee459a3707-813196dc3eef\\owner.lock'
2026-12-13 21:03:41 datagen FAIL
2026-12-13 21:04:34 datagen raw target 26000000 (try 1)
{"train": 5078998, "validation": 574857, "raw_train_rows_s": 674.3325613544507, "games": 70656, "unfinished": 4}
```

No release, deployment, merge or strength claim. Teacher C_R2 is unproven in strength (SPRT vs WDL15 inconclusive).
