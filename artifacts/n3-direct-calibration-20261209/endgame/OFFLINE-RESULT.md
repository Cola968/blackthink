**Superseded protocol:** Original fixed-node runs used prospective draw claims. After correcting both adjudication and offline defense policy, fixed-node results are still draws: 4k after 101 plies (insufficient material), 20k and 100k after 100 plies (50-move rule); the corrected tablebase policy mates in 30 plies. See `CORRECTED-RESULT.md` for precise evidence.

# Endgame reproduction with local Syzygy files

The exact original promotion FEN is `5Q2/4k1K1/8/8/3n4/8/8/8 b - - 0 70`. The baseline frozen V11 binary and N3 network are unchanged from the calibration manifest. White is Blackthink, Black is an offline DTZ-aware defense policy (`tb_prototype.py`, python-chess 1.11.2); all three runs are fixed node limits, same 16 MB Hash and one thread. The policy is a narrow regression prototype, NOT a general UCI implementation or proof of optimal DTM defense. No online lookup during play.

| White player | Nodes per move | Result | Halfmoves since promotion |
|---|---:|---|---:|
| V11 + N3 | 4,000 | draw (threefold repetition) | 65 |
| V11 + N3 | 20,000 | draw (50-move rule) | 99 |
| V11 + N3 | 100,000 | draw (threefold repetition) | 15 |
| offline tablebase prototype | n/a | checkmate (White wins) | 30 |

The first three lines independently reproduce failure to convert a provably won position despite much higher fixed search budgets. They establish the fixture failure, not the global Elo gain of a tablebase component. The last line has both sides played by the offline DTZ policy; it proves a valid winning line in the same position, not production-engine strength or a shortest mate against DTM defense. No change to production source, model, bot, training, or configuration.

Six source tables (KNvK, KQvK, KQvKN, each WDL+DTZ) total 178,528 bytes; exact hashes in `n3-endgame-tables.sha256`. Download the files from the Lichess mirror: `https://tablebase.lichess.ovh/tables/standard/3-4-5-wdl/<name>.rtbw` and `https://tablebase.lichess.ovh/tables/standard/3-4-5-dtz/<name>.rtbz`. Tables are not vendored. Check hashes, install python-chess, run `python tb_prototype.py --tables tb --out n3-endgame-offline-solution.pgn`. The baseline script expects the frozen V11 Linux binary and confirmed net paths shown in the calibration manifest.
