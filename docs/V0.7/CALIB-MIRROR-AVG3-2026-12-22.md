# Externe Kalibrierung Mirror AVG3 (Nacht 2026-12-21/22)

Bedingungen: TC 10+0.1, 1 Thread, Hash 64, 2 parallele Partien, Referenz-Binaries und Eröffnungen wie A11W; ~15 % Mirror AVG3 vs Gen16 c0.
Netz-SHA 49aef591…, Engine n7.exe (bc3755f5…). 2108 Partien, alle Partietexte verschieden; 3 Zeitüberschreitungen (alle Gegner Drofa), 0 eigene, 0 Neustarts nach 22:13.
**Keine CCRL-Wertung; 10+0.1 gegen CCRL-Blitz-Referenzwerte. Keine Einreichung.**

## 1. Results per opponent (Kandidat Mirror AVG3)

| opponent | CCRL blitz ref (status) | games | W | D | L | score % | rel. Elo | 90 % CI | 95 % CI | 99 % CI | bootstrap sd | white % | black % |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| gen16-c0 | not used: no verified value | 308 | 50 | 202 | 56 | 49.03 | -6.77 | -25.99 .. +12.41 | -30.54 .. +15.80 | -37.37 .. +23.73 | 11.90 | 55.19 | 42.86 |
| cadie-2.1 | 3283+/-11 (verbatim) | 220 | 74 | 101 | 45 | 56.59 | +46.07 | +20.55 .. +72.08 | +15.80 .. +75.39 | +7.90 .. +85.38 | 15.35 | 59.55 | 53.64 |
| stash-33 | 3273+/-14 (verbatim) | 220 | 88 | 90 | 42 | 60.45 | +73.73 | +46.07 .. +102.35 | +39.65 .. +109.28 | +28.49 .. +119.82 | 17.49 | 64.09 | 56.82 |
| blackmarlin-5.0 | 3283+/-14 (verbatim) | 220 | 60 | 126 | 34 | 55.91 | +41.25 | +18.97 .. +63.88 | +14.22 .. +67.15 | +6.32 .. +77.04 | 13.41 | 56.82 | 55.00 |
| stash-30 | 3153+/-16 (verbatim) | 220 | 121 | 78 | 21 | 72.73 | +170.39 | +141.59 .. +201.54 | +136.05 .. +205.92 | +125.17 .. +217.12 | 17.82 | 78.18 | 67.27 |
| zangdar-2.30 | 3288+/-16 (verbatim) | 230 | 115 | 76 | 39 | 66.52 | +119.28 | +91.16 .. +148.99 | +86.33 .. +154.45 | +75.17 .. +165.57 | 17.36 | 67.39 | 65.65 |
| stash-37 | not used: verbatim 3419+/-11 but OUTSIDE the 2950-3400 band (sensitivity only) | 230 | 33 | 105 | 92 | 37.17 | -91.16 | -117.59 .. -65.73 | -122.68 .. -61.04 | -133.03 .. -51.74 | 15.53 | 42.17 | 32.17 |
| drofa-4.1.0 | 3287+/-10 (verbatim) | 230 | 83 | 98 | 49 | 57.39 | +51.74 | +24.21 .. +79.93 | +19.66 .. +84.72 | +9.07 .. +96.03 | 16.65 | 60.00 | 54.78 |
| princhess-0.19.0 | 3285+/-14 (verbatim) | 230 | 68 | 114 | 48 | 54.35 | +30.29 | +3.02 .. +57.93 | -3.02 .. +62.60 | -12.09 .. +73.59 | 16.84 | 54.35 | 54.35 |

Rel. Elo = logistic Elo of the score against this opponent (no reference value needed). Decimal places are for reproducibility only; they are NOT measurement accuracy.

## 2. Joint estimate (verified CCRL-Blitz references only)

Opponents used: stash-33, stash-30, zangdar-2.30, drofa-4.1.0, princhess-0.19.0, blackmarlin-5.0, cadie-2.1  (games 1570)

**Joint ML estimate: R = 3341.01** (quick-test performance on CCRL-Blitz-scale references at 10+0.1; NOT a CCRL rating).

