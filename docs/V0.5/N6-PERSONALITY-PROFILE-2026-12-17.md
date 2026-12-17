# Blackthink personality & statistics (A5, A6F, A8F) - descriptive, 2026-12-17
Data: the 18 existing external-calibration PGN files (A5/A6F/A8F x 6 opponents x 100 games = 1800 games, 10+0.1, `artifacts/n6-a8f-games/`) and the **existing** Stockfish scans of A6F/A8F (8k nodes, `artifacts/n6-a8f-analysis/`); nothing new was computed with an engine. A5 has no scan, so its eval-based items (conversion, comebacks) are marked not available. Script `tools/analysis/personality.py`; structured results `artifacts/n6-personality/personality-stats.json` (per net, per opponent, per colour, per length bucket); top-10 A8F games `artifacts/n6-personality/a8f-top10-games.pgn` (PGN tags Rank/SpectacleScore/SpectacleWhy).
**Forced vs free:** the opening file prescribes exactly the first 8 plies (verified: in 50/50 game pairs vs Opus plies 1-8 are identical, ply 1-10 only in 20/50). Move-based style statistics use only Blackthink's free moves (ply 9+). Normalisation: values per 100 free moves, per opponent, then the macro average over the 6 opponents (equal weight = opponent-strength normalised); colour and length-bucket splits are in the JSON. These are descriptive statistics - **no strength claim, no engine change, no style bonus.**

## Headline (macro average over 6 opponents)
| | A5 | A6F | A8F |
|---|---|---|---|
| score vs the 6 opponents (not Elo) | 0.24 | 0.34 | 0.35 |
| captures / 100 free moves | 15.9 | 15.0 | 14.6 |
| checks / 100 free moves | 8.6 | 9.2 | 9.8 |
| pawn moves / 100 free moves | 16.9 | 15.6 | 15.4 |
| mean mobility (own legal moves, moves 10-30) | 35.3 | 36.0 | 35.8 |
| mean game length (plies) | 158 | 169 | 174 |
| material-deficit events / game (heuristic, upper bound) | 3.6 | 3.4 | 3.5 |
| of which unrecovered after 8 plies / game (pooled) | 1.55 | 1.28 | 1.18 |
Trend across A5 -> A8F: fewer captures and pawn moves, more checks, longer games, fewer permanent material deficits: a slightly more patient, check-oriented style. Aggressiveness is not high (captures 15 per 100 moves), and the "material deficit" counter over-counts exchange sequences (it measures the material swing after own move + reply); treat it as an upper bound, not as "sacrifices".
## Openings (free choices only)
White, first free move (moves 5): A8F d4 57x, Nf3 42x, e3 24x (A6F: Nf3 30, d4 25, Nc3 24; A5: d4 42, Nf3 42, Nc3 25). Black first free move: Bg7 in about half of the games for all three nets (A8F: Bg7 51, Nf6 38, O-O 25): fianchetto/hypermodern habit. The set of forced openings is the same for all nets, so this reflects the net, not the book.
## Colour
Score as White / Black: A5 0.243/0.232, A6F 0.365/0.318, A8F 0.382/0.310 (6-opponent pooled). A8F scores clearly better with White (0.38 vs 0.31); the colour gap grows with strength (hypothesis: same pattern as most engines; 600 games per net, CI roughly +-0.04).
## Castling
Kingside castling in 550/600 (A8F), queenside 17, never 33 (A5: 545/17/38; A6F: 557/17/26); median castling move 8. Queenside castling is almost never chosen (3 %).
## Endgames
Endgame (queens off, <=16 non-pawn points, ply>=20) reached in 71 % of A8F games (A6F 75 %, A5 74 %); A8F score when reached 0.335 (A6F 0.327, A5 0.202). Detailed endgame types and scores: JSON `endgames.types`.
## Conversion and comebacks (A6F/A8F, from the existing Stockfish scan)
Games with >=5 moves at >= +200 cp: A8F 130 -> 107 wins, 21 draws, 2 losses (A6F 123 -> 105/14/4): winning positions are converted ~82-85 %, the remaining ones mostly drawn. Games with >=5 moves at <= -200 cp: A8F 299 -> 1 win, 6 draws, 292 losses (A6F 305 -> 0/10/295): comebacks are practically absent; once clearly worse, Blackthink almost never recovers (consistent with the slide analysis).
## Lengths, fast wins
Mean plies: A8F wins 153, losses 160, draws 206 (A6F 161/155/194; A5 142/148/195). Fastest wins: A8F 63 plies (vs Stash 30, game 13), 75 (Stash 33); A6F 68; A5 78 (vs Opus).
## Mating patterns (heuristic classification piece/king zone)
A8F delivered 107 mates, mostly queen (78: 44 with the king on an edge, 22 centre, 12 corner), rooks 22, bishops 5, knight 1, pawn 1. Suffered mates dominated by the opponent queen against Blackthink's king on the edge (queen mates on the edge: 148 of 292 losses; all mates were checkmates). Knight and pawn mates are rare in both directions.
## Most interesting A8F games (top 10, exported)
Transparent score: +2 per unrecovered >=3-point material deficit (max 4) in a game not lost, +8 comeback win from <= -300 cp, +3 saved, +4 win in <=70 plies, +2 win, +5 underpromotion, +3 mate delivered, +3 win vs a strong opponent (Sonnet/Opus/Fable/Stash 37), +1 for >=200 plies. Ranks: 1) win vs Opus 5.5, 143 plies, comeback from -343 cp (the only comeback win in 600 games); 2) win vs Stash 30 in 63 plies; 3) Stash 30, underpromotion + knight mate; 4-6, 8-9) wins vs Opus/Sonnet with mates by queen/rook/bishop; 7, 10) underpromotion games vs Stash 33/30. All 10 are wins, ordered by the score (file `a8f-top10-games.pgn`).
## Personality benchmark (prepared, not run)
`tools/n6_personality_benchmark.py`: 22 opening situations without book, A5/A6F/A8F, nodes 5k/25k/100k, MultiPV 3, no Stockfish. A waiter is queued: it starts only after OWNER_QUIET is lifted and the Gen9 control chain has written "control finished" (so it does not compete with the more important experiments). Output will be `artifacts/n6-personality/personality-benchmark.{json,md}`.
## Limits
Opponents were engines at 10+0.1, 100 games each; sample sizes per cell are small; patterns such as colour gap or opening shares carry sampling noise (JSON has all counts). Mate classification and the material-deficit counter are heuristics. No engine behaviour was changed or is proposed here.

## Addendum: records, piece preferences, stricter sacrifice detector
See `N6-PERSONALITY-RECORDS-2026-12-17.md` and `artifacts/n6-personality/personality-extra.json` (script `tools/analysis/personality_extra.py`). Piece shares of free moves are similar across nets (king ~24 %, rook ~20 %, pawn 15-17 %, bishop 14-16 %, queen ~13 %); the queen leaves the back rank before move 12 in ~35 % of games; the bishop pair is still there at move 30 in 21-25 % of eligible games. The stricter detector found 333 (A5) / 274 (A6F) / 277 (A8F) "sacrifices" in games that score only 0.07-0.16 for Blackthink: **it mostly finds blunders/material losses, not intended sacrifices** - so the profile makes no claim of a sacrificial style; the earlier top-10 spectacle score therefore does not rely on it for rank. Records: longest game 679 plies (A6F), fastest delivered mate 63 plies (A8F vs Stash 30, game 13), earliest castling move 5. Per-forced-opening scores (about 12 games per line and net) are noisy.
