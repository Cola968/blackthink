# Blackthink V0.2 auf dem Ryzen 7 5700X

Unabhängig gemessen am 6. Dezember 2026. Getestet wurde der unveränderte Quellstand [`e03650126bf68c7e7b45c2c18c9c4677a6a9f985`](https://github.com/Cola968/blackthink/commit/e03650126bf68c7e7b45c2c18c9c4677a6a9f985) aus `claude/search-v02`. Die späteren QA-Korrekturen für diesen Stand liegen separat auf `codex/validation-v02`.

## Windows-Release und Funktionstests

AMD Ryzen 7 5700X, Windows x64 Build 26300, 32 GB RAM. CMake mit Ninja und LLVM-MinGW 20261202, Clang 23.1.7. Kompiliert mit `-O3 -DNDEBUG -march=znver3 -mavx2` und statisch gelinkter C++-Laufzeit. AVX2-Instruktionen sind im erzeugten PE enthalten. Die Benchmarkkonfiguration verwendet die CPU.

| Prüfung | Unabhängig bestätigt |
|---|---|
| CTest perft | 14 Sollwerte und FEN-Rundläufe bestanden |
| CTest search | Such-, Zobrist-, Matt-, Remis- und Zeitsteuerungstests bestanden |
| CTest uci | Handshake, Positionshistorie, Ressourcenlimits, stop, ponder und quit bestanden |
| Unabhängige UCI-Probe | Legale Züge, Matt und Patt, Matt in einem Zug sowie Uhrenparameter bestanden |

Der SHA-256 des Windows-Binary steht in [blackthink.sha256](blackthink.sha256). Das Buildprotokoll, die Testprotokolle und die PE-Importliste liegen neben diesem Bericht.

## Suchgeschwindigkeit

Die Engine suchte mit ihrem eingebauten `bench` auf acht festen Stellungen, je einem Prozess mit einem Suchthread. Nach einem Aufwärmlauf auf Tiefe 5 folgten sieben Messungen pro Tiefe. Die interne monotone Uhr erfasst die gesamte Suite inklusive Iterative Deepening und Ruhesuche. Die Knotenzahl war pro Tiefe konstant. Die Messung lief vor der Turnierserie ohne parallel laufende Engine-Partien.

| Tiefe | Suchknoten je Lauf | Median NPS | Minimum–Maximum NPS |
|---:|---:|---:|---:|
| 5 | 1 548 873 | 474 241 | 411 824-514 404 |
| 6 | 7 586 499 | 493 110 | 450 397-515 212 |

Das Entwicklungsteam berichtete zuvor 1 548 873 Suchknoten bei Tiefe 5 für `a112890` auf Linux. Der Windows-Build bestätigt diese Suchsignatur unabhängig. [Gemeldeter Entwicklungsstand](https://github.com/Cola968/blackthink/tree/e03650126bf68c7e7b45c2c18c9c4677a6a9f985/docs/test-logs/v0.2)

## UCI-Turnierserie

fastchess 1.8.3-alpha, Windows x64, Build `d7b47e8`. Je Referenz 36 Eröffnungen mit beiden Farbzuweisungen. Alle drei Matches verwendeten dieselben 36 EPD-Stellungen in derselben Reihenfolge mit Seed 20261206. Bedenkzeit **5 s + 0,05 s pro Zug**, höchstens sechs parallele Partien, ein Thread pro Engine und 16 MiB Hash bei den Referenzen. Blackthink V0.2 besitzt keine Transpositionstabelle. Die beiden Stockfish-Profile nutzten `UCI_LimitStrength=true` mit der jeweiligen Stufe und 10 ms Move Overhead. Blackthink lief mit seinen UCI-Defaults. Engine-Neustart nach jeder Partie und Pondering aus. Es gab keine wertungsbasierte Aufgabe- oder Remisadjudikation. [fastchess-Release](https://github.com/Disservin/fastchess/releases/tag/v1.8.3-alpha)

| Referenz | Partien | W/D/L | Score | Δ Elo | 95-%-Intervall | Zeitverluste BT/Ref. |
|---|---:|---:|---:|---:|---|---:|
| Stockfish 19, Profil 1800 | 72 | 26/3/43 | 38,2 % | −83,61 | −293,82 bis +76,46 | 0/0 |
| Stockfish 19, Profil 2400 | 72 | 10/1/61 | 14,6 % | −307,07 | −∞ bis −90,83 | 0/0 |
| Weiss 2.0 | 72 | 0/0/72 | 0,0 % | −∞ | −∞ bis −213,51 | 0/0 |

Score und W/D/L sind aus Sicht von Blackthink. Δ Elo ist die logistische Transformation des Scores. Das zweiseitige 95-%-Intervall verwendet eine Hoeffding-Schranke für die Mittelwerte der Farbpaare unter der Annahme unabhängiger Paare. Ein Score an der Grenze von 0 oder 1 liefert eine unbeschränkte Elo-Schätzung. Die Zeilen gelten jeweils für diesen Gegner, dieses Buch und diese Bedenkzeit. Die Stockfish-Sollstufen sind UCI-Parameter. Für die CCRL-Skala fehlt eine Kalibrierung.

Jede PGN wurde auf legal lesbare Zugfolgen, gültiges Resultat sowie vollständige, eindeutige Farbpaare geprüft. Zeitverluste zählen als reguläre Uhrergebnisse und erscheinen separat. Die PGNs, Matchoptionen, Startstellungen und Ergebnisdaten befinden sich in den Verzeichnissen pro Referenz.

### Referenzquellen

- Stockfish 19 Windows x86-64 Universal, SHA-256 `45bc8e4969147db9c2eb533810637994619bff0eacc81ccfd9854394901bcbd0`. [Stockfish 19](https://github.com/official-stockfish/Stockfish/releases/tag/sf_19)
- Weiss 2.0 aus `0db49c7270f5c6286a983390a5ea2780e1e0c9f4`, lokal mit LLVM-MinGW und BMI2/PEXT kompiliert. SHA-256 `5babb6257a9102c527ceedec17779227a60eae562f7662a00f4eac4950b4b4b7`. [Weiss 2.0](https://github.com/TerjeKir/weiss/tree/v2.0)
- Fishtest `UHO_Lichess_4852_v1.epd` aus `37751b08db745aa02babfa74056dd1168b9da803`, CC0 1.0, entpackter SHA-256 `7a7f6470615a69c6cf23d565417701d38732876f480af90d67b42abade35644a`. Die Auswahl speichert vier EPD-Felder und beginnt die Partie mit zurückgesetzten Halbzugzählern. [Gepinntes Buch und Lizenz](https://github.com/official-stockfish/books/tree/37751b08db745aa02babfa74056dd1168b9da803)

### Reproduktion

Im separaten Quellcheckout von `e036501` mit LLVM-MinGW, CMake und Ninja auf dem PATH bauen.

```powershell
cmake -S . -B build-avx2 -G Ninja -DCMAKE_CXX_COMPILER=clang++ -DCMAKE_BUILD_TYPE=Release '-DCMAKE_CXX_FLAGS_RELEASE=-O3 -DNDEBUG -march=znver3 -mavx2' '-DCMAKE_EXE_LINKER_FLAGS=-static'
cmake --build build-avx2 --verbose
ctest --test-dir build-avx2 -V
./build-avx2/blackthink.exe bench 5
./build-avx2/blackthink.exe bench 6
```

Im Checkout von `codex/benchmarks` liegen die Windows-Werkzeuge unter [benchmarks/windows](../../../benchmarks/windows). Nach der Installation von `requirements.txt` den Binarypfad, das Buch und die Referenzdateien aus den Manifesten einsetzen. Beispiel für das 1800er-Profil.

```powershell
python -m pip install -r benchmarks/windows/requirements.txt
python benchmarks/windows/uci_check.py $bt
python benchmarks/windows/match.py --fastchess $fast --candidate $bt --candidate-commit e03650126bf68c7e7b45c2c18c9c4677a6a9f985 --reference $sf --reference-profile sf19-1800 --openings $book --sample-seed 20261206 --pairs 36 --tc 5+0.05 --concurrency 6 --out results-sf19-1800
python benchmarks/windows/summarize_series.py docs/benchmarks/v0.2-ryzen5700x
```

Die unabhängige [V0.3-A/B-Vorbereitung](../../../benchmarks/windows/V03_AB.md) enthält den Vergleichslauf mit exakten SHAs beider Kandidaten und einem vorab festgelegten Auswertungsplan.
