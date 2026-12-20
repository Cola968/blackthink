## 1. Results per opponent (Blackthink A11W perspective)

| opponent | CCRL blitz ref (status) | games | W | D | L | score % | rel. Elo | 90 % CI | 95 % CI | 99 % CI | bootstrap sd | white % | black % |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| stash-33 | 3273+/-14 (verbatim) | 100 | 26 | 52 | 22 | 52.00 | +13.90 | -27.85 .. +56.07 | -34.86 .. +63.23 | -52.51 .. +81.37 | 25.38 | 53.00 | 51.00 |
| stash-37 | not used: verbatim 3419+/-11 but OUTSIDE the 2950-3400 band (sensitivity only) | 100 | 14 | 45 | 41 | 36.50 | -96.19 | -138.99 .. -52.51 | -151.35 .. -45.42 | -168.40 .. -31.35 | 26.50 | 42.00 | 31.00 |
| stash-30 | 3153+/-16 (verbatim) | 100 | 60 | 30 | 10 | 75.00 | +190.85 | +138.99 .. +246.30 | +130.84 .. +263.42 | +107.54 .. +288.06 | 33.82 | 85.00 | 65.00 |
| stash-25 | not used: no value found (not in the part of the list read) | 100 | 83 | 15 | 2 | 90.50 | +391.57 | +330.23 .. +463.16 | +322.67 .. +494.03 | +301.33 .. +530.72 | 42.15 | 94.00 | 87.00 |
| koivisto-8.0 | not used: verbatim 3592+/-10 (1 CPU) but far OUTSIDE the band; score 8 % = saturated (sensitivity only) | 100 | 0 | 16 | 84 | 8.00 | -424.28 | -511.50 .. -354.50 | -530.72 .. -346.12 | -576.18 .. -322.67 | 47.96 | 11.00 | 5.00 |
| zangdar-2.30 | 3288+/-16 (verbatim) | 320 | 141 | 119 | 60 | 62.66 | +89.90 | +62.55 .. +117.16 | +58.08 .. +122.04 | +49.18 .. +133.19 | 16.48 | 64.06 | 61.25 |
| drofa-4.1.0 | 3287+/-10 (verbatim) | 320 | 116 | 136 | 68 | 57.50 | +52.51 | +29.38 .. +76.11 | +25.02 .. +80.68 | +16.30 .. +89.90 | 14.32 | 58.75 | 56.25 |
| cadie-2.1 | 3283+/-11 (verbatim) | 320 | 116 | 128 | 76 | 56.25 | +43.66 | +20.65 .. +65.92 | +17.39 .. +69.31 | +8.69 .. +78.40 | 13.61 | 57.19 | 55.31 |
| blackmarlin-5.0 | 3283+/-14 (verbatim) | 320 | 86 | 166 | 68 | 52.81 | +19.56 | -3.26 .. +42.56 | -6.52 .. +46.97 | -15.21 .. +54.74 | 13.58 | 58.13 | 47.50 |
| princhess-0.19.0 | 3285+/-14 (verbatim) | 320 | 66 | 158 | 96 | 45.31 | -32.67 | -54.74 .. -10.86 | -58.08 .. -6.52 | -65.92 .. +2.17 | 13.17 | 49.06 | 41.56 |

Rel. Elo = logistic Elo of the score against this opponent (no reference value needed). Decimal places are for reproducibility only; they are NOT measurement accuracy.

## 2. Joint estimate (verified CCRL-Blitz references only)

Opponents used: stash-33, stash-30, zangdar-2.30, drofa-4.1.0, princhess-0.19.0, blackmarlin-5.0, cadie-2.1  (games 1800)

**Joint ML estimate: R = 3318.65** (quick-test performance on CCRL-Blitz-scale references at 10+0.1; NOT a CCRL rating).

- sd from games only (pair bootstrap): 5.91; sd incl. reference uncertainty: 6.61
- 90 % CI: 3307.87 .. 3329.63
- 95 % CI: 3305.81 .. 3331.75
- 99 % CI: 3301.78 .. 3335.67

### Hypotheses (normal approximation with sd incl. reference uncertainty)

