# Unabhängige A/B-Vergleiche für V0.3

Ein Kandidat enthält jeweils eine Änderung gegenüber einem eingefrorenen Elterncommit. Das gilt auch für Kandidaten, die auf einer bereits akzeptierten V0.3-Änderung aufbauen. Beide Builds verwenden denselben Compiler, dieselben Release-, CPU- und Linkerflags sowie dieselbe Engine-Konfiguration. Der erste Vergleich beginnt mit einem exakten V0.2-Build oder einem gemeinsamen Entwicklungsstand mit den abgestimmten Regelkorrekturen.

1. Basis und Kandidat getrennt auschecken, die vollständigen SHAs erfassen und beide auf Windows mit `-O3 -DNDEBUG -march=znver3 -mavx2` bauen. CTest und die unabhängige UCI-Probe ausführen. Die Perft- und differenziellen Tests bei Änderungen am Positionszustand mitlaufen lassen.
2. Beide Varianten mit `bench 5` und `bench 6` einzeln messen. Je ein Aufwärmlauf und sieben abwechselnde Messpaare. Suchknoten, Zeit und NPS getrennt berichten. Änderungen der Baumgröße können Teil des Kandidaten sein.
3. Kandidat direkt gegen seine Basis testen. Für beispielsweise TT, Zugordnung oder Suchpruning jeweils ein eigenes Match ansetzen. Die ersten Vergleiche verwenden 400 Farbpaare, 10+0,1 s, Seed 20261207, maximal vier parallele Partien und das gepinnte Fishtest-Buch. Jeder Lauf erhält ein eigenes Verzeichnis. Ein Kurzlauf mit vier Paaren dient der Funktionsprüfung und fließt nicht in die Hauptserie ein.
4. Score, W/D/L, Zeitverluste, logistische Δ Elo und das konservative Paarintervall veröffentlichen. Ein Vorteil gilt im jeweiligen Vergleich als bestätigt, wenn das Intervall vollständig über null liegt. Bei mehreren explorativ untersuchten Kandidaten einen ausgewählten Kandidaten mit frischem Seed und vorher festgelegter Stichprobe bestätigen.

```powershell
python -m pip install -r benchmarks/windows/requirements.txt
./benchmarks/windows/run-ab.ps1 -Fastchess $fast -Base $base -BaseCommit $baseCommit -Candidate $candidate -CandidateCommit $candidateCommit -Openings $book -OutputDirectory build-ab-v03-tt
```

`$book` bezeichnet die extrahierte EPD-Datei aus dem gepinnten Buch des [Windows-Baseline-Berichts](../../docs/benchmarks/v0.2-ryzen5700x/README.md). Der Runner speichert beide SHAs und Binärhashes, ausgehandelte UCI-Optionen, den tatsächlichen Eröffnungssatz, den PGN-Datensatz und die Paarstatistik. Für Varianten mit anderer Hardware, Bedenkzeit oder Optionen eine neue Serie mit passender gemeinsamer Basis anlegen.
