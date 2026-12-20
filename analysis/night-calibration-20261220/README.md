# Night calibration 2026-12-20 — final data (all 2100 games)

Final state (supersedes the earlier snapshot). Blackthink A11W (exe af5fc64c..., net dbf0e5be...; id still "0.4") at 10+0.1, Threads=1, Hash 64, paired openings (both colours).
- `CALIB-REPORT-2026-12-20.md` — full report (PRELIMINARY; not a CCRL rating), `calib-eval-2026-12-20/` — evaluation tables + SVG charts, `n6_calib_eval.py` / `n6_calib_export.py` — scripts.
- `phase1-final/` — Stash 33/37/30/25, Koivisto 8.0 (100 games each). `phase2-final/` — Zangdar 2.30, Drofa 4.1.0, Cadie 2.1, Black Marlin 5.0, Princhess 0.19.0 (320 games each). Each folder: `<engine>.pgn` (real engine names in headers), `<engine>.pairs.jsonl` (raw pair records incl. original PGN), `games.csv` (opponent, pair idx, game in pair, Blackthink colour, points), `engines-and-colours.json` (versions, hashes), `hw.csv` (CPU/GPU samples every 5 s).
- Limits: PGNs hold moves, result and termination only — **no engine evaluations, depths or clock times** (not recorded by the match driver). 8 Drofa games ended by `time_forfeit` of Drofa (see report). No binaries/credentials/personal paths in this branch.
