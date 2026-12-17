# Blackthink record book and extra personality (N6, 2026-12-17)

Descriptive statistics from the existing external-calibration PGNs (A5, A6F, A8F; 6 opponents x 100 games). Free moves only (ply 9+). No strength claims. Data: `artifacts/n6-personality/personality-extra.json`, script `tools/analysis/personality_extra.py`.

## Heuristic limits
- Sacrifice detector: SEE on the destination square only (least-valuable-attacker recaptures, either side may stop) must be <=-2 for the mover AND the material balance must still be <=-2 relative to before the move 10 plies later (or at game end). Pieces left en prise elsewhere, discovered attacks and pins are not seen; deep tactics that regain material beyond 10 plies are counted as sacrifices; counts are heuristic.
- Materials 1/3/3/5/9. Moves per piece = free moves of that type per game / initial number of pieces of that type (promotions ignored). Queen-leaves-back-rank counts only free moves before move 12. Bishop pair retention: games reaching move 30 in which the pair existed after the forced prefix.
- King walk = summed king step lengths of free non-castling king moves. Swing = max |change of material balance| within 6 plies. Records are single-game extremes (descriptive, noisy). Minor trade = capture of N/B immediately recaptured by a N/B on the same square (free plies).
- Per-forced-opening scores rest on ~12 games per line and net (6 opponents x 2 colours): high noise, descriptive only. No strength claims.

## Piece preferences (macro over 6 opponents, all colours)

| net | pawn | knight | bishop | rook | queen | king | Q off back rank <m12 | bishop pair @m30 |
|---|---|---|---|---|---|---|---|---|
| a5 | 16.9% | 10.8% | 14.6% | 19.9% | 13.2% | 24.5% | 34.7% | 24.7% (n=592) |
| a6f | 15.6% | 11.4% | 15.7% | 20.2% | 13.1% | 24.0% | 36.2% | 21.2% (n=588) |
| a8f | 15.4% | 10.1% | 16.5% | 20.5% | 13.7% | 23.8% | 35.2% | 24.3% (n=592) |

Moves per piece per game (all): a5: pawn 1.6, knight 4.0, bishop 5.5, rook 7.5, queen 9.9, king 18.3; a6f: pawn 1.6, knight 4.6, bishop 6.3, rook 8.2, queen 10.6, king 19.4; a8f: pawn 1.6, knight 4.1, bishop 6.9, rook 8.5, queen 11.4, king 19.8

Minor-piece trades per game (own piece for opponent piece):
- a5: bishop(own) for bishop(opp) 0.67, bishop(own) for knight(opp) 0.51, knight(own) for bishop(opp) 0.54, knight(own) for knight(opp) 0.77
- a6f: bishop(own) for bishop(opp) 0.71, bishop(own) for knight(opp) 0.54, knight(own) for bishop(opp) 0.55, knight(own) for knight(opp) 0.76
- a8f: bishop(own) for bishop(opp) 0.72, bishop(own) for knight(opp) 0.54, knight(own) for bishop(opp) 0.57, knight(own) for knight(opp) 0.79

By colour (queen early / bishop pair): a5 W 38%/27%, B 32%/22%; a6f W 36%/21%, B 36%/22%; a8f W 37%/21%, B 33%/27%

## Records (single-game extremes; opponent, game number in PGN file, colour, result for Blackthink)

