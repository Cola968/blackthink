# Pawn-break deep dive (A8F vs A6F, moves 12-30)

**DIAGNOSTIC ONLY: Stockfish 8k-node judge data; none of these positions or labels may be used as training data.**

Data: 22667 Blackthink moves (move 12-30) in 1200 games (6 opponents x 2 nets); break-opportunity positions (Stockfish best move is a pawn break per `is_break` of error_themes.py: pawn capture, or pawn move that attacks an enemy pawn afterwards): 2422; non-break positions: 20245. Script: `bt-nr/tools/analysis/pawn_break_deep.py`; numbers: `artifacts/n6-midgame-themes/pawn_break_deep.json`. CIs = cluster bootstrap over games (2000 draws; MH 500), permutation p = version labels shuffled over games (2000).

Heuristic crudeness: `is_break` also fires on every pawn capture and on pawn pushes that merely attack a pawn (including wing pushes), so 'break' is broad. Best move is a single 8k-node Stockfish pick: when several moves are near-equal, 'played != best' is not an error (loss column handles that). Structure/wing labels are simple file counts. 'Opportunity' is defined by the engine's best move, i.e. conditioned on a Stockfish choice, not on the Blackthink error.

## 1/3. Rates per break-opportunity move (denominator = break-opportunity moves)

| metric | A8F | A6F | A8F-A6F | 95% CI diff | perm p |
|---|---|---|---|---|---|
| break_opp_played_best | 64.5% [61.5, 67.5] (n=1213) | 62.4% [59.2, 65.4] (n=1209) | 2.1% | [-2.1, 6.3] | 0.322 |
| break_opp_played_any_break | 67.7% [64.9, 70.4] (n=1213) | 66.3% [63.3, 69.2] (n=1209) | 1.4% | [-2.5, 5.7] | 0.493 |
| break_opp_played_nonbreak_err | 9.8% [8.1, 11.6] (n=1213) | 11.0% [9.1, 13.1] (n=1209) | -1.2% | [-3.9, 1.5] | 0.389 |
| break_opp_mean_loss | 12.5 [10.6, 14.4] (n=1213) | 11.8 [9.7, 14.1] (n=1209) | 0.7 | [-2.3, 3.5] | 0.668 |
| break_opp_missed_break(any break not played) | 32.3% [29.6, 35.1] (n=1213) | 33.7% [30.8, 36.7] (n=1209) | -1.4% | [-5.7, 2.5] | 0.493 |
| nonbreak_played_best | 53.8% [52.8, 55.0] (n=10151) | 53.0% [51.8, 54.0] (n=10094) | 0.9% | [-0.6, 2.5] | 0.259 |
| nonbreak_mean_loss | 10.5 [8.0, 12.1] (n=10151) | 12.6 [11.8, 13.5] (n=10094) | -2.1 | [-4.8, -0.3] | 0.019 |
| nonbreak_err_rate | 8.6% [7.9, 9.4] (n=10151) | 9.5% [8.7, 10.3] (n=10094) | -0.8% | [-1.9, 0.3] | 0.130 |
| break_opp_err_rate | 9.8% [8.1, 11.6] (n=1213) | 11.0% [9.1, 13.1] (n=1209) | -1.2% | [-3.9, 1.5] | 0.390 |

Break-opportunity minus non-break mean loss (cp), per net:

- A8F: 2.0 cp, CI [-0.5, 5.0], within-game label-shuffle perm p = 0.621
- A6F: -0.8 cp, CI [-3.1, 1.5], within-game label-shuffle perm p = 0.541

## 2. Splits (break-opportunity moves only)

Rate of playing any break / playing the best move / mean loss (cp), A8F vs A6F; diff CIs are game-cluster bootstrap.

### Centre structure

