# Midgame error themes (A8F / A6F, moves 12-30)

**DIAGNOSTIC ONLY: these error positions must never be used as training data.**

Source: scan-a8f-*/scan-a6f-* (Stockfish 8k nodes). Error = loss >= 50 cp (quiet moves included), moves 12-30. Baseline = loss < 10 cp, same move range. All classification is crude python-chess heuristics on FEN + played/best move (HYPOTHESIS level, not verified by search). Flags are multi-label; 'primary' is a precedence assignment (shuffle > king > exchanges > pawn > activity > space > other).

Counts: 22667 Blackthink moves in 12-30; errors 2081; low-loss 13404 (of which played != best: 4151).

Caveat: many flags compare played vs best move; for low-loss moves where played == best they are structurally 0, so the fair comparator is the 'low, played!=best' column (z_d). Rows within one game are correlated and the z-test treats them as independent, so z is inflated; only |z| >= 4 on both comparators is called over-represented here. ~30 flags are tested, no multiplicity correction beyond that.

## Theme summary (ALL: A8F+A6F, all opponents)

| theme | primary n | primary share | mean loss (primary) | any-flag err n | err /100 | low /100 | low(diff) /100 | z_all | z_d |
|---|---|---|---|---|---|---|---|---|---|
| tempo/shuffle | 213 | 10.2% | 88 | 213 | 10.2 | 10.6 | 10.1 | -0.5 | 0.2 |
| king safety | 189 | 9.1% | 95 | 198 | 9.5 | 5.4 | 8.7 | 7.5 | 1.1 |
| exchanges | 277 | 13.3% | 97 | 342 | 16.4 | 5.8 | 13.3 | 17.4 | 3.3 |
| pawn structure | 173 | 8.3% | 82 | 334 | 16.0 | 8.7 | 10.5 | 10.6 | 6.3 |
| piece activity | 265 | 12.7% | 87 | 442 | 21.2 | 10.5 | 21.2 | 14.1 | 0.0 |
| space/centre | 206 | 9.9% | 91 | 542 | 26.0 | 9.1 | 29.3 | 22.7 | -2.7 |
| other | 758 | 36.4% | 85 | 758 | 36.4 | 61.3 | 38.5 | -21.4 | -1.6 |

## Individual flags (ALL)

| flag | err n | err /100 | low /100 | low(diff) /100 | mean loss | z_all | z_d | verdict |
|---|---|---|---|---|---|---|---|---|
| pawn_break_missed | 194 | 9.3 | 1.9 | 6.0 | 84 | 19.0 | 4.8 | over-represented |
| trade_played | 183 | 8.8 | 11.6 | 6.1 | 85 | -3.8 | 3.9 | - |
| centre_best_missed | 95 | 4.6 | 0.9 | 2.8 | 83 | 13.5 | 3.6 | - |
| trade_missed | 157 | 7.5 | 1.7 | 5.4 | 99 | 16.1 | 3.4 | - |
| king_file_opened | 26 | 1.2 | 1.5 | 0.5 | 83 | -0.8 | 3.2 | - |
| pawn_break_made | 175 | 8.4 | 10.4 | 6.3 | 91 | -2.7 | 3.1 | - |
| passed_pawn_enemy_created | 12 | 0.6 | 0.5 | 0.1 | 87 | 0.6 | 3.0 | - |
| passed_pawn_lost_or_not_made | 31 | 1.5 | 0.3 | 0.8 | 90 | 8.1 | 2.5 | - |
| knight_outpost_made | 23 | 1.1 | 1.1 | 0.6 | 90 | 0.2 | 2.0 | - |
| pawn_isolated_created | 39 | 1.9 | 3.1 | 1.3 | 99 | -3.1 | 1.8 | - |
| pawn_doubled_created | 54 | 2.6 | 3.4 | 2.0 | 91 | -2.0 | 1.6 | - |
| bishop_pair_given_up | 31 | 1.5 | 2.0 | 1.1 | 74 | -1.6 | 1.5 | - |
| pawn_backward_created | 62 | 3.0 | 2.7 | 2.4 | 87 | 0.7 | 1.5 | - |
| king_shield_loss | 71 | 3.4 | 2.7 | 2.8 | 92 | 1.7 | 1.4 | - |
| trade_played_best_avoids | 114 | 5.5 | 1.5 | 4.8 | 85 | 12.0 | 1.1 | - |
| mobility_drop_vs_best | 203 | 9.8 | 2.8 | 8.9 | 88 | 15.7 | 1.1 | - |
| piece_to_rim_or_back | 165 | 7.9 | 6.2 | 7.3 | 88 | 3.0 | 0.9 | - |
| same_piece_twice | 169 | 8.1 | 8.1 | 7.8 | 85 | 0.1 | 0.4 | - |
| mobility_drop_vs_before | 218 | 10.5 | 8.8 | 10.2 | 84 | 2.5 | 0.3 | - |
| knight_outpost_missed | 20 | 1.0 | 0.3 | 0.9 | 91 | 4.8 | 0.3 | - |
| king_more_attackers_than_best | 115 | 5.5 | 1.7 | 5.4 | 104 | 11.2 | 0.3 | - |
| shuffle_any | 213 | 10.2 | 10.6 | 10.1 | 88 | -0.5 | 0.2 | - |
| wrong_piece_trade | 66 | 3.2 | 1.0 | 3.1 | 105 | 8.4 | 0.1 | - |
| shuffle_undo_prev | 44 | 2.1 | 2.5 | 2.3 | 98 | -1.1 | -0.4 | - |
| king_moved_uncastled | 2 | 0.1 | 0.2 | 0.2 | 88 | -1.2 | -1.2 | - |
| centre_control_drop | 316 | 15.2 | 5.2 | 16.9 | 91 | 17.1 | -1.7 | - |
| rook_open_file_missed | 101 | 4.9 | 2.0 | 6.3 | 95 | 8.1 | -2.3 | - |
| rook_open_file_made | 74 | 3.6 | 4.6 | 4.9 | 74 | -2.1 | -2.5 | - |
| wing_pawn_push_played | 190 | 9.1 | 4.0 | 12.8 | 92 | 10.4 | -4.2 | - |

