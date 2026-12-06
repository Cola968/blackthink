# Blackthink Studio

Optional local spectator dashboard. It launches an independent exhibition match between any two local UCI binaries, shows the current board, live search information (depth, white-relative evaluation, nodes, NPS, PV), move list and evaluation history. The Python process validates every move with python-chess. No changes to the C++ engine or existing SPRT runner.

## Launch

After building Blackthink, from the repository root:

Windows PowerShell:
```powershell
python -m pip install python-chess
python tools/studio.py --white build/blackthink.exe --black build/blackthink.exe --seconds 0.75 --matches-dir docs/test-logs/v0.3/matches --pgn studio-game.pgn
```
Linux:
```sh
python -m pip install python-chess
python tools/studio.py --white build/blackthink --black build/blackthink --seconds 0.75 --matches-dir docs/test-logs/v0.3/matches --pgn studio-game.pgn
```

Open http://127.0.0.1:8765 in a browser. Substitute another installed UCI engine path for either side. Provide the actual executable paths if CMake places binaries in a configuration subdirectory. Ctrl+C stops the server and its own engine processes; the optional PGN is written after the game stops or finishes. `--max-plies 12` limits a test without reporting a false draw.

Fixed move-time exhibitions are not Elo benchmarks. Each engine is configured for one thread and 16 MB hash where supported. Do not run exhibition games concurrently with controlled rating tests or NNUE training. No rated human-game integration.

## Monitor without playing (low overhead)

```sh
python tools/studio.py --matches-dir docs/test-logs/v0.3/matches --training-log training/metrics.jsonl
```

No engine processes are started in this mode, and python-chess is not required. The dashboard polls local files only. Fetch the completed logs using Git separately. It cannot attach to existing cloud games, nor does it automatically download remote logs.

The Elo graph reads completed A-series logs with an actual final line and verdict; all values are relative to V0.2, not absolute or official CCRL ratings. Unfinished and unrelated B-series logs are excluded.

The future NNUE trainer can append one newline-terminated UTF-8 JSON object per logged checkpoint or update. Example schema (illustrative, not training results):

```json
{"step": 100, "epoch": 1, "positions": 819200, "loss": 0.31, "val_loss": 0.34, "checkpoint": "nnue-100"}
```

Only step is mandatory. Loss and other metrics appear only when available; no NNUE trainer is included. Use a single monotonically increasing step sequence per file. The monitor reads a bounded tail and ignores an incomplete trailing record. Checkpoint names are display labels only.

Studio binds to IPv4 loopback only. It does not execute commands from browsers, serve arbitrary files, or provide a remote-access endpoint. Local access from the browser on the machine running the server is supported; mobile/cloud streaming needs a separate authenticated transport.

## Tests

```sh
python -m unittest discover -s tests -p test_studio.py
```

External dependency: python-chess, GPL-3.0-or-later, https://github.com/niklasf/python-chess (already used by the existing match tools; installed separately, not vendored).