| record | a5 | a6f | a8f |
|---|---|---|---|
| longest_game_plies | 533 (stash-37 #88, B, 0.5) | 679 (stash-30 #59, W, 1) | 620 (sonnet-5.5 #87, W, 0.5) |
| most_checks_by_blackthink | 117 (stash-37 #60, B, 0.5) | 71 (stash-30 #2, B, 0.5) | 159 (stash-30 #58, B, 0.5) |
| most_captures_by_blackthink | 15 (stash-30 #5, W, 1) | 15 (stash-30 #5, W, 0.5) | 15 (stash-30 #6, B, 0.5) |
| biggest_material_swing_within_6_plies | 18 (opus-5.5 #62, B, 0) | 17 (stash-33 #6, B, 0) | 21 (stash-30 #29, W, 1) |
| fastest_mate_delivered_plies | 78 (opus-5.5 #28, B, 1) | 68 (stash-30 #28, B, 1) | 63 (stash-30 #13, W, 1) |
| earliest_castling_move | 5 (stash-30 #10, B, 0) | 5 (stash-30 #10, B, 1) | 5 (stash-30 #10, B, 0.5) |
| latest_castling_move | 26 (stash-37 #58, B, 0) | 24 (stash-37 #18, B, 0) | 23 (stash-37 #14, B, 0) |
| longest_king_walk_squares | 90 (stash-37 #27, W, 0.5) | 117 (opus-5.5 #27, W, 0.5) | 122 (stash-33 #17, W, 0.5) |
| most_promotions | 3 (opus-5.5 #95, W, 1) | 3 (stash-30 #12, B, 1) | 3 (stash-33 #31, W, 1) |
| longest_streak_nonpawn_noncapture_moves | 154 (stash-37 #60, B, 0.5) | 116 (stash-37 #43, W, 0.5) | 138 (stash-33 #54, B, 0.5) |

## Strict sacrifices (SEE <= -2 and still down >= 2 after 10 plies)

| net | total | per 100 games (macro) | games with sac % | score in those games (pooled, n) |
|---|---|---|---|---|
| a5 | 333 | 55.5 | 39.5 | 0.074 (n=237) |
| a6f | 274 | 45.667 | 34.0 | 0.157 (n=204) |
| a8f | 277 | 46.167 | 33.5 | 0.137 (n=201) |

Listing of the games (first 8 per net; full list in JSON):
- a5 vs fable-5.2 #4 (black), result 0: ply 34 Nxd5 (SEE -2, deficit10 3), ply 92 Bb3 (SEE -3, deficit10 3)
- a5 vs fable-5.2 #6 (black), result 0: ply 50 Be5 (SEE -3, deficit10 8), ply 58 Rd7 (SEE -2, deficit10 2), ply 116 Bxf7 (SEE -2, deficit10 10)
- a5 vs fable-5.2 #7 (white), result 0: ply 83 Nxb2 (SEE -2, deficit10 2), ply 135 Bxd2 (SEE -2, deficit10 2)
- a5 vs fable-5.2 #8 (black), result 0: ply 106 Qxh4 (SEE -4, deficit10 6)
- a5 vs fable-5.2 #9 (white), result 0: ply 107 Nxc3 (SEE -2, deficit10 4)
- a5 vs fable-5.2 #12 (black), result 0: ply 54 Bxa2 (SEE -2, deficit10 3), ply 108 Rg6 (SEE -2, deficit10 2)
- a5 vs fable-5.2 #16 (black), result 0: ply 64 Bg4 (SEE -3, deficit10 8)
- a5 vs fable-5.2 #18 (black), result 0: ply 96 Rh1+ (SEE -5, deficit10 14)
- a6f vs fable-5.2 #3 (white), result 0: ply 61 Rxg7 (SEE -2, deficit10 2), ply 167 Ng3 (SEE -3, deficit10 3)
- a6f vs fable-5.2 #5 (white), result 0: ply 129 Bxa2 (SEE -2, deficit10 2)
- a6f vs fable-5.2 #6 (black), result 0: ply 52 Rxb6 (SEE -2, deficit10 2)
- a6f vs fable-5.2 #9 (white), result 0: ply 65 Bc5 (SEE -3, deficit10 2)
- a6f vs fable-5.2 #13 (white), result 0: ply 53 Rxe6 (SEE -2, deficit10 5)
- a6f vs fable-5.2 #14 (black), result 0: ply 120 Qxf2+ (SEE -8, deficit10 16)
- a6f vs fable-5.2 #15 (white), result 0: ply 145 Rg4+ (SEE -5, deficit10 13)
- a6f vs fable-5.2 #16 (black), result 0: ply 48 Rxd3 (SEE -2, deficit10 2)
- a8f vs fable-5.2 #1 (white), result 0: ply 51 Bxc4 (SEE -2, deficit10 2)
- a8f vs fable-5.2 #6 (black), result 0: ply 120 Bxh7 (SEE -2, deficit10 2)
- a8f vs fable-5.2 #7 (white), result 0: ply 141 Rxf2 (SEE -4, deficit10 4)
- a8f vs fable-5.2 #12 (black), result 0: ply 140 Nd6+ (SEE -3, deficit10 5), ply 144 Nxg7 (SEE -2, deficit10 5)
- a8f vs fable-5.2 #15 (white), result 0: ply 95 Nxg3 (SEE -2, deficit10 3), ply 155 Bb2 (SEE -3, deficit10 8)
- a8f vs fable-5.2 #17 (white), result 0: ply 137 Nf2 (SEE -3, deficit10 11)
- a8f vs fable-5.2 #18 (black), result 0: ply 76 Nxd4 (SEE -2, deficit10 2), ply 98 Rxf5 (SEE -2, deficit10 8), ply 100 Qxg6 (SEE -4, deficit10 7)
- a8f vs fable-5.2 #20 (black), result 0: ply 86 Rxf7 (SEE -2, deficit10 3)

## Opening repertoire after the forced prefix

- a5 white: 300 games, 50 forced lines, 184 distinct own moves 5-8 sequences; most common sequence per forced line covers 46.0% of games on average; top overall: `d3 Nc3 cxd5 Nf3` x5; `Nf3 Bg2 O-O Nc3` x5; `dxe5 Qxd8+ Nf3 Bxc4` x4
- a5 black: 300 games, 50 forced lines, 215 distinct own moves 5-8 sequences; most common sequence per forced line covers 41.7% of games on average; top overall: `e6 Be7 exf5 O-O` x5; `c6 e4 d5 cxd5` x5; `c5 cxd4 Be7 a6` x5
- a5 per forced line (50 lines, median 12.0 games each): score min 0.042, median 0.25, max 0.417, stdev 0.088; worst: `e3 d5 c4 dxc4 Bxc4 Nf6 Nf3 a6` 0.042 (n=12); `e3 Nf6 b3 d5 f4 c5 Bb5+ Nbd7` 0.042 (n=12); `d4 d5 Nf3 Bf5 Bf4 c6 Nbd2 Nf6` 0.083 (n=12); best: `Nf3 Nf6 e3 d5 c4 c5 d4 cxd4` 0.417 (n=12); `Nf3 d5 c3 g6 a4 Nf6 g3 c5` 0.417 (n=12); `d4 Nf6 g3 d5 Bg2 c5 Nf3 Nc6` 0.417 (n=12)
- a6f white: 300 games, 50 forced lines, 180 distinct own moves 5-8 sequences; most common sequence per forced line covers 48.0% of games on average; top overall: `d4 Nxd4 Nc3 O-O` x6; `Nc3 d4 Be2 dxe5` x5; `e3 Bd3 cxd3 h3` x5
- a6f black: 300 games, 50 forced lines, 211 distinct own moves 5-8 sequences; most common sequence per forced line covers 41.0% of games on average; top overall: `e6 Be7 exf5 O-O` x5; `Be7 c5 cxd4 a6` x5; `exd5 Ne7 O-O Nf6` x5
- a6f per forced line (50 lines, median 12.0 games each): score min 0.167, median 0.333, max 0.542, stdev 0.092; worst: `Nf3 d5 g3 g6 d3 c5 c4 d4` 0.167 (n=12); `e4 e6 c3 d5 e5 Ne7 d4 Nf5` 0.208 (n=12); `d4 c6 Nc3 a5 a3 d5 Bg5 Bf5` 0.208 (n=12); best: `e3 Nf6 Be2 e5 h3 Nc6 d4 Bd6` 0.542 (n=12); `e3 e5 c3 Nc6 c4 Be7 d4 d5` 0.542 (n=12); `e3 d5 c4 dxc4 Bxc4 Nf6 Nf3 a6` 0.5 (n=12)
- a8f white: 300 games, 50 forced lines, 184 distinct own moves 5-8 sequences; most common sequence per forced line covers 45.7% of games on average; top overall: `d4 Nxd4 Nc3 O-O` x6; `d4 Nc3 d5 Bf1` x6; `exd5 cxd5 Nc3 d4` x6
- a8f black: 300 games, 50 forced lines, 201 distinct own moves 5-8 sequences; most common sequence per forced line covers 42.3% of games on average; top overall: `e6 c5 Qxd1 Bxc5` x6; `Be7 c5 cxd4 a6` x5; `exd5 Ne7 O-O Nf6` x5
- a8f per forced line (50 lines, median 12.0 games each): score min 0.083, median 0.354, max 0.625, stdev 0.108; worst: `c4 Nf6 e3 d6 Nf3 g6 h3 Na6` 0.083 (n=12); `Nf3 c5 e4 d6 a4 Nf6 e5 Ng4` 0.125 (n=12); `e4 d6 Ne2 c5 h3 a6 a4 h6` 0.167 (n=12); best: `d4 d5 e3 Nf6 Nf3 c6 c4 Nbd7` 0.625 (n=12); `Nf3 c5 e4 e6 c4 Be7 Be2 d5` 0.542 (n=12); `e3 e6 Be2 Nf6 b3 d5 Nf3 Bd6` 0.5 (n=12)

Note: ~12 games per forced line and net; spread between lines is largely sampling noise unless the same line is best/worst across nets.