## Splits (error counts, primary theme share, any-flag err/100 vs low/100)

### A8F: errors 994, low 6784, mean err loss 87

| theme | primary n (share) | any err/100 | low/100 | low(diff)/100 | z_d |
|---|---|---|---|---|---|
| tempo/shuffle | 112 (11%) | 11.3 | 10.2 | 9.6 | 1.5 |
| king safety | 94 (9%) | 9.9 | 5.5 | 8.7 | 1.1 |
| exchanges | 121 (12%) | 16.0 | 5.7 | 13.3 | 2.0 |
| pawn structure | 79 (8%) | 15.3 | 8.7 | 10.4 | 3.9 |
| piece activity | 125 (13%) | 21.4 | 10.1 | 20.4 | 0.6 |
| space/centre | 99 (10%) | 25.6 | 8.9 | 29.0 | -2.0 |
| other | 364 (37%) | 36.6 | 61.7 | 38.8 | -1.2 |

### A6F: errors 1087, low 6620, mean err loss 90

| theme | primary n (share) | any err/100 | low/100 | low(diff)/100 | z_d |
|---|---|---|---|---|---|
| tempo/shuffle | 101 (9%) | 9.3 | 10.9 | 10.6 | -1.2 |
| king safety | 95 (9%) | 9.2 | 5.2 | 8.7 | 0.5 |
| exchanges | 156 (14%) | 16.8 | 5.9 | 13.3 | 2.7 |
| pawn structure | 94 (9%) | 16.7 | 8.7 | 10.5 | 5.0 |
| piece activity | 140 (13%) | 21.1 | 10.9 | 22.0 | -0.6 |
| space/centre | 107 (10%) | 26.5 | 9.2 | 29.7 | -1.9 |
| other | 394 (36%) | 36.2 | 60.9 | 38.2 | -1.1 |

### Stash: errors 1008, low 6773, mean err loss 85

| theme | primary n (share) | any err/100 | low/100 | low(diff)/100 | z_d |
|---|---|---|---|---|---|
| tempo/shuffle | 100 (10%) | 9.9 | 11.0 | 10.1 | -0.2 |
| king safety | 88 (9%) | 9.1 | 5.4 | 8.1 | 0.9 |
| exchanges | 142 (14%) | 16.8 | 5.5 | 12.8 | 3.0 |
| pawn structure | 103 (10%) | 18.8 | 8.6 | 10.8 | 6.1 |
| piece activity | 116 (12%) | 20.2 | 10.5 | 21.0 | -0.5 |
| space/centre | 93 (9%) | 24.4 | 8.8 | 29.3 | -2.9 |
| other | 366 (36%) | 36.3 | 61.2 | 38.6 | -1.2 |

### LLM: errors 1073, low 6631, mean err loss 91

| theme | primary n (share) | any err/100 | low/100 | low(diff)/100 | z_d |
|---|---|---|---|---|---|
| tempo/shuffle | 113 (11%) | 10.5 | 10.1 | 10.0 | 0.5 |
| king safety | 101 (9%) | 9.9 | 5.4 | 9.2 | 0.6 |
| exchanges | 135 (13%) | 16.1 | 6.1 | 13.8 | 1.7 |
| pawn structure | 70 (7%) | 13.4 | 8.8 | 10.1 | 2.8 |
| piece activity | 149 (14%) | 22.2 | 10.5 | 21.4 | 0.5 |
| space/centre | 113 (11%) | 27.6 | 9.4 | 29.3 | -1.0 |
| other | 392 (37%) | 36.5 | 61.4 | 38.5 | -1.1 |

### A8F-Stash: errors 457, low 3443, mean err loss 82

| theme | primary n (share) | any err/100 | low/100 | low(diff)/100 | z_d |
|---|---|---|---|---|---|
| tempo/shuffle | 52 (11%) | 11.4 | 10.5 | 9.8 | 0.9 |
| king safety | 40 (9%) | 9.2 | 5.7 | 8.4 | 0.5 |
| exchanges | 55 (12%) | 16.2 | 5.5 | 13.2 | 1.6 |
| pawn structure | 44 (10%) | 17.9 | 8.7 | 10.4 | 4.0 |
| piece activity | 50 (11%) | 20.4 | 10.5 | 21.1 | -0.3 |
| space/centre | 46 (10%) | 24.3 | 8.8 | 29.3 | -2.0 |
| other | 170 (37%) | 37.2 | 61.2 | 38.2 | -0.4 |

### A8F-LLM: errors 537, low 3341, mean err loss 90

| theme | primary n (share) | any err/100 | low/100 | low(diff)/100 | z_d |
|---|---|---|---|---|---|
| tempo/shuffle | 60 (11%) | 11.2 | 9.9 | 9.3 | 1.2 |
| king safety | 54 (10%) | 10.4 | 5.3 | 9.0 | 0.9 |
| exchanges | 66 (12%) | 15.8 | 6.0 | 13.5 | 1.3 |
| pawn structure | 35 (7%) | 13.0 | 8.7 | 10.3 | 1.6 |
| piece activity | 75 (14%) | 22.3 | 9.8 | 19.8 | 1.2 |
| space/centre | 53 (10%) | 26.6 | 9.1 | 28.7 | -0.9 |
| other | 194 (36%) | 36.1 | 62.2 | 39.4 | -1.3 |

### A6F-Stash: errors 551, low 3330, mean err loss 87

| theme | primary n (share) | any err/100 | low/100 | low(diff)/100 | z_d |
|---|---|---|---|---|---|
| tempo/shuffle | 48 (9%) | 8.7 | 11.5 | 10.5 | -1.1 |
| king safety | 48 (9%) | 9.1 | 5.0 | 7.8 | 0.9 |
| exchanges | 87 (16%) | 17.2 | 5.4 | 12.4 | 2.6 |
| pawn structure | 59 (11%) | 19.6 | 8.6 | 11.2 | 4.5 |
| piece activity | 66 (12%) | 20.1 | 10.5 | 20.9 | -0.3 |
| space/centre | 47 (9%) | 24.5 | 8.8 | 29.4 | -2.1 |
| other | 196 (36%) | 35.6 | 61.2 | 38.9 | -1.3 |

### A6F-LLM: errors 536, low 3290, mean err loss 92

| theme | primary n (share) | any err/100 | low/100 | low(diff)/100 | z_d |
|---|---|---|---|---|---|
| tempo/shuffle | 53 (10%) | 9.9 | 10.4 | 10.7 | -0.5 |
| king safety | 47 (9%) | 9.3 | 5.4 | 9.4 | -0.1 |
| exchanges | 69 (13%) | 16.4 | 6.3 | 14.2 | 1.2 |
| pawn structure | 35 (7%) | 13.8 | 8.8 | 9.9 | 2.3 |
| piece activity | 74 (14%) | 22.0 | 11.3 | 23.0 | -0.5 |
| space/centre | 60 (11%) | 28.5 | 9.7 | 30.0 | -0.6 |
| other | 198 (37%) | 36.9 | 60.7 | 37.5 | -0.2 |

## Over-represented flags (ALL, both z >= 4)

- pawn_break_missed: 194 errors, 9.3/100 vs 6.0/100 (low, played!=best)

HYPOTHESIS: flags are proxies; a theme marking an error means the heuristic fired on the played/best pair, not that it caused the loss. Use for diagnosis and for designing separate, non-error-derived data mixes only.