| value | n A8F/A6F | any break A8F | A6F | diff [CI] | best A8F | A6F | loss A8F | A6F | loss diff [CI] |
|---|---|---|---|---|---|---|---|---|---|
| closed-centre(>=5 d/e pawns) | 29/30 | 58.6% | 70.0% | -11.4% [-45.0, 21.0] | 55.2% | 60.0% | 19.9 | 19.0 | 0.8 [-17.7, 21.3] |
| open-centre(<=2) | 530/521 | 69.4% | 69.7% | -0.2% [-5.7, 5.4] | 67.7% | 67.0% | 9.7 | 10.9 | -1.2 [-4.9, 2.6] |
| semi-open-centre(3-4) | 654/658 | 66.7% | 63.4% | 3.3% [-2.0, 9.6] | 62.2% | 58.8% | 14.4 | 12.2 | 2.2 [-2.2, 6.4] |

### Wing of best break

| value | n A8F/A6F | any break A8F | A6F | diff [CI] | best A8F | A6F | loss A8F | A6F | loss diff [CI] |
|---|---|---|---|---|---|---|---|---|---|
| C(d-e) | 383/339 | 70.0% | 66.1% | 3.9% [-3.0, 11.4] | 66.3% | 61.4% | 13.1 | 10.6 | 2.5 [-2.6, 7.6] |
| K(f-h) | 335/374 | 67.8% | 64.4% | 3.3% [-4.0, 10.8] | 65.7% | 61.0% | 13.4 | 14.7 | -1.3 [-6.9, 4.4] |
| Q(a-c) | 495/496 | 65.9% | 67.7% | -1.9% [-7.9, 4.4] | 62.2% | 64.1% | 11.4 | 10.4 | 0.9 [-3.0, 5.0] |

### Phase

| value | n A8F/A6F | any break A8F | A6F | diff [CI] | best A8F | A6F | loss A8F | A6F | loss diff [CI] |
|---|---|---|---|---|---|---|---|---|---|
| 12-17 | 417/448 | 70.3% | 64.3% | 6.0% [-0.3, 12.7] | 66.2% | 60.7% | 10.3 | 10.5 | -0.2 [-4.3, 3.4] |
| 18-24 | 458/442 | 65.3% | 66.7% | -1.5% [-8.0, 5.3] | 62.9% | 61.3% | 12.0 | 13.5 | -1.5 [-6.3, 3.4] |
| 25-30 | 338/319 | 67.8% | 68.3% | -0.6% [-7.8, 7.1] | 64.5% | 66.1% | 15.8 | 11.3 | 4.5 [-1.6, 10.4] |

### Queens

| value | n A8F/A6F | any break A8F | A6F | diff [CI] | best A8F | A6F | loss A8F | A6F | loss diff [CI] |
|---|---|---|---|---|---|---|---|---|---|
| queens-off | 252/200 | 72.2% | 75.5% | -3.3% [-11.7, 4.9] | 69.4% | 73.5% | 8.5 | 7.3 | 1.1 [-3.5, 5.7] |
| queens-on | 961/1009 | 66.5% | 64.4% | 2.1% [-2.3, 6.6] | 63.2% | 60.2% | 13.5 | 12.7 | 0.9 [-2.7, 4.2] |

### Pawn majority on break wing (own - enemy)

| value | n A8F/A6F | any break A8F | A6F | diff [CI] | best A8F | A6F | loss A8F | A6F | loss diff [CI] |
|---|---|---|---|---|---|---|---|---|---|
| equal | 688/681 | 65.7% | 64.3% | 1.4% [-3.8, 6.7] | 61.6% | 59.8% | 12.2 | 12.6 | -0.4 [-4.2, 3.1] |
| own-majority | 316/273 | 67.7% | 67.0% | 0.7% [-6.9, 9.4] | 65.2% | 63.0% | 13.8 | 10.6 | 3.2 [-2.7, 8.9] |
| own-minority | 209/255 | 74.2% | 70.6% | 3.6% [-4.9, 12.1] | 72.7% | 68.6% | 11.3 | 11.0 | 0.4 [-6.7, 7.5] |

### Semi-open files

| value | n A8F/A6F | any break A8F | A6F | diff [CI] | best A8F | A6F | loss A8F | A6F | loss diff [CI] |
|---|---|---|---|---|---|---|---|---|---|
| semi-open-files<=2 | 848/837 | 66.4% | 64.8% | 1.6% [-3.3, 6.7] | 62.6% | 61.2% | 11.8 | 11.8 | 0.0 [-3.5, 3.3] |
| semi-open-files>=3 | 365/372 | 70.7% | 69.6% | 1.1% [-6.0, 8.7] | 68.8% | 65.1% | 13.9 | 11.7 | 2.2 [-3.8, 7.5] |

## 4. Matched strata (Mantel-Haenszel)

Strata = opponent x colour x phase x eval_before bucket. OR>1: more events in the exposed group.

| comparison | MH OR | 95% CI (cluster bootstrap) | n |
|---|---|---|---|
| A8F: err odds break-opp vs nonbreak | 1.16 | [0.91, 1.42] | 11364 |
| A8F: played-not-best odds break-opp vs nonbreak | 0.65 | [0.56, 0.73] | 11364 |
| A6F: err odds break-opp vs nonbreak | 1.19 | [0.94, 1.43] | 11303 |
| A6F: played-not-best odds break-opp vs nonbreak | 0.68 | [0.58, 0.77] | 11303 |
| break-opps: err odds A8F vs A6F | 0.87 | [0.63, 1.24] | 2422 |
| break-opps: not-playing-any-break odds A8F vs A6F | 0.93 | [0.77, 1.16] | 2422 |
| nonbreak: err odds A8F vs A6F (control) | 0.92 | [0.83, 1.05] | 20245 |

## 5. Unclassified errors (no flag; loss >= 50)

758 of 2081 errors have primary theme 'other' (prompt cited 758). Mean loss 85 cp. Marginals: `{"played_kind": {"rook-quiet": 163, "queen-quiet": 140, "knight-quiet": 103, "bishop-quiet": 100, "pawn-quiet": 72, "king-quiet": 46, "knight-capture": 29, "rook-capture": 28, "queen-capture": 27, "bishop-capture": 23, "rook-lift": 20, "castling": 6, "pawn-capture": 1}, "best_kind": {"queen-quiet": 149, "pawn-quiet": 143, "knight-quiet": 114, "bishop-quiet": 112, "rook-quiet": 111, "king-quiet": 34, "rook-capture": 23, "queen-capture": 23, "knight-capture": 18, "bishop-capture": 15, "rook-lift": 13, "pawn-capture": 2, "castling": 1}, "eval_bucket": {"<-100": 265, "-100..-30": 144, ">100": 144, "-30..30": 110, "30..100": 95}, "phase": {"25-30": 316, "18-24": 287, "12-17": 155}, "best_is_check": 22, "best_is_quiet_piece": 520, "best_is_rook_lift": 13, "best_is_king_move": 34, "best_is_queen_move": 172, "best_is_castling": 1, "played_is_king_move": 46, "played_is_queen_move": 167}`