| H (Elo) | z | two-sided p | rel. likelihood exp(-z^2/2) |
|---|---|---|---|
| 3100 | +33.09 | 0.0000 | 0.0000 |
| 3150 | +25.52 | 0.0000 | 0.0000 |
| 3200 | +17.96 | 0.0000 | 0.0000 |
| 3250 | +10.39 | 0.0000 | 0.0000 |
| 3300 | +2.82 | 0.0048 | 0.0186 |
| 3350 | -4.74 | 0.0000 | 0.0000 |
| 3400 | -12.31 | 0.0000 | 0.0000 |

### Sensitivity: adding Stash 37.0 (verbatim 3419, outside the requested band)

- R with Stash 37 included: 3318.86 (+0.21 vs main)

### Sensitivity: leave one reference out

| removed | R | change |
|---|---|---|
| stash-33 | 3320.54 | +1.89 |
| stash-30 | 3317.49 | -1.16 |
| zangdar-2.30 | 3306.01 | -12.64 |
| drofa-4.1.0 | 3314.11 | -4.54 |
| princhess-0.19.0 | 3333.36 | +14.71 |
| blackmarlin-5.0 | 3322.19 | +3.54 |
| cadie-2.1 | 3316.90 | -1.75 |

### Stash family vs independent engines

- Stash family (verified: Stash 33): R = 3312.01 (games 200; engines stash-33, stash-30)
- independent engines: R = 3319.40 (games 1600; engines zangdar-2.30, drofa-4.1.0, princhess-0.19.0, blackmarlin-5.0, cadie-2.1)

### Running estimate (verified-reference games only, chronological, every 100 games)

| games | R |
|---|---|
| 100 | 3286.90 |
| 200 | 3312.01 |
| 300 | 3342.49 |
| 400 | 3342.91 |
| 500 | 3352.96 |
| 600 | 3348.77 |
| 700 | 3346.33 |
| 800 | 3347.29 |
| 900 | 3346.95 |
| 1000 | 3343.57 |
| 1100 | 3340.84 |
| 1200 | 3340.99 |
| 1300 | 3337.22 |
| 1400 | 3333.49 |
| 1500 | 3331.02 |
| 1600 | 3324.72 |
| 1700 | 3324.02 |
| 1800 | 3318.65 |

### Method comparison

- joint score-equation ML: 3318.65
- unweighted mean of per-engine absolute estimates: 3318.53
- game-weighted mean: 3319.30

### Consistency between references (systematic bias check)

| engine | per-engine abs. estimate | deviation from joint |
|---|---|---|
| stash-33 | 3286.90 | -31.75 |
| stash-30 | 3343.85 | +25.20 |
| zangdar-2.30 | 3377.90 | +59.25 |
| drofa-4.1.0 | 3339.51 | +20.86 |
| princhess-0.19.0 | 3252.33 | -66.32 |
| blackmarlin-5.0 | 3302.56 | -16.09 |
| cadie-2.1 | 3326.66 | +8.01 |

Spread between per-engine estimates: sd 38.38 vs mean per-engine sampling sd 18.62 (spread >> sampling sd => opponent-specific effects / style bias).

## 3. Colours and openings (all opponents)

- Blackthink as White: 57.33 % (1050 games); as Black: 51.29 % (1050 games)
- openings with >=3 pairs: weakest 5 (pair idx, mean pair score, n): 149:0.30(5), 86:0.35(5), 110:0.35(5), 111:0.35(5), 117:0.35(5)
- strongest 5: 121:0.75(5), 134:0.75(5), 64:0.80(5), 123:0.80(5), 144:0.85(5)

- pairs with a recorded forfeit/time loss/illegal move: 8
- valid games total: 2100

## 4. Pentanomial per opponent (0, 0.5, 1, 1.5, 2 pair points)

- stash-33: [2, 13, 19, 11, 5]
- stash-37: [10, 16, 15, 9, 0]
- stash-30: [2, 3, 5, 23, 17]
- stash-25: [0, 0, 2, 15, 33]
- koivisto-8.0: [36, 12, 2, 0, 0]
- zangdar-2.30: [11, 14, 51, 51, 33]
- drofa-4.1.0: [7, 25, 60, 49, 19]
- cadie-2.1: [6, 30, 55, 56, 13]
- blackmarlin-5.0: [10, 27, 70, 41, 12]
- princhess-0.19.0: [11, 50, 64, 28, 7]