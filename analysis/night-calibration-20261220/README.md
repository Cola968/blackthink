# Night calibration 2026-12-20 — finished games (snapshot, read-only copy)

Snapshot taken while the run is still going (phase 1 = Blackthink A11W vs Stash 33/37/30/25 and Koivisto 8.0, 50 opening pairs = 100 games each; phase 2 vs five other engines follows and is NOT included).
Finished at snapshot time: Stash 33.0 = 100 games, Stash 37.0 = 100 games, Stash 30.0 = 46 games (run unfinished; only complete pairs are exported).

**Blackthink**: "Blackthink A11W" = package exe SHA-256 af5fc64c1bc429e48ba3198ec813bfa2ec00a8af1e6291ea941dd65210c3dbb6 (UCI id still "Blackthink 0.4"), net A11W dbf0e5be384abd5a3a49522081229fffb179568844c9ac6e702e9939fe512734. Opponent hashes: `phase1-raw-copy/engines-and-colours.json`. No binaries are in this branch.
**Settings**: 10+0.1, Threads=1, Hash=64 MB, concurrency 2, paired openings (`balanced_8ply.txt`, 8-ply, each opening played with both colours; pair idx = opening index), no ponder, no book.

## Files (`analysis/night-calibration-20261220/phase1-raw-copy/`)
- `stash-33.pgn`, `stash-37.pgn`, `stash-30.pgn` — all games; header names replaced by the real engines (original tags "candidate"/"baseline" kept in `*.pairs.jsonl`).
- `games.csv` — one row per game: opponent, pair_idx, game_in_pair, Blackthink colour, Blackthink points (1/0.5/0), pair class, forfeits.
- `*.pairs.jsonl` — raw per-pair records (idx, pentanomial class, game points, forfeits, original PGN).
- `engines-and-colours.json` — versions, hashes, settings, counts.

## Limits of the data (stated plainly)
The PGNs contain moves, result and termination only. **They contain NO engine evaluations, search depths or clock times** — the match driver (`sprt.py`) did not record them, and re-analysis was not started (night rules). Colours: in each pair game 1 and 2 swap colours; `games.csv` says which.
No claim about playing strength is made by this branch; per-engine raw scores are not CCRL ratings.
