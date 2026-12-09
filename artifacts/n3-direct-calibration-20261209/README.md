**Current accepted corrected quick calibration: 2487.4 Elo [2432.2, 2552.0], 120 fresh games. See [corrected report](corrected/README.md).** The historical result below is superseded.

**Protocol correction (2026-12-09):** This original run used `board.outcome(claim_draw=True)`, which proactively claimed a draw whenever a hypothetical legal next move could produce a third repetition or 100 halfmoves. All 25 repetition and 4 fifty-move draws ended before the actual repetition/100th halfmove. This may change results in either direction. The estimate below is historical and provisional, not a fully validated standard match calibration. See the corrected runner and separate repeat results when available. Raw data is unchanged.

# Blackthink V11 + N3 — direct experimental calibration, 2026-12-09

**Result: 2432.8 Elo (95% paired bootstrap CI 2372.9–2500.5).** 120 completed games, 64 wins / 29 draws / 27 losses, 78.5/120 points (65.42%). This is a CCRL Blitz-anchored experimental estimate at 5+0.05, not an official CCRL or Lichess rating. The interval models sampling uncertainty and anchor rating error, not systematic effects of hardware, clocks or locally compiled builds. The official CCRL Blitz reference list (2026-12-05, 2m+1s adjusted to i7-4770K) is https://computerchess.org.uk/404/. All reference source commits were checked, compiled and UCI-smoke-tested locally; no foreign code incorporated into Blackthink.

| Engine | CCRL anchor | W/D/L | Points (%) |
|---|---:|---:|---:|
| BadChessEngine 0.4.4 | 1927 | 18/2/0 | 95.0 |
| Zugblitz 1.3.2 | 2182 | 8/12/0 | 70.0 |
| Robocide 0.4 | 2180 | 11/3/6 | 62.5 |
| Cinnamon 2.4 | 2324 | 9/6/5 | 60.0 |
| Loki 3.0.0 | 2426 | 12/2/6 | 65.0 |
| Supernova 2.4 | 2679 | 6/4/10 | 40.0 |

Gate: 120/120 games, 60 complete color pairs, six informative opponents (5–95% score inclusive), all legal PGN moves and outcomes cross-checked against JSONL. Zero Blackthink time forfeits; two Supernova time forfeits included. Sensitivity if both forfeits counted as draws: 2424.1 Elo. No illegal moves or missing results. 10 paired openings per anchor, fixed seed 20261209, no early stopping, all engines at full strength. Threads=1, Hash=16 MB when exposed; book and ponder disabled where supported. No external opening book beyond fixed 8-ply lines. 7 concurrent pairs on Intel Xeon Platinum 8573C (9 visible logical CPUs), Linux, GCC 14.2.0, python-chess 1.11.2. No load or changes on the user's Windows machine, Lichess bot, N4 generation or training.

## Candidate provenance
- V11 frozen source: `c75c056f94544a8334d0f404c9c61b213e127593`, branch `codex/v11-frozen-source`, all 24 source checksums verified against `docs/V11-FROZEN-SOURCE/SHA256SUMS.txt`.
- N3 verified network: `codex/n3-network-handover:artifacts/n3-verified/n3-best-verified.bnn`, SHA256 `ae2d213b2d46d3b0f65d48f6efab96b28331aa8779d62c928195678da00b995e`, 201120 bytes. Explicit EvalFile loaded in each game. Linux binary hash `657667e6ebc8b4ccd6db2a97acdb38dbc534f82eddead681808175a019432002`.
- Candidate build: `g++ -O3 -DNDEBUG -std=c++20 -mavx2 -mfma -mbmi2 -pthread src/{main,position,movegen,eval,search,see,tt,uci,nnue,sha256,evaluator}.cpp -o blackthink`.
- Reference exact commits and local binary hashes: `ratings.json`; exact runner and inputs: `manifest.json`, `gauntlet.py`, `sprt.py`, `calibrate.py`, `openings.txt`.
- Reference builds: BadChessEngine gcc -O3 -DNDEBUG -march=native -fcommon *.c -o badchess -lm -pthread; Zugblitz make CC=gcc MODE=release; Robocide make -C src; Cinnamon upstream Makefile; Loki make CXXFLAGS='-std=c++17 -lstdc++ -march=native -O3 -DUSE_POPCNT -DIS_64BIT -DNDEBUG -include cstdint -pthread' (include compatibility only); Supernova gcc -std=c99 -flto -Ofast src/*.c src/Fathom/tbprobe.c -lpthread -lm -o supernova.
- Re-run calculation in this directory: `python calibrate.py --games games.jsonl --ratings ratings.json --manifest manifest.json --boot 10000`.
- Raw PGNs are split in three files; concatenate with one extra newline between parts to reconstruct original `games.pgn` (SHA256 `3c7fa44d0c628d9fbf31d7b1c1b7f38b53f03305bd7637a2fa9189ffdcb4c0db`). JSONL SHA256 `f3717176b5e1d43c09ec657326ed59b044aca0b43be7d8d3bb667c94fff18394`.

## Interpretation
The previous reported ~2627 Elo was not a direct N3-versus-external-anchor result. The current direct quick calibration is ~194 Elo lower than that extrapolation; this does not demonstrate a regression against N2 because the test conditions and anchor pools are not matched. Actual 40% against Supernova at the tested clock is encouraging but does not establish a rating of 2600. Use a longer 120+1 calibration with hardware normalization and more paired openings to approach official CCRL comparability. Repeat the same frozen quick protocol for N4 as a separate matched comparison; do not infer N4 strength from label quality alone. No promotion or deployment requested or performed.
