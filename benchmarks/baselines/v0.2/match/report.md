# Blackthink-Benchmark

**Status** abgeschlossen · **Partien** 120 · **Zeitbudget** 50 ms/Zug

| Phase | Gegner | Partien | S | R | N | Score | Δ Elo | 95-%-Intervall* |
|---|---|---:|---:|---:|---:|---:|---:|---|
| Pilot | Devi 1.1 | 10 | 0 | 2 | 8 | 10.0% | -382 | [−∞, +153] |
| Pilot | Stockfish 17.1 (UCI Elo 1850) | 10 | 3 | 1 | 6 | 35.0% | -108 | [−∞, +541] |
| Hauptlauf | Devi 1.1 | 50 | 0 | 5 | 45 | 5.0% | -512 | [−∞, -130] |
| Hauptlauf | Stockfish 17.1 (UCI Elo 1850) | 50 | 18 | 11 | 21 | 47.0% | -21 | [-243, +183] |
| Gesamt | Devi 1.1 | 60 | 0 | 7 | 53 | 5.8% | -483 | [−∞, -142] |
| Gesamt | Stockfish 17.1 (UCI Elo 1850) | 60 | 21 | 12 | 27 | 45.0% | -35 | [-239, +146] |

*Konservatives Hoeffding-Intervall auf Farbpaarebene unter der Annahme unabhängiger Eröffnungspaare. Der Elo-Punktschätzer ist bei 0 % und 100 % unbeschränkt. Die Ergebnisse gelten für dieses Setup und diesen Eröffnungssatz.

| Phase | Gegner | Engine | Züge | Ø Tiefe | Ø NPS | Ø UCI ms | Ø real ms |
|---|---|---|---:|---:|---:|---:|---:|
| Pilot | Devi 1.1 | Blackthink | 452 | 4.19 (452) | 785137.45 (452) | 23.95 (452) | 48.39 (452) |
| Pilot | Devi 1.1 | Devi 1.1 | 456 | 9.87 (456) | 7288999.23 (456) | 30.09 (456) | 47.81 (456) |
| Pilot | Stockfish 17.1 (UCI Elo 1850) | Blackthink | 459 | 3.68 (459) | 727746.78 (459) | 21.14 (459) | 45.99 (459) |
| Pilot | Stockfish 17.1 (UCI Elo 1850) | Stockfish 17.1 (UCI Elo 1850) | 460 | 23.90 (460) | 1753788.75 (460) | 48.88 (460) | 49.95 (460) |
| Hauptlauf | Devi 1.1 | Blackthink | 2366 | 3.86 (2366) | 624066.92 (2366) | 22.35 (2366) | 48.42 (2366) |
| Hauptlauf | Devi 1.1 | Devi 1.1 | 2386 | 9.38 (2386) | 6018562.54 (2386) | 29.38 (2386) | 47.57 (2386) |
| Hauptlauf | Stockfish 17.1 (UCI Elo 1850) | Blackthink | 2264 | 3.75 (2264) | 610869.55 (2264) | 22.28 (2264) | 48.29 (2264) |
| Hauptlauf | Stockfish 17.1 (UCI Elo 1850) | Stockfish 17.1 (UCI Elo 1850) | 2263 | 20.54 (2263) | 1514592.11 (2263) | 49.20 (2263) | 50.59 (2263) |

Zahlen in Klammern geben den Stichprobenumfang je Metrik an. Die reale Zugzeit enthält Protokoll- und Planungsaufwand. Details stehen in `run.json`, Einzelzüge in `moves.csv`, Partien in `games.pgn`.
