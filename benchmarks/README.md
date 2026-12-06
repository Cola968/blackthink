# Blackthink-Spielstärkebenchmark

Die [Windows-AVX2-Baseline von V0.2](../docs/benchmarks/v0.2-ryzen5700x/README.md)\nenthält die 216 Partien gegen drei Referenzstärken und Suchmessungen auf dem Ryzen 7 5700X. Die eingefrorene [Windows-Baseline](baselines/v0.2/README.md) dokumentiert den separaten Entwicklungsbuild. Der [V0.3-A/B-Plan](windows/V03_AB.md) ergänzt den unabhängigen A/B-Runner.\n
Der Runner startet mit einer UCI-Prüfung aller Teilnehmer. Danach spielt Blackthink
20 Pilotpartien und bei vollständigem Pilotlauf automatisch 100 weitere Partien.
Je Gegner sind das 10 Pilot- und 50 Hauptpartien. Jede der 30 fest eingecheckten
Eröffnungen wird gegen beide Gegner mit vertauschten Farben gespielt. Die ersten
fünf Eröffnungen gehören dem Pilotlauf.

## Voraussetzungen

- Python 3.11 oder neuer und `python -m pip install -r benchmarks/requirements.txt`.
- Blackthink als C++20-Release-Build aus dem zu messenden Commit, mit einem
  ausführbaren UCI-Ziel. Bei CMake und Ninja aus dem Engine-Checkout:

  ```powershell
  cmake -S . -B build-release -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_EXPORT_COMPILE_COMMANDS=ON
  cmake --build build-release --verbose
  ctest --test-dir build-release --output-on-failure
  ```

  Den Pfad des vom jeweiligen Commit erzeugten UCI-Programms verwenden und die
  Compiler-Version, tatsächlichen Release-Flags sowie Build-Optionen in einer
  UTF-8-Textdatei für `--build-info` festhalten.
- [Devi 1.1](https://github.com/thetubelight/devi/releases/tag/v1.1) ist eine
  klassische C++-Referenz mit Material- und Stellungsbewertung (MIT).
- [Stockfish 17.1](https://github.com/official-stockfish/Stockfish/releases/tag/sf_17.1)
  läuft als zweite Referenz im Modus `UCI_LimitStrength=true` mit
  `UCI_Elo=1320` (GPL-3.0). Die Zahl benennt seine Einstellung. Der Runner
  berechnet die relative Differenz separat aus den gespielten Partien.

Die Engine-Dateien werden außerhalb des Benchmarks bezogen. Der Runner nutzt
[`chess` 1.11.2](https://pypi.org/project/chess/1.11.2/) (GPL-3.0-or-later)
für UCI, Schachregeln und PGN. Die Eröffnungsdatei enthält manuell
zusammengestellte Standardzüge und benötigt kein fremdes Eröffnungsbuch.

## Turnier starten

```powershell
python benchmarks/run.py `
  --candidate $BlackthinkExe `
  --commit $BlackthinkCommit `
  --build-info $BuildInfoFile `
  --devi $DeviExe `
  --stockfish $StockfishExe `
  --out ../blackthink-v02-results
```

Die Variablen stehen für Pfade zu den ausführbaren Dateien sowie für den
40-stelligen Commit-Hash. `--out` muss auf ein neues Verzeichnis zeigen.
Mit `--validation` kann eine Referenzengine den Kandidatenplatz füllen.
Der Bericht kennzeichnet diesen Modus und akzeptiert ihn ohne
Blackthink-Commit oder Build-Informationen.

Der Runner prüft `uci`/`uciok`, `isready`/`readyok`, neue Partien,
`position startpos` mit Zugfolge, `position fen`, `go depth 1`,
`go movetime` sowie `bestmove` in spielbaren Stellungen, Matt und Patt.
Im Turnier läuft jeweils eine Partie mit 50 ms pro Zug (`--move-ms`).
Der Runner setzt einen Thread und 16 MiB Hash, wenn die Engine diese
UCI-Optionen anbietet. Die Startprofile verwenden CPU-Suche ohne Pondering.
Die Runner-Kulanz beträgt 250 ms pro Zug. Sie fängt Protokoll- und
Betriebssystemlatenz ab. Ein illegaler Zug, Prozess- oder Protokollfehler,
eine Zeitüberschreitung oder 600 gesuchte Halbzüge ohne reguläres Ergebnis
brechen den Lauf mit Fehlerstatus ab. Dreifache Wiederholung und
50-Züge-Regel werden vom Runner bei erster regelkonformer Anspruchsmöglichkeit
beansprucht. Es gibt keine Bewertungsadjudikation.

Für eine Spielstärkemessung lässt sich die Stockfish-Einstellung mit
`--stockfish-elo` anpassen. Mit `--stop-on-sweep` pausiert der Runner
nach 20 Siegen oder 20 Niederlagen im Pilotlauf vor dem Hauptlauf
(Exitcode 3). Für einen neuen Pilotlauf die Gegnerstärke anpassen und
ein neues Ausgabeverzeichnis wählen. Ergebnisse verschiedener Profile
werden jeweils mit ihren eigenen Einstellungen ausgewertet. Für direkte
Versionsvergleiche dieselbe Konfiguration mit `--move-overhead-ms 0`
verwenden, wenn das gewählte Profil so vermessen wurde.

## Stellungsbenchmark

`positions.fen` friert die acht Suchstellungen der V0.2-Baseline für
künftige Vergleiche ein. Der Runner verwendet pro Wiederholung und
Stellung eine neue UCI-Partie und misst zwei Profile, Tiefe 5 und
100 ms pro Zug. Die Standardwerte ergeben insgesamt 48 Suchen.

```powershell
python benchmarks/search_bench.py `
  --candidate $BlackthinkExe `
  --commit $BlackthinkCommit `
  --out ../blackthink-v02-search
```

Die Dateien `search.csv`, `search.json` und `search.md` enthalten unter
anderem Tiefe, Knoten, UCI-NPS, UCI-Suchzeit und reale Laufzeit. Den
Stellungstest vor dem Turnier vollständig beenden. Turnierprofile
nacheinander auf demselben Rechner ausführen.

## Ergebnisse

| Datei | Inhalt |
|---|---|
| `run.json` | Status, Hardware, Commit, Build, Hashes, UCI-Optionen und Prüfergebnisse, Resultat jeder abgeschlossenen Partie |
| `games.pgn` | Vollständige abgeschlossene Partien einschließlich der Eröffnungszüge |
| `moves.csv` | Suchtiefe, Knoten, NPS, UCI-Suchzeit und extern gemessene Zeit je gesuchtem Zug |
| `report.md` | Siege, Remis, Niederlagen, Telemetrie und relative Elo je Gegner und Phase |

Der Score ist `(Siege + 0.5 × Remis) / Partien`. Für Scores zwischen 0
und 1 ist Δ Elo `400 × log10(Score / (1 − Score))`. Das konservative
95-%-Intervall verwendet die beiden Farben einer Eröffnung als ein Paar
und setzt unabhängige Paare voraus. Die Schätzung beschreibt das
konkrete Gegner-, Zeit- und Eröffnungsprofil.

Fehlende UCI-Felder ergeben leere CSV-Zellen. NPS und UCI-Suchzeit sind
Angaben der jeweiligen Engine. Die reale Zugzeit umfasst auch
UCI- und Betriebssystemaufwand, beim ersten Zug außerdem die
Synchronisierung der neuen Partie. Wall-Clock-Partien sind bei
unterschiedlicher Prozessorauslastung variabel. Bei einem Abbruch
bleiben die abgeschlossenen Partien und deren Zugdaten erhalten.
