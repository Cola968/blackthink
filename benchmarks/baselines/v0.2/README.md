# Blackthink V0.2 · Windows-Baseline

## Quelle und Build

| Merkmal | Wert |
|---|---|
| Engine-Commit | `e03650126bf68c7e7b45c2c18c9c4677a6a9f985` |
| Implementierungscommit | `a112890` |
| Git-Quellbaum `src` | `ff23df7eb62a3ed945132096f612a2cc9ac5d731` |
| Build | CMake 4.2.0, Ninja 1.13.0, Release mit C++20 |
| Toolchain | LLVM-MinGW UCRT 20261202, Clang 23.1.7, Ziel `x86_64-w64-windows-gnu` |
| Flags | `-O3 -DNDEBUG -std=gnu++20 -Wall -Wextra`, POSIX-Threads |
| Binary SHA-256 | `6c2ca211a0aebc9e89c05962e53fc3e1c353a6d76c5d418b28bd7c398d805bdb` |
| Rechner | AMD Ryzen 7 5700X, 8 Kerne / 16 logische Prozessoren, Windows 11 x64 |
| Engine-Profil | CPU, ein Suchthread, kein TT-Hash, kein Pondering |
| Funktionstests | 3/3 bestanden (`perft`, `search`, `uci`) |

Der Engine-Commit enthält die Implementierung von `a112890` und die
Entwicklertestprotokolle. `src`, `tests` und `CMakeLists.txt` stimmen zwischen
diesen beiden Commits überein. Das [eingefrorene Quellarchiv](source.zip)
enthält genau diese Build-Eingaben. SHA-256 des Archivs
`c83e32c4b040ca7e533082f66dda319b8c6417d07e5b1177d15f5aeadb1f4c84`.
Der Kontrollbuild aus diesem Archiv unterschied sich vom vermessenen
Programm ausschließlich in vier Bytes zweier PE-Linkerzeitstempel.
Nach dem Nullsetzen der beiden Zeitstempelfelder im COFF- und
Debug-Verzeichnis (Offsets 128 und 75268, je 4 Bytes) war SHA-256 bei
beiden Builds
`c76963f5bc728655065a02f93e99514fa353603591f671a131dd2b84df2497e5`.
[Engine-Commit](https://github.com/Cola968/blackthink/commit/e03650126bf68c7e7b45c2c18c9c4677a6a9f985)
[LLVM-MinGW-Release](https://github.com/mstorsjo/llvm-mingw/releases/tag/20261202)

## Reproduktion

Die folgenden PowerShell-Befehle beginnen im Checkout von
`codex/benchmarks`. LLVM-MinGW, CMake und Ninja müssen im `PATH` liegen.

```powershell
$Commit = 'e03650126bf68c7e7b45c2c18c9c4677a6a9f985'
Expand-Archive benchmarks/baselines/v0.2/source.zip ../blackthink-v02-source
cmake -S ../blackthink-v02-source -B ../blackthink-v02-build -G Ninja -DCMAKE_CXX_COMPILER=clang++ -DCMAKE_BUILD_TYPE=Release -DCMAKE_EXPORT_COMPILE_COMMANDS=ON
cmake --build ../blackthink-v02-build
ctest --test-dir ../blackthink-v02-build -V --timeout 45
$Engine = (Resolve-Path ../blackthink-v02-build/blackthink.exe).Path
Get-FileHash $Engine -Algorithm SHA256
python -m pip install -r benchmarks/requirements.txt
python benchmarks/search_bench.py --candidate $Engine --commit $Commit --out ../blackthink-v02-search
python benchmarks/run.py --candidate $Engine --commit $Commit --build-info benchmarks/baselines/v0.2/build.txt `
  --devi $DeviExe --stockfish $StockfishExe --stockfish-elo 1850 --move-overhead-ms 0 `
  --stop-on-sweep --out ../blackthink-v02-match
```

`$DeviExe` und `$StockfishExe` zeigen auf die offiziellen Windows-Binaries.
Der Benchmark lief mit Python 3.12.14 und `chess` 1.11.2. Die genauen
Optionswerte, Eröffnungs-, Runner- und Binary-Prüfsummen stehen in
`match/run.json` und `search/search.json`. Stellungsbenchmark und Turnier
liefen nacheinander. Das Turnier spielte jede Partie seriell mit gleichen
Eröffnungen und vertauschten Farben je Gegner, 50 ms pro gesuchtem Zug,
250 ms Protokollkulanz, ohne Pondering und mit 16 MiB Hash für die Referenzen.
Alle Engines mit der Option `Move Overhead` erhielten 0 ms.
Der Stockfish-Zielwert 1850 wurde vor dem Lauf angesetzt, weil
V0.2 in Claudes Funktionstest gegen die dort verwendete
Elo-1320-Konfiguration alle zehn Partien gewann. Der neue Pilotlauf
ergab gemischte Resultate, daher blieb das Profil für den Hauptlauf
gleich. Die beiden Zeitkontrollen und Stockfish-Versionen unterscheiden
sich. Der Zielwert ist eine UCI-Einstellung von Stockfish.
[Devi 1.1](https://github.com/thetubelight/devi/releases/tag/v1.1)
[Stockfish 17.1](https://github.com/official-stockfish/Stockfish/releases/tag/sf_17.1)
[Claudes V0.2-Funktionstests](https://github.com/Cola968/blackthink/blob/e03650126bf68c7e7b45c2c18c9c4677a6a9f985/docs/test-logs/v0.2/README.md)

Der Vergleich mit V0.3 verwendet denselben Rechner, Compiler, Stellungssatz
und dieselben Suchgrenzen. Für einen direkten Elo-Vergleich eignen sich
farbgepaarte Partien V0.3 gegen diesen V0.2-Build. Gemeinsame Referenzengines
helfen, solche Ergebnisse gegenüber der bestehenden Baseline einzuordnen.

## Suchmessung

| Profil | Suchen | Ø Tiefe | Ø UCI-NPS | Reale Gesamtzeit |
|---|---:|---:|---:|---:|
| Feste Tiefe 5 | 24 | 5,00 | 679.735 | 8.090,980 ms |
| 100 ms/Zug | 24 | 3,50 | 680.965 | 2.135,784 ms |

Die drei Tiefe-5-Durchläufe über je acht Stellungen summierten sich
jeweils auf **1.548.873 Knoten**. Das ist die knotenbasierte
Regressionssignatur dieses Builds. Die NPS sind der Mittelwert der
letzten pro Stellung gemeldeten UCI-Werte. Die reale Gesamtzeit
summiert die Zeit vom UCI-Aufruf bis `bestmove` und enthält die
Synchronisierung einer neuen Partie. Die UCI-Zeit im zeitbegrenzten
Profil endet mit der letzten abgeschlossenen Iteration und erfasst
gegebenenfalls weniger Zeit als die gesamte Suche.

## Spielstärkemessung

Blackthink erzielte im Pilotlauf **3 Siege, 3 Remis und 14 Niederlagen**.
Im danach gestarteten Hauptlauf waren es **18 Siege, 16 Remis und
66 Niederlagen** über 100 Partien.

| Gegner im Hauptlauf | W/D/L | Score | Δ Elo | 95-%-Intervall | Ø Blackthink-Tiefe | Ø Blackthink-NPS | Ø reale Zugzeit |
|---|---:|---:|---:|---:|---:|---:|---:|
| Devi 1.1 | 0/5/45 | 5,0 % | −512 | [−∞, −130] | 3,86 | 624.067 | 48,42 ms |
| Stockfish 17.1, UCI Elo 1850 | 18/11/21 | 47,0 % | −21 | [−243, +183] | 3,75 | 610.870 | 48,29 ms |

Die Intervalle sind konservative Hoeffding-Intervalle aus 25
Eröffnungspaaren je Gegner, unter der Annahme unabhängiger Paare.
Gegen Devi bleibt selbst das obere Ende klar negativ. Gegen Stockfish
ist der beobachtete Score nahe Gleichstand, das Intervall lässt
eine schwächere wie eine stärkere Spielstärke zu. Die Zahlen gelten
für die beschriebenen Referenzprofile und 50 ms pro Zug.

Alle 120 Partien endeten regulär (101 Matt, 18 dreifache Wiederholung,
eine 50-Züge-Regel). Die Prüfung glich PGN-Ergebnisse, 60 vollständige
Farbpaare und 11.106 Zugdatensätze für beide Engines in den jeweiligen
Partien ab. Der [vollständige Turnierbericht](match/report.md) führt
Pilot, Hauptlauf, Gesamtergebnisse und die Metriken der Referenzengines
auf. [PGN](match/games.pgn) · [Zugmetriken](match/moves.csv) ·
[Stellungsbenchmark](search/search.md) · [Funktionstests](ctest-release.txt)