- sd from games only (pair bootstrap): 6.08; sd incl. reference uncertainty: 6.69
- 90 % CI: 3330.07 .. 3351.98
- 95 % CI: 3327.85 .. 3354.12
- 99 % CI: 3323.93 .. 3358.47

### Hypotheses (normal approximation with sd incl. reference uncertainty)

| H (Elo) | z | two-sided p | rel. likelihood exp(-z^2/2) |
|---|---|---|---|
| 3100 | +36.04 | 0.0000 | 0.0000 |
| 3150 | +28.57 | 0.0000 | 0.0000 |
| 3200 | +21.09 | 0.0000 | 0.0000 |
| 3250 | +13.61 | 0.0000 | 0.0000 |
| 3300 | +6.13 | 0.0000 | 0.0000 |
| 3350 | -1.34 | 0.1787 | 0.4048 |
| 3400 | -8.82 | 0.0000 | 0.0000 |

### Sensitivity: adding Stash 37.0 (verbatim 3419, outside the requested band)

- R with Stash 37 included: 3339.33 (-1.68 vs main)

### Sensitivity: leave one reference out

| removed | R | change |
|---|---|---|
| stash-33 | 3340.05 | -0.95 |
| stash-30 | 3343.30 | +2.29 |
| zangdar-2.30 | 3329.68 | -11.33 |
| drofa-4.1.0 | 3341.41 | +0.41 |
| princhess-0.19.0 | 3345.66 | +4.65 |
| blackmarlin-5.0 | 3343.87 | +2.86 |
| cadie-2.1 | 3343.04 | +2.03 |

### Stash family vs independent engines

- Stash family (verified: Stash 33): R = 3336.28 (games 440; engines stash-33, stash-30)
- independent engines: R = 3342.64 (games 1130; engines zangdar-2.30, drofa-4.1.0, princhess-0.19.0, blackmarlin-5.0, cadie-2.1)

### Running estimate (verified-reference games only, chronological, every 100 games)

| games | R |
|---|---|
| 100 | 3328.42 |
| 200 | 3323.13 |
| 300 | 3332.85 |
| 400 | 3344.44 |
| 500 | 3337.54 |
| 600 | 3328.90 |
| 700 | 3332.20 |
| 800 | 3331.07 |
| 900 | 3332.23 |
| 1000 | 3340.96 |
| 1100 | 3346.04 |
| 1200 | 3347.67 |
| 1300 | 3347.01 |
| 1400 | 3345.83 |
| 1500 | 3342.04 |

### Method comparison

- joint score-equation ML: 3341.01
- unweighted mean of per-engine absolute estimates: 3340.68
- game-weighted mean: 3340.93

### Consistency between references (systematic bias check)

| engine | per-engine abs. estimate | deviation from joint |
|---|---|---|
| stash-33 | 3346.73 | +5.73 |
| stash-30 | 3323.39 | -17.62 |
| zangdar-2.30 | 3407.28 | +66.27 |
| drofa-4.1.0 | 3338.74 | -2.27 |
| princhess-0.19.0 | 3315.29 | -25.72 |
| blackmarlin-5.0 | 3324.25 | -16.75 |
| cadie-2.1 | 3329.07 | -11.94 |

Spread between per-engine estimates: sd 28.85 vs mean per-engine sampling sd 16.41 (spread >> sampling sd => opponent-specific effects / style bias).

## 3. Colours and openings (all opponents)

- Blackthink as White: 59.49 % (1054 games); as Black: 53.13 % (1054 games)
- openings with >=3 pairs: weakest 5 (pair idx, mean pair score, n): 19:0.33(9), 36:0.39(9), 112:0.40(5), 69:0.42(9), 2:0.44(9)
- strongest 5: 28:0.72(9), 62:0.72(9), 76:0.72(9), 107:0.72(9), 47:0.75(9)

- pairs with a recorded forfeit/time loss/illegal move: 3
- valid games total: 2108

## 4. Pentanomial per opponent (0, 0.5, 1, 1.5, 2 pair points)

- gen16-c0: [6, 34, 81, 26, 7]
- cadie-2.1: [2, 23, 35, 44, 6]
- stash-33: [4, 14, 40, 36, 16]
- blackmarlin-5.0: [2, 14, 55, 34, 5]
- stash-30: [1, 6, 21, 56, 26]
- zangdar-2.30: [1, 10, 42, 36, 26]
- stash-37: [17, 38, 48, 11, 1]
- drofa-4.1.0: [6, 17, 39, 43, 10]
- princhess-0.19.0: [5, 27, 37, 35, 11]

# Zusatzauswertung

## A11W comparison (common opponents)

Common verified references: stash-33, stash-30, zangdar-2.30, drofa-4.1.0, princhess-0.19.0, blackmarlin-5.0, cadie-2.1. All games of each run: Mirror R = 3341.0, A11W R = 3318.7.

| opponent | common openings | openings identical | Mirror score % | A11W score % | diff Elo-equivalent (same openings) |
|---|---:|---|---:|---:|---:|
| stash-33 | 50 | 50 of 50 | 61.0 | 52.0 | +63.8 |
| stash-30 | 50 | 50 of 50 | 74.0 | 75.0 | -9.1 |
| zangdar-2.30 | 115 | 115 of 115 | 66.5 | 61.5 | +37.8 |
| drofa-4.1.0 | 115 | 115 of 115 | 57.4 | 56.1 | +9.2 |
| princhess-0.19.0 | 115 | 115 of 115 | 54.3 | 46.1 | +57.5 |
| blackmarlin-5.0 | 110 | 110 of 110 | 55.9 | 52.5 | +23.9 |
| cadie-2.1 | 110 | 110 of 110 | 56.6 | 54.1 | +17.6 |

**Paired difference Mirror - A11W on 665 identical opponent/opening pairs: +29.4 Elo, 95 % CI [+10.6, +48.5]** (different night, same binaries of the references; no shared randomness beyond the opening).

## Stability over time (pairs ordered by rotation round)

| rounds | games | R |
|---|---:|---:|
| 1-5 | 350 | 3342.9 |
| 6-11 | 420 | 3333.1 |
| 12-17 | 420 | 3345.4 |
| 18-23 | 380 | 3343.1 |

## Game length (plies) (calibration games)

| group | games | W/D/L | score % |
|---|---:|---|---:|
| 0-60 | 42 | 2/40/0 | 52.4 |
| 60-100 | 223 | 46/156/21 | 55.6 |
| 100-140 | 522 | 190/218/114 | 57.3 |
| 140-200 | 766 | 357/240/169 | 62.3 |
| 200-2000 | 247 | 47/134/66 | 46.2 |

## Reached endgame (non-pawn material <= 13 points) (calibration games)

| group | games | W/D/L | score % |
|---|---:|---|---:|
| no | 546 | 105/364/77 | 52.6 |
| yes | 1254 | 537/424/293 | 59.7 |

## Endgame type at game end (calibration games)

| group | games | W/D/L | score % |
|---|---:|---|---:|
| queen | 728 | 481/27/220 | 67.9 |
| rook | 287 | 55/163/69 | 47.6 |
| minor | 181 | 1/176/4 | 49.2 |
| pawn | 58 | 0/58/0 | 50.0 |
| no endgame | 546 | 105/364/77 | 52.6 |

Note: grouping by length/phase is descriptive (selection effects: decisive games end earlier); it is not a causal weakness measurement.

## Terminations per opponent

| opponent | checkmate | fifty_moves | insufficient_material | stalemate | threefold_repetition | time_forfeit |
|---|---:|---:|---:|---:|---:|---:|
| blackmarlin-5.0 | 94 | 5 | 5 | 0 | 116 | 0 |
| cadie-2.1 | 119 | 1 | 9 | 0 | 91 | 0 |
| drofa-4.1.0 | 129 | 9 | 11 | 3 | 75 | 3 |
| gen16-c0 | 106 | 8 | 13 | 0 | 181 | 0 |
| princhess-0.19.0 | 116 | 18 | 9 | 1 | 86 | 0 |
| stash-30 | 142 | 4 | 4 | 0 | 70 | 0 |
| stash-33 | 130 | 5 | 5 | 0 | 80 | 0 |
| stash-37 | 125 | 9 | 6 | 0 | 90 | 0 |
| zangdar-2.30 | 154 | 1 | 5 | 0 | 70 | 0 |

## Notable games (by opponent rating, then shortness; no engine analysis)

- Strongest wins: stash-37 pair 88 (W, 87 plies, checkmate); stash-37 pair 76 (W, 115 plies, checkmate); stash-37 pair 48 (W, 121 plies, checkmate); stash-37 pair 47 (W, 125 plies, checkmate); stash-37 pair 114 (W, 127 plies, checkmate); stash-37 pair 25 (B, 128 plies, checkmate)
- Fastest losses: stash-37 pair 4 (W, 60 plies, checkmate); stash-37 pair 26 (W, 70 plies, checkmate); stash-37 pair 92 (B, 71 plies, checkmate); cadie-2.1 pair 83 (W, 78 plies, checkmate); zangdar-2.30 pair 91 (W, 78 plies, checkmate); cadie-2.1 pair 21 (B, 79 plies, checkmate)

## Time forfeits

- drofa-4.1.0 pair 42: candidate Black, candidate points 1.0
- drofa-4.1.0 pair 66: candidate Black, candidate points 1.0
- drofa-4.1.0 pair 80: candidate Black, candidate points 1.0

# Methodik: Referenzwerte, Stash 37, Konfidenzintervall

**Referenzwerte.** CCRL Blitz, Liste vom 12.12.2026 (computerchess.org.uk/ccrl/404), abgelesen am 20.12.; unbezeichnete Zeile = 1 CPU angenommen (Annahme). Stash 33 3273±14, Stash 30 3153±16, Zangdar 2.30 3288±16, Drofa 4.1.0 3287±10, Princhess 0.19.0 3285±14, Blackmarlin 5.0 3283±14, Cadie 2.1 3283±11. Feste Auswahl wie bei A11W, vor der Nacht festgelegt.

**Stash 37 (3419±11)** liegt außerhalb des für die Referenzen festgelegten Bandes 2950–3400 und zählt deshalb nur als Sensitivität. Regel und Auswahl stehen seit der A11W-Kalibrierung fest; der Ausschluss folgt nicht aus dem Ergebnis. Mit Stash 37: 3339,3 statt 3341,0.

**Berechnung.** Maximum-Likelihood über die Logistik-Gleichung (Remis = 1/2). Das berichtete KI zieht Eröffnungspaare je Gegner gemeinsam neu (beide Farben zusammen) und jeden Referenzwert unabhängig aus N(Wert, (±/1,96)²); dass die CCRL-Angabe ein 95-%-Intervall ist, ist eine Annahme.

**Nachprüfung** (`tools/n7_calib_ci_check.py`, 4000 Wiederholungen). Dieselbe Eröffnung wurde gegen mehrere Gegner gespielt; das berücksichtigt das berichtete KI nicht.

| Variante | 95-%-KI |
|---|---|
| Paare je Gegner, ohne Referenzunsicherheit | 3328,9 – 3352,6 |
| Paare je Gegner, mit Referenzunsicherheit (berichtet) | 3327,3 – 3353,8 |
| Cluster über Eröffnungen (400), ohne Referenz | 3328,1 – 3353,6 |
| Cluster über Eröffnungen, mit Referenz | 3327,1 – 3354,7 |
| Cluster, gemeinsamer (voll korrelierter) Referenzfehler | 3322,5 – 3359,4 |

**Nicht im KI enthalten:** systematischer Unterschied zwischen unseren Bedingungen (10+0.1, dieser PC, 2 parallele Partien) und CCRL Blitz (Zeitkontrolle, Hardware, Eröffnungsbuch), und die gegnerabhängige Streuung (Zangdar +66). Diese Fehler sind vermutlich größer als das KI. Die Zahl ist eine Schnelltest-Leistung, kein CCRL-Rating. Auch der Vergleich mit A11W (+29,4) nutzt gepaarte Ziehungen je Gegner und Eröffnung, keine Cluster über Gegner.

**Holdout.** Partien und Eröffnungen dieser Kalibrierung werden nicht für Training, Datenerzeugung, Relabel oder direktes Tuning verwendet. Rohdaten: Branch `claude/analysis-calib-mirror-20261222`.