| pattern (played kind | best kind) | n | share | mean loss | best gives check | king dist<=4 | enemy-half dest | 5 examples (largest loss) |
|---|---|---|---|---|---|---|---|---|
| played queen-quiet | best queen-quiet | 80 | 11% | 82 | 6% | 0% | 15% | A6F/fable-5.2 g2 m29; A8F/sonnet-5.5 g12 m17; A6F/stash-37 g3 m30; A6F/opus-5.5 g12 m17; A6F/stash-37 g40 m21 |
| played rook-quiet | best rook-quiet | 62 | 8% | 83 | 3% | 3% | 6% | A6F/stash-37 g48 m20; A8F/fable-5.2 g79 m28; A6F/opus-5.5 g12 m27; A8F/stash-33 g86 m23; A8F/fable-5.2 g51 m30 |
| played pawn-quiet | best pawn-quiet | 49 | 6% | 78 | 0% | 2% | 39% | A6F/stash-37 g3 m21; A6F/stash-33 g94 m21; A8F/stash-30 g31 m18; A6F/opus-5.5 g64 m28; A8F/fable-5.2 g91 m22 |
| played knight-quiet | best knight-quiet | 47 | 6% | 94 | 9% | 2% | 34% | A8F/fable-5.2 g63 m25; A6F/stash-37 g69 m30; A6F/stash-37 g24 m24; A6F/fable-5.2 g82 m30; A8F/stash-37 g2 m25 |
| played bishop-quiet | best bishop-quiet | 39 | 5% | 72 | 0% | 0% | 15% | A6F/fable-5.2 g32 m22; A8F/stash-37 g2 m20; A6F/fable-5.2 g77 m30; A6F/opus-5.5 g77 m29; A8F/stash-37 g98 m25 |
| played rook-quiet | best knight-quiet | 26 | 3% | 97 | 0% | 0% | 4% | A6F/opus-5.5 g78 m29; A8F/opus-5.5 g34 m23; A6F/opus-5.5 g57 m19; A6F/stash-30 g34 m28; A6F/sonnet-5.5 g23 m18 |
| played rook-quiet | best bishop-quiet | 25 | 3% | 80 | 0% | 4% | 0% | A8F/stash-37 g81 m20; A6F/stash-37 g22 m30; A6F/sonnet-5.5 g2 m21; A6F/stash-33 g87 m30; A6F/fable-5.2 g40 m25 |
| played rook-capture | best rook-capture | 23 | 3% | 67 | 9% | 0% | 48% | A8F/fable-5.2 g80 m25; A8F/stash-33 g96 m20; A6F/stash-33 g11 m21; A6F/stash-30 g100 m23; A8F/sonnet-5.5 g52 m23 |
| played rook-quiet | best pawn-quiet | 23 | 3% | 88 | 0% | 4% | 0% | A6F/stash-37 g52 m21; A8F/fable-5.2 g44 m28; A8F/opus-5.5 g86 m23; A8F/fable-5.2 g70 m24; A6F/opus-5.5 g3 m27 |
| played queen-quiet | best pawn-quiet | 20 | 3% | 87 | 0% | 0% | 10% | A8F/sonnet-5.5 g26 m28; A8F/stash-33 g58 m27; A6F/fable-5.2 g36 m27; A6F/opus-5.5 g57 m26; A8F/stash-37 g86 m17 |
| played knight-quiet | best pawn-quiet | 19 | 3% | 81 | 0% | 0% | 32% | A6F/fable-5.2 g30 m25; A6F/stash-37 g76 m21; A6F/stash-37 g4 m21; A6F/fable-5.2 g2 m18; A6F/stash-33 g85 m21 |
| played queen-capture | best queen-capture | 19 | 3% | 94 | 16% | 0% | 79% | A8F/sonnet-5.5 g28 m18; A8F/fable-5.2 g14 m26; A8F/stash-33 g63 m22; A6F/sonnet-5.5 g83 m29; A6F/stash-30 g28 m29 |

Short list (no FENs): `artifacts/n6-midgame-themes/unclassified_errors_DIAGNOSTIC_ONLY.csv` (DIAGNOSTIC ONLY).

## Status of statements

- PROVEN (descriptive, on this data only): the counts, rates and CIs above, as computed; CIs account for within-game dependence but not for opponent/seed heterogeneity beyond games.
- HYPOTHESIS: that any gap reflects a real 'break weakness' of the net rather than judge noise, the broad `is_break` definition, or opponent-specific effects; pattern labels in section 5 are descriptive clusters, not causes.
- No strength claim is made; an Elo effect of any change would need an SPRT.

DIAGNOSTIC ONLY - Stockfish judge data must never enter training sets.
