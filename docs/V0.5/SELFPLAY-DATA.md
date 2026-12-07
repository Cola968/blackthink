# NNUE CPU data pilot (research tooling only)

This separate work package implements CPU self-play, replay validation, resumable per-game storage, deterministic sampling, filtered JSONL shards and dataset verification. It does not modify C++ search/evaluation, train a net, claim Elo, or bypass the V0.4 acceptance gate. The format is a staging format, **not** Bullet binpack or BTNN. A trainer/export adapter remains a separate task.

## Run a pilot (on a frozen accepted engine)

Requires Python 3 and the project's existing python-chess dependency (also used by the match and SEE tools). No third-party engine, weights or data are shipped or downloaded by this tool. Python's standard library provides SHA-256 and SQLite. Review dependency/data licensing as required by AGENTS.md before distributing generated data.

Use an exact source commit and the path to the actual built executable; replace the example placeholders. The source-commit field is supplied by the operator and is not cryptographic proof that the binary was built from it. The binary itself is hashed. Keep one writer per output directory and never run while benchmarking the strength of another engine on the same hardware.

```text
python tools/nnue_data.py generate --engine /path/to/blackthink --source-commit <40-hex-commit> --out own-run --games 20 --nodes 2000
python tools/nnue_data.py export --source own-run --out own-data --validation-percent 10 --shards 8
python tools/nnue_data.py verify --dataset own-data
```

Repeat the generation command to resume, or increase only --games to extend the run. Each completed game is validated then atomically saved; a game interrupted before completion is replayed from its seed. Changing binary, generator, Python version, node budget or other generation parameters rejects resume. The generator uses one fresh UCI process and one thread per game, fixed search-node limits and sorted random legal openings (default eight plies). Do not extrapolate measured determinism across different engines, compilers or machines.

## Labels and split

- FEN, absolute ply from the start position, actual legal bestmove and search score in centipawns **from the side-to-move perspective**. Mate scores are stored separately, never converted to artificial centipawns.
- WDL label from the actual terminal board outcome including claimable draws; no score adjudication. Unfinished games at the ply cap are marked "*" and excluded by default. An explicit --include-unfinished allows eval-only rows with null WDL; a trainer must mask those rows from outcome losses.
- Replay checks all moves, opening seed, FEN, sampled plies and terminal result. The search score is an engine-provided label, not independently proven correct.
- Export excludes check, capturing/promoting bestmoves, mate and out-of-cap evals. The default cap is 1000 cp. Report drop counts and opening/middlegame/endgame counts; phase balance is monitored, not artificially enforced yet.
- A deterministic game-index hash assigns each entire game to train or validation. Global board deduplication ignores move counters to avoid duplicates across those splits; the row's position hash retains the halfmove clock. First occurrence wins. A separate position hash selects the shard. Shard checksums and source-game checksums are recorded. Duplicate removal can make the validation split smaller than requested.
- Export streams game records/shards and uses SQLite for disk-backed deduplication. The manifest retains one hash per game; this prototype uses one file per game and must be profiled before very large-scale runs.
- Verify checks shard SHA-256, counts, position/phase/shard membership, game-index split, label validity and duplicate leakage. It does not independently establish that recorded evaluations are correct. Re-export from original game records and compare manifests to reproduce source-to-shard derivation.
- Do not train if either split is empty. Freeze validation data before model selection; new exports are separate datasets. No automatic network replacement.

## Reproduce tests

```text
python tests/test_nnue_data.py
```

Set BT_ENGINE and BT_SOURCE_COMMIT to the verified binary path and commit respectively to enable the real-engine test. Tests cover illegal/tampered games, WDL orientation, deterministic export, deduplication, corrupt shard rejection, unfinished labels, exact resumption and repeatability. Synthetic labels exist in tests only, not as training examples.

## Reference feature encoding

`tools/nnue_features.py` supplies a proposed, explicit 768-entry piece-square index space for each perspective:
`(relative_color * 6 + piece_type - 1) * 64 + oriented_square`, using python-chess's A1=0 square numbering. Own pieces are color 0, opponent pieces color 1; black flips ranks. `encode_fen` returns sparse index lists in side-to-move / opponent order. `delta` returns removed and added columns for a fixed perspective after a legal move, as a full-refresh reference oracle, not a production accumulator. The feature scheme is not fixed for all future models and has no weights or engine integration.

`python tests/test_nnue_features.py` checks the full index bijection, perspective symmetry, ordinary moves, both castling sides, en passant, promotions, capture promotions, and random legal playouts. This is independent groundwork for later scalar/SIMD agreement tests.

## Pilot evidence (2026-12-07)

Isolated Linux, GCC 14.2 C++20 AVX2 build, Blackthink candidate commit b5d9e56b605897f1c95cf5612f11b1ba3825fe0f (not an accepted release), python-chess 1.11.2. No GPU. Fixed 2,000 nodes, 16 MB hash, seed 20261207, 8 random plies and sampling every 4 plies.

- Four complete games (103, 70, 141, 81 plies), 93 sampled positions.
- 56 filtered positions (31 train, 25 validation), 7 check, 23 tactical bestmove, 7 mate / large score excluded. Dataset verification passed. No strength or training-quality inference from this tiny pilot.
- Data tests: 5/5 passed including real engine resume and two identical three-game short runs (matching game hashes and export manifests).
- Features: 5/5 tests passed.
