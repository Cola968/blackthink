## 1. Results per opponent (Blackthink A11W perspective)

| opponent | CCRL blitz ref (status) | games | W | D | L | score % | rel. Elo | 90 % CI | 95 % CI | 99 % CI | bootstrap sd | white % | black % |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| stash-33 | 3273+/-14 (verbatim) | 100 | 35 | 50 | 15 | 60.00 | +70.44 | +27.85 .. +115.23 | +20.87 .. +123.02 | +6.95 .. +138.99 | 26.10 | 60.00 | 60.00 |
| zangdar-2.30 | 3288+/-16 (verbatim) | 100 | 45 | 39 | 16 | 64.50 | +103.73 | +59.64 .. +151.35 | +48.96 .. +159.78 | +31.35 .. +181.70 | 28.78 | 65.00 | 64.00 |
| drofa-4.1.0 | 3287+/-10 (verbatim) | 100 | 37 | 38 | 25 | 56.00 | +41.89 | -6.95 .. +92.46 | -17.39 .. +99.95 | -34.86 .. +119.11 | 30.02 | 57.00 | 55.00 |
| cadie-2.1 | 3283+/-11 (verbatim) | 100 | 34 | 31 | 35 | 49.50 | -3.47 | -56.07 .. +48.96 | -63.23 .. +56.07 | -81.37 .. +77.71 | 31.21 | 58.00 | 41.00 |
| blackmarlin-5.0 | 3283+/-14 (verbatim) | 100 | 30 | 49 | 21 | 54.50 | +31.35 | -10.43 .. +74.06 | -17.39 .. +81.37 | -31.35 .. +96.19 | 25.22 | 56.00 | 53.00 |
| princhess-0.19.0 | 3285+/-14 (verbatim) | 100 | 33 | 49 | 18 | 57.50 | +52.51 | +10.43 .. +96.19 | +0.00 .. +103.73 | -17.39 .. +123.02 | 26.87 | 64.00 | 51.00 |

Rel. Elo = logistic Elo of the score against this opponent (no reference value needed). Decimal places are for reproducibility only; they are NOT measurement accuracy.

## 2. Joint estimate (verified CCRL-Blitz references only)

Opponents used: stash-33, zangdar-2.30, drofa-4.1.0, princhess-0.19.0, blackmarlin-5.0, cadie-2.1  (games 600)

**Joint ML estimate: R = 3332.14** (quick-test performance on CCRL-Blitz-scale references at 10+0.1; NOT a CCRL rating).

- sd from games only (pair bootstrap): 11.38; sd incl. reference uncertainty: 11.57
- 90 % CI: 3313.21 .. 3351.33
- 95 % CI: 3309.67 .. 3355.03
- 99 % CI: 3302.86 .. 3361.65

### Hypotheses (normal approximation with sd incl. reference uncertainty)

| H (Elo) | z | two-sided p | rel. likelihood exp(-z^2/2) |
|---|---|---|---|
| 3100 | +20.06 | 0.0000 | 0.0000 |
| 3150 | +15.74 | 0.0000 | 0.0000 |
| 3200 | +11.42 | 0.0000 | 0.0000 |
| 3250 | +7.10 | 0.0000 | 0.0000 |
| 3300 | +2.78 | 0.0055 | 0.0211 |
| 3350 | -1.54 | 0.1227 | 0.3038 |
| 3400 | -5.86 | 0.0000 | 0.0000 |

### Sensitivity: leave one reference out

| removed | R | change |
|---|---|---|
| stash-33 | 3329.92 | -2.22 |
| zangdar-2.30 | 3320.58 | -11.56 |
| drofa-4.1.0 | 3332.79 | +0.65 |
| princhess-0.19.0 | 3331.07 | -1.07 |
| blackmarlin-5.0 | 3335.72 | +3.59 |
| cadie-2.1 | 3342.86 | +10.72 |

### Stash family vs independent engines

- Stash family (verified: Stash 33): R = 3343.44 (games 100; engines stash-33)
- independent engines: R = 3329.92 (games 500; engines zangdar-2.30, drofa-4.1.0, princhess-0.19.0, blackmarlin-5.0, cadie-2.1)

### Running estimate (verified-reference games only, chronological, every 100 games)

| games | R |
|---|---|
| 100 | 3343.44 |
| 200 | 3367.43 |
| 300 | 3354.34 |
| 400 | 3335.28 |
| 500 | 3331.07 |
| 600 | 3332.14 |

### Method comparison

- joint score-equation ML: 3332.14
- unweighted mean of per-engine absolute estimates: 3332.58
- game-weighted mean: 3332.58

### Consistency between references (systematic bias check)

| engine | per-engine abs. estimate | deviation from joint |
|---|---|---|
| stash-33 | 3343.44 | +11.30 |
| zangdar-2.30 | 3391.73 | +59.59 |
| drofa-4.1.0 | 3328.89 | -3.25 |
| princhess-0.19.0 | 3337.51 | +5.37 |
| blackmarlin-5.0 | 3314.35 | -17.79 |
| cadie-2.1 | 3279.53 | -52.61 |

Spread between per-engine estimates: sd 33.67 vs mean per-engine sampling sd 28.03 (spread >> sampling sd => opponent-specific effects / style bias).

## 3. Colours and openings (all opponents)

- Blackthink as White: 60.00 % (300 games); as Black: 54.00 % (300 games)
- openings with >=3 pairs: weakest 5 (pair idx, mean pair score, n): 13:0.38(6), 44:0.38(6), 6:0.42(6), 29:0.42(6), 7:0.46(6)
- strongest 5: 15:0.71(6), 40:0.71(6), 16:0.75(6), 39:0.79(6), 19:0.83(6)

- pairs with a recorded forfeit/time loss/illegal move: 2
- valid games total: 600

## 4. Pentanomial per opponent (0, 0.5, 1, 1.5, 2 pair points)

- stash-33: [1, 10, 14, 18, 7]
- zangdar-2.30: [1, 8, 13, 17, 11]
- drofa-4.1.0: [5, 7, 17, 13, 8]
- cadie-2.1: [6, 14, 13, 9, 8]
- blackmarlin-5.0: [2, 12, 15, 17, 4]
- princhess-0.19.0: [2, 10, 16, 15, 7]