
# World Championship Benchmark (MAX-A2, Netz Mirror AVG3, 10+0.1, 1 Thread, 64 MB, ohne Ponder, ohne Tablebases)

Interne Messung auf Ryzen 7 5700X, kein CCRL-Ergebnis. Unter 40 Partien je Gegner ist jede Einzelzahl eine kleine Stichprobe.

| Gegner (gemeldete Version) | CCRL Blitz | Partien/geplant | S/R/N | Punkte | Elo-Differenz [95 %] | Ø Züge | Zeitüberschr. K/G | Stand |
|---|---:|---:|---|---:|---|---:|---|---|
| stash-37 | 3421 | 40/40 | 7/18/15 | 40 % | -70 [-156, +7] | 76 | 0/0 | undecided |
| zangdar-2.30 | 3288 | 40/40 | 31/6/3 | 85 % | +301 [+197, +487] | 73 | 0/0 | undecided |
| drofa-4.1.0 | 3287 | 40/40 | 20/14/6 | 68 % | +127 [+44, +228] | 74 | 0/0 | undecided |
| blackmarlin-5.0 | 3283 | 40/40 | 16/14/10 | 58 % | +53 [-33, +145] | 77 | 0/0 | undecided |
| cadie-2.1 | 3284 | 40/40 | 19/17/4 | 69 % | +137 [+60, +230] | 73 | 0/0 | undecided |
| Stockfish 8 64 BMI2 | nicht verifiziert | 80/80 | 26/31/23 | 52 % | +13 [-47, +74] | 73 | 0/0 | undecided |
| Stockfish 10 64 POPCNT | 3512 | 40/40 | 3/13/24 | 24 % | -203 [-316, -119] | 71 | 0/0 | undecided |
| Stockfish 11 64 BMI2 | 3564 | 40/40 | 5/17/18 | 34 % | -117 [-209, -39] | 75 | 0/0 | undecided |
| Stockfish 12 | 3657 | 40/40 | 2/6/32 | 12 % | -338 [-544, -232] | 72 | 0/0 | undecided |
| Stockfish 19 | 3793 | 40/40 | 0/6/34 | 8 % | -436 [-679, -330] | 57 | 0/0 | undecided |
| Stockfish 6 64 BMI2 | nicht verifiziert | 20/20 | 11/6/3 | 70 % | +147 [+27, +317] (klein) | 70 | 0/0 | undecided |
| Stockfish 7 64 BMI2 | nicht verifiziert | 60/60 | 23/24/13 | 58 % | +58 [-9, +130] | 72 | 0/0 | undecided |
| Stockfish 9 64 BMI2 | nicht verifiziert | 80/80 | 20/31/29 | 44 % | -39 [-101, +20] | 73 | 0/0 | undecided |
| Stockfish 15 | 3741 | 20/20 | 0/3/17 | 8 % | -436 [-1200, -297] (klein) | 59 | 0/0 | undecided |
| Stockfish 17 | 3777 | 20/20 | 0/3/17 | 8 % | -436 [-1200, -297] (klein) | 55 | 0/0 | undecided |
| Ethereal 12.75 (PEXT) | 3425 | 30/30 | 7/12/11 | 43 % | -47 [-150, +49] (klein) | 74 | 0/0 | undecided |
| Berserk 6 | 3460 | 30/30 | 3/17/10 | 38 % | -83 [-170, -5] (klein) | 74 | 0/0 | undecided |
| RubiChess 2.1  NN-cf8c5 (bmi2) | 3454 | 30/30 | 3/18/9 | 40 % | -70 [-153, +5] (klein) | 67 | 0/0 | undecided |
| Arasan 25.3 | 3632 | 30/30 | 0/8/22 | 13 % | -325 [-497, -228] (klein) | 74 | 0/0 | undecided |
| Reckless 0.6.0 | 3378 | 30/30 | 4/19/7 | 45 % | -35 [-113, +40] (klein) | 89 | 0/0 | undecided |
| Obsidian 7.0 | 3573 | 30/30 | 0/10/20 | 17 % | -280 [-419, -190] (klein) | 93 | 0/0 | undecided |
| PlentyChess | 3593 | 30/30 | 2/8/20 | 20 % | -241 [-400, -140] (klein) | 75 | 0/0 | undecided |
| Alexandria 3.5 | 3404 | 30/30 | 7/14/9 | 47 % | -23 [-118, +68] (klein) | 90 | 0/0 | undecided |
| Koivisto 8.0 | 3592 | 30/30 | 0/6/24 | 10 % | -382 [-613, -274] (klein) | 85 | 0/0 | undecided |

## Geschätzte Spielstärke

- Gemeinsame Schätzung über alle Gegner mit verifiziertem Wert: **3373** (670 Partien)
- Statistisch (nur Stichprobe, 95 %): ±20
- Systematisch, gemessen an der Streuung der Einzelleistungen je Gegner: Standardabweichung 73 Elo, Spanne 3210 bis 3589
- Nicht quantifiziert: Fehler der CCRL-Werte (±7 bis ±19), andere Hardware und Zeitkontrolle (CCRL Blitz entspricht 2'+1"), keine Tablebases.

## Stockfish-Generationen

6: 70 % (20) → 7: 58 % (60) → 8: 52 % (80) → 9: 44 % (80) → 10: 24 % (40) → 11: 34 % (40) → 12: 12 % (40) → 15: 8 % (20) → 17: 8 % (20) → 19: 8 % (40)

Stärkste Engine (verifizierter Wert) mit mindestens einem Sieg: Stockfish 12 (3657)
Stärkste Engine mit mindestens 50 % der Punkte: zangdar-2.30 (3288, 40 Partien)
Stockfish 19: 40 Partien, S/R/N 0/6/34

Auswahl (Regel: Siege gegen die höchstbewerteten Gegner, Niederlagen gegen die niedrigstbewerteten, jeweils die kürzesten): BENCHMARK-PARTIEN.pgn

## Schwächen und DataForge Ultra

Beobachtet: 380 Niederlagen in 910 Partien, davon 325 mit höchstens 12 Figuren am Ende.
Hypothesen (nicht belegt): Aus Endständen allein folgt keine Ursache; als Trainingsschwerpunkt erst nach Positionsanalyse der verlorenen Partien festlegen.
