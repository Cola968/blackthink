# Unabhängige Blackthink-Validierung

Stand 6. Dezember 2026. Geprüfte Basis ist [`10f179cf57660e1cc59068b27daab1565e06b266`](https://github.com/Cola968/blackthink/commit/10f179cf57660e1cc59068b27daab1565e06b266) aus `claude/movegen`. Die Korrekturen und QA-Werkzeuge liegen auf `codex/validation`.

## V0.1

Der Entwicklungsstand bringt 14 Perft-Sollwerte für sieben Stellungen mit. Ein nativer Windows-Release-Build und ein separater Build mit ASan und UBSan bestätigten alle 14. Der unabhängige Vergleich mit Stockfish 19 bestätigte zusätzlich jede Wurzelzugzahl für alle Tiefen von 1 bis zum höchsten jeweiligen Repository-Referenzwert. Insgesamt stimmten 30 Summen und 30 vollständige Wurzelzuglisten mit ihren Knotenzahlen überein. Die publizierten Sollwerte sind im Chess Programming Wiki nachprüfbar. [Perft Results](https://www.chessprogramming.org/Perft_Results)

| Stellung | Höchste geprüfte Referenztiefe | Knoten |
|---|---:|---:|
| Ausgangsstellung | 5 | 4 865 609 |
| Kiwipete | 4 | 4 085 603 |
| Position 3 | 5 | 674 624 |
| Position 4 | 4 | 422 333 |
| Position 4 gespiegelt | 4 | 422 333 |
| Position 5 | 4 | 2 103 487 |
| Position 6 | 4 | 3 894 594 |

`python-chess` 1.11.2 erzeugte und prüfte mit Seed 20261206 insgesamt 19 426 unterschiedliche Stellungen aus 128 Partien mit bis zu 160 Halbzügen sowie gezielten Teststellungen. Die vollständigen legalen Zugmengen und 583 583 Nachfolge-FENs stimmten im ursprünglichen Release- und Sanitizer-Build überein. Unter den geprüften Zügen waren 401 Rochaden, 65 En-passant-Schläge und 2 716 Umwandlungen. Die Probe prüfte nach jedem Make/Unmake auch Belegungsmasken und alle zwölf Figurenbitboards. Die gezielten Stellungen prüfen unter anderem Rochade durch Schach, En passant mit senkrechter und waagerechter Fesselung, Schlagumwandlung, Doppelschach, Matt und Patt, jeweils auch farbgespiegelt. [python-chess](https://github.com/niklasf/python-chess)

### Befunde und Korrekturen

| Unabhängig bestätigt auf `claude/movegen` | Korrektur auf `codex/validation` |
|---|---|
| Eine akzeptierte En-passant-Angabe ohne schlagbaren Bauern führte in `Position::remove` zu Index 12 in `bb[12]`. UBSan meldete den Zugriff. | Der Parser prüft Zielrang, leeres Zielfeld, leeres Herkunftsfeld und gegnerischen Bauern. Reguläre FENs nach einem Doppelschritt bleiben auch ohne möglichen Schläger gültig. |
| UBSan meldete einen vorzeichenbehafteten Überlauf des Halbzugzählers bei `INT_MAX`. Der Vollzugzähler hatte dieselbe arithmetische Grenze. | Zähler saturieren bei `INT_MAX`. Undo sichert und restauriert beide Werte. Der Parser akzeptiert vier FEN-Felder oder sechs Felder mit gültigen Zählern. |
| Der CLI-Aufruf mit Tiefe 0 zählte 20 Startzüge. Negative und beliebige nichtnumerische Argumente wurden ebenfalls als gültige Aufrufe behandelt. | Tiefe 0 liefert einen Knoten. Ungültige Tiefen lösen einen Fehlerstatus aus. |

Der Parser weist jetzt auch einen angreifbaren gegnerischen König und fehlerhafte Felder zurück. Er prüft grundlegende Stellungsinvarianten. Die Abdeckung schließt keine vollständige retrograde Prüfung beliebiger FENs ein. Dreifache Wiederholung, die 50-Züge-Regel und Zeitmanagement gehören zur späteren Partieführung. Die Windows-Sanitizer-Messung umfasst ASan und UBSan.

Die korrigierte Fassung bestand CTest in Release und ASan/UBSan, erneut alle 30 Stockfish-Vergleiche sowie den Release-Vergleich mit Seed 20261206. Der unabhängige zweite Seed 571407 kam im Sanitizer-Build ohne Diagnose auf 19 571 Stellungen und 584 212 geprüfte Nachfolgezustände, darunter 348 Rochaden, 55 En-passant-Schläge und 3 500 Umwandlungen. Für die beobachteten Fehler sind Regressionstests im Repository vorhanden.

### Benchmark

AMD Ryzen 7 5700X, natives Windows, ein CPU-Thread, LLVM-MinGW 20261202 mit Clang 23.1.7, C++20, Release `-O3 -DNDEBUG`. Die Messzeit läuft intern mit `steady_clock`. Nach einem Aufwärmlauf auf Tiefe 5 folgten sieben Durchläufe der Ausgangsstellung auf Tiefe 6 mit je 119 060 324 Blattknoten. Median des ursprünglichen Builds **26,0 Mio. Perft-Knoten/s**, Spanne **23,9–26,2 Mio.** Die Messung erfasst legale Zuggenerierung, Make/Unmake und Perft-Rekursion. GPU, Suchthreads und Hash sind an diesem Benchmark unbeteiligt.

| Lauf | Sekunden | Mio. Knoten/s |
|---:|---:|---:|
| 1 | 4,98469 | 23,8852 |
| 2 | 4,61571 | 25,7946 |
| 3 | 4,58415 | 25,9721 |
| 4 | 4,54383 | 26,2027 |
| 5 | 4,56042 | 26,1073 |
| 6 | 4,55708 | 26,1264 |
| 7 | 4,54168 | 26,2150 |

Ein einzelner Optimierungsversuch ermittelte das Königsfeld einmal je Stellung. Bei Königszügen prüft er das Zielfeld. Im Windows-Release-Vergleich gegen den bereits korrigierten Stand wechselte die Reihenfolge paarweise zwischen Basis–Kandidat und Kandidat–Basis. Jeder Durchlauf hatte dieselbe Aufwärmtiefe und Knotenzahl wie oben. Der Median betrug 25,53 Mio. gegenüber 26,49 Mio. Knoten/s. Der Median der sieben gepaarten Quotienten ergibt **+3,98 %**. Sechs Paare waren schneller, eines langsamer. Der Versuch misst die Ausgangsstellung bei Tiefe 6.

### Build und Reproduktion

Die folgenden PowerShell-Aufrufe setzen Python 3.12, CMake, Ninja und LLVM-MinGW auf dem PATH voraus. Für die unabhängigen Tests wird außerdem die offizielle Stockfish-19-Binary verwendet. `$sf` bezeichnet ihren absoluten Pfad. [LLVM-MinGW](https://github.com/mstorsjo/llvm-mingw/releases/tag/20261202) · [Stockfish 19](https://github.com/official-stockfish/Stockfish/releases/tag/sf_19)

```powershell
python -m pip install -r validation/requirements.txt
cmake -S . -B build-release -G Ninja -DCMAKE_CXX_COMPILER=clang++ -DCMAKE_BUILD_TYPE=Release
cmake --build build-release
ctest --test-dir build-release -V
clang++ -std=c++20 -O3 -DNDEBUG -Isrc validation/probe.cpp build-release/libbt_core.a -o build-release/probe.exe
python validation/compare.py ./build-release/probe.exe
python validation/perft_reference.py ./build-release/perft.exe $sf
./build-release/probe.exe --bench
```

```powershell
$san = '-fsanitize=address,undefined'
cmake -S . -B build-sanitize -G Ninja -DCMAKE_CXX_COMPILER=clang++ -DCMAKE_BUILD_TYPE=Debug "-DCMAKE_CXX_FLAGS=-O1 -g $san -fno-sanitize-recover=all -fno-omit-frame-pointer"
cmake --build build-sanitize
ctest --test-dir build-sanitize -V
clang++ -std=c++20 -O1 -g $san -fno-sanitize-recover=all -fno-omit-frame-pointer -Isrc validation/probe.cpp build-sanitize/libbt_core.a -o build-sanitize/probe.exe
python validation/compare.py ./build-sanitize/probe.exe --seed 571407
```

## Turniere und V0.2

`validation/match.py` führt pro Eröffnung zwei Partien mit vertauschten Farben aus. Es verwendet feste Bedenkzeiten, einen Spielprozess gleichzeitig, einen Neustart der Engines pro Partie sowie je einen Thread und 16 MiB Hash, sofern die Engine diese UCI-Optionen anbietet. Das feste kleine Buch enthält 16 SAN-Eröffnungen. Für einen größeren Lauf unterstützt das Werkzeug ein EPD-Buch mit festem Auswahl-Seed. Es verfolgt jede ausgewählte Eröffnung anhand der Stellung und prüft PGN, Farbe, Vollständigkeit und reguläre Beendigung. Das Ausgabeverzeichnis enthält die tatsächlichen Startstellungen, den Aufruf, Binär- und Buch-Hashes, UCI-Identitäten, gesetzte Optionen, die PGN, das fastchess-Protokoll und die Statistik.

Die Statistik gibt W/D/L aus Sicht des Kandidaten und die logistische Elo-Differenz aus. Das zweiseitige 95-%-Intervall verwendet eine Hoeffding-Schranke auf dem Mittel der Farbpaare, unter der Annahme unabhängiger Paare. Das berücksichtigt die Abhängigkeit innerhalb eines Paares. Das Intervall ist bei kleinen Stichproben breit und kann an seiner Grenze unbeschränkt sein. Die Schätzung gilt für den jeweiligen Gegner, das Buch und die Bedenkzeit.

| Referenz | Lokal vorbereitet |
|---|---|
| Stockfish 19 | Windows x86-64 Universal, volle Stärke sowie Profile mit `UCI_LimitStrength` und Sollstufen 1320, 1800 und 2400 |
| Weiss 2.0 | Lokaler Release-Build vom gepinnten Tag `v2.0`, mit BMI2/PEXT für den Ryzen 7 5700X |
| fastchess | Native Windows-x64-Ausgabe `v1.8.3-alpha`, Build `d7b47e8` |
| Fishtest-Eröffnungsbuch | `UHO_Lichess_4852_v1.epd` aus `37751b08db745aa02babfa74056dd1168b9da803`, lokal extrahiert, CC0 1.0 laut Book-Repository |

Stockfish, Weiss und fastchess werden separat bezogen. Ihre GPL-Lizenzen befinden sich in den jeweiligen Projekten. Der Stockfish-Build verwendet sein eingebettetes Netz. Die heruntergeladenen Programme, Netze und das externe Buch sind lokale Testabhängigkeiten. [Stockfish](https://github.com/official-stockfish/Stockfish/releases/tag/sf_19) · [Weiss](https://github.com/TerjeKir/weiss/tree/v2.0) · [fastchess](https://github.com/Disservin/fastchess/releases/tag/v1.8.3-alpha) · [Fishtest-Buch und Lizenz](https://github.com/official-stockfish/books/tree/37751b08db745aa02babfa74056dd1168b9da803)

Die offizielle Weiss-PEXT-Binary scheiterte beim Laden einer DLL. Der lokale Build aus `0db49c7270f5c6286a983390a5ea2780e1e0c9f4` verwendete aus dem Weiss-Verzeichnis `src` die oberen `*.c`, `pyrrhic/tbprobe.c` und die `*.c` aus `tuner`, `query`, `noobprobe` und `onlinesyzygy` mit `clang -std=gnu11 -O3 -flto -static -msse3 -mpopcnt -mbmi2 -DUSE_PEXT` sowie `-pthread -lm -lwsock32`.

### Bestätigte Turnier-Probeläufe

| Kandidat | Referenz | Bedenkzeit | Paare | W/D/L | 95-%-Intervall der Elo-Differenz |
|---|---|---|---:|---:|---|
| Stockfish 19 voll | Stockfish 19, Profil 1320 | 2+0,02 s | 2 | 4/0/0 | −553,55 bis +∞ |
| Weiss 2.0 | Stockfish 19, Profil 1800 | 2+0,02 s | 4 | 8/0/0 | −130,19 bis +∞ |

Alle zwölf Partien endeten regulär mit Matt. Die Probeläufe prüften beide Eröffnungsformate und die Farbwechsel. Zusätzlich lieferte die Buchauswahl 200 unterschiedliche Stellungen mit festem Seed. Die PGN-Auswertung wies manipulierte Angaben zur Bedenkzeit und zum Partieende zurück. Die Probeläufe sind für eine Stärkeeinordnung zu klein. Die `UCI_Elo`-Werte sind Sollstufen der Stockfish-Konfiguration.

### V0.2-Abnahme

Auf GitHub waren beim letzten Abgleich `main` und `claude/movegen` vorhanden. V0.2 war noch nicht verfügbar. Damit ist eine Blackthink-Spielstärkemessung offen.

Für einen veröffentlichten V0.2-Commit zuerst den Release-Build, die V0.1-Regressionsprüfungen und `uci_check.py` ausführen. Die UCI-Probe wurde mit Stockfish überprüft und prüft Protokollantworten, Legalität, Matt/Patt, Matt in einem Zug und Uhrenparameter. Danach ein Pilot mit Stockfish 19 im Profil 1320. Für die erste Baseline werden 200 unterschiedliche Farbpaare bei 10+0,1 s aus dem gepinnten Buch mit Seed 20261206 angesetzt. Ein weiteres Match gegen einen Gegner mit weniger einseitigem Pilot-Score gibt eine informativere Elo-Differenz. Die Bedenkzeit und Eröffnungen bleiben je Gegenüberstellung fest. `$bt`, `$commit`, `$fast`, `$sf` und `$book` bezeichnen die lokalen Binärpfade, den exakten V0.2-Commit und das Eröffnungsbuch.

```powershell
python validation/uci_check.py $bt
python validation/match.py --fastchess $fast --candidate $bt --candidate-commit $commit --reference $sf --reference-profile sf19-1320 --pairs 16 --tc 10+0.1 --out build-pilot
python validation/match.py --fastchess $fast --candidate $bt --candidate-commit $commit --reference $sf --reference-profile sf19-1320 --openings $book --sample-seed 20261206 --pairs 200 --tc 10+0.1 --out build-baseline
```
