# Blackthink — Nachtabschluss External Data Pilot, 29.12.2026 09:20 MEZ

**Ergebnis: Datenpipeline und Qualitätsprüfung abgeschlossen; Spielstärkeziel nicht nachgewiesen.** Keine neue trainierte Netzversion, keine Testpartien, keine Elo-Schätzung aus dieser Kampagne. Die gemessenen lokalen Operation-3600-Ergebnisse sind davon getrennt. Budget 0 €, kein Zugriff auf den lokalen Rechner, kein Eingriff in Opus, keine Veröffentlichung oder Champion-Beförderung. Die nächtliche Kampagne endet mit diesem Bericht.

## Datenbilanz (tatsächliche abgeschlossene Läufe)

| Messgröße | Ergebnis |
|---|---:|
| Vollständige Rohzeilen erfolgreicher Quellabschnitte, kumulativ | 9.697.457 |
| Exakt deduplizierter Kandidatenpool | 271.829 |
| Davon Eröffnung/Übergang / Mittelspiel / Endspiel im Pool | 108.824 / 127.557 / 35.448 |
| Neue eindeutige Kandidaten in der Nacht | 78.005 |
| Final phasen- und zugseitenbalanciert, konservativ symmetriegefiltert | 140.520 |
| Eröffnung/Übergang / Mittelspiel / Endspiel | 21.078 / 84.312 / 35.130 |
| Weiß / Schwarz am Zug | 70.260 / 70.260 |
| Vollständige gelistete PV-Züge legal nachgespielt | 1.394.977 |
| Illegale PVs | 0 |
| Quellen-Suchtiefe ≥40 | 56.601 |
| Quellen-Suchknoten ≥5 Mio. | 132.479 (94,28 %) |
| Unterschiedliche Bauernstrukturen / Materialkonstellationen / Cluster | 84.577 / 9.971 / 94.275 |
| Materialungleichgewicht bei |cp|≤100 (Proxy, keine bewiesene Kompensation) | 47.685 |
| Global holdout-sichere, zum Training freigegebene Positionen | **0** |

9.697.457 = 4.718.716 (Phase 3 inkl. der ersten Million) + 550.098 + 921.265 + 3.507.378. Das ist keine Anzahl eindeutiger Stellungen; fehlgeschlagene Abschnitte nicht mitgezählt. Endspiel-Anteil limitiert den finalen Mix. 250k-Ziel als balancierter Datensatz verfehlt; 500k, 1M, 2,5M, 5M nicht erreicht. Die hypothetische 15/60/25-Verteilung wurde erreicht; 21.370/35.130 Endspiele (60,83 %) haben CP=0, daher weiterhin möglicher Selektionsbias. Disperse, geprüfte Zstd-Frames vermindern Präfixbias; keine IID-Garantie. Quelle: offizieller Lichess CC0-Evaluationsbestand, feste Snapshot-ID/ETag, exakte Quellzeilen/Bytepositionen dokumentiert. Keine unklar lizenzierten Leela/Stockfish-Bestände übernommen. FEN4 ohne vollständige Spielhistorie, legaler PV und Hashgleichheit beweisen weder objektive Labelgenauigkeit noch globale Holdout-Sicherheit.

[Phase 3](PHASE3.md), [Verlauf](OVERNIGHT.md), [Tranche 04–06](receipts-overnight-batch04-06.json), [Balance](receipts-overnight-balanced06.json), [unabhängiger Audit](receipts-overnight-audit140520.json).

## Pipeline, Blockaden und Ergebnisse

35/35 integrierte Offline-Tests (Sampler, Selektor, Controller), 7/7 Dual-Label-Tests, 4/4 Tests des 25k-Identitätsplans bestanden. Tranche03 stoppte wegen nicht unterstützter Rochadenotation; vollständige Frame-Diagnose und gezielte Isolierung dieser Zeilen, keine Teilzulassung. Tranche07 scheiterte durch ausdrückliche Cloud-Netzwerkbeschränkung; 8 Fenster / 100.663.296 Bytes vor Abbruch, 21.096 Teilkandidaten **nicht gezählt und nicht zugelassen**. Kein Umgehen, kein erneuter Versuch. Anschließend vollständiger Offline-Audit, Datensicherung und Pilotplan abgeschlossen; seit 22:04 MEZ kein neuer Rechenlauf, lediglich Statusüberprüfung. Letzte GitHub-Prüfung zum Abschluss: OVERNIGHT.md aa6c7b7c2aaa757d1b65b20533b660e5df63896d; #57 letzte Nachricht 8167494984 ist Ram-Korrektur, keine Antwort auf die Anfrage 8162537778. Keine weiteren aktiven Mitarbeiter; frühere Laufzeitstatus in den Terminalbelegen, kein laufendes GPU-Training.

**Teacher:** Die ursprünglichen White-CP und die Vorzeichenprojektion auf STM bleiben getrennt von eigenen zukünftigen Teacher-Labels. 256 tatsächlich ausgewählte, jeweils orbit-disjunkte Audit-Identitäten (128 Kalibrierung, 128 Evaluation) mit 2,5k/5k/20k/40k/200k Knoten vorgesehen. 68.480.000 geplante, **0 tatsächlich berechnete** Teacher-Knoten. Keine empirische Kalibrierung, kein MAE, keine gesicherte eigene Labelgenauigkeit. 25.000 getrennte externe Kandidatenidentitäten für B/C eingefroren; 227 Orbit- und 360 weitere Cluster-Überschneidungen mit der Auditplanung ausgeschlossen. Das ist kein globaler Holdout-Nachweis. [Planbeleg](receipts-overnight-plan25k.json).

| Versuchsarm | Status |
|---|---|
| A: 100 % eigene Daten | Nicht gestartet |
| B: 75 % eigene / 25 % externe Original-Labels | Nicht gestartet |
| C: dieselben externen Stellungen, eigene Teacher-Labels | Nicht gestartet |
| D: begründete Mischung | Nicht gestartet |
| Fixed-Node / Zeitpartien | 0 / 0 |
| WDL / Elo / 95%-KI / NPS neuer Netze | Nicht gemessen |

Es fehlt ein voller kompatibler H768-Trainingscheckpoint (alternativ geprüfter H512), nicht nur ein Inferenzexport; acht vollständige geschützte Holdout-Scope-Manifestgruppen und ein freigegebener eigener Trainingsbestand sowie empirische Normalisierung fehlen. Historischer H512-Metadatenfund ohne heruntergeladene/verifizierte Bytes, kein Ersatz. [Aufnahmebedingungen](ARTIFACT-ADMISSION.md). Keine Trainingsfreigabe. Die Zielgröße +50 Elo ist unerreicht bzw. nicht prüfbar, nicht 0 Elo Spielstärkedifferenz.

## Rechenressourcen und Sicherung

- Kaggle: tatsächliche zwei Tesla T4 mit je 15 GiB VRAM, 4 logische CPUs, etwa 31,35 GiB gemessener RAM (UI 30 GB), 19,5 GiB Arbeitsdisk. Synthetischer H512/H768-Torch-Test: 18,902 s, Sitzung ausdrücklich beendet; Kontingentanzeige zuletzt 28.12. 20:26:50 MEZ 00:00 von 30 h verbraucht. Exakter minutengenauer Debit unbekannt; 0 weitere GPU-Läufe oder NNUE-Trainingsstunden über Nacht. Synthetische H512 Einzelworker 655.012 Zeilen/s, H768 415.257 Zeilen/s; **keine echten Blackthink-Messwerte**. Kein bezahlter Ressourcenverbrauch.
- Dot Cloud: 9 sichtbare logische CPUs, 9,7 GiB RAM, 20 GiB Disk, keine GPU. Zuletzt ~16 GiB frei vor abschließenden ZIP/Manifest. Erfolgreicher kumulativer Quell-Read 1.004.142.592 Bytes inkl. Read-ahead (kein Rechnungswert); fehlerhafte Versuche gesondert dokumentiert. Messbare Walltime u. a. Selektor01 85,259 s, 02 90,638 s, gesamtes 04–06-Batch 443,159 s, Balance 79,701 s, Audit 50,509 s, 25k-Plan 2,624 s. Kein vollständiger CPU-Stunden-Zähler; keine fiktiven Core-hours. Codespaces nur Dev/Test, weitere Plattformkontingente nicht vollständig bestätigt, keine zusätzlichen Ressourcen in Anspruch genommen.
- Privater, geprüfter 140.520-ZIP, 44.255.250 B, SHA256 e7a5266be5707a31ee6a3bda9ca7e5db57945ea007e51213c6f24320ea7e089f, interne JSONL 217.678.863 B SHA256 39f62ed2970106ff7b292887c85130e98d5a5d446602e0be1fc6b2df939671d4. Frühere 100k-ZIP unverändert, SHA256 605435f45825c60c8ec42c10ba337104af3a16607b58b6bc8c24c754743dba23. Private Bibliothek zusätzlich mit 256er Audit- und 25k-Identitätsplan gesichert. Keine neuen Modellcheckpoints erzeugt. Private Belegcommits 238c6c3a, 3c321236, d67e92ed, e614fca8; Overview 116f5f94. 

## Nächster konkreter Schritt Richtung Weltspitze

1. Zu einem getrennt autorisierten sicheren Zeitpunkt bereits vorhandenen eigenen vollständigen Checkpoint, zugehörige eigene Daten und komplette Holdout-Digests mit exakter Architektur/Provenienz/SHA erlangen. Kein Auftrag an laufende Operation 3600.
2. Nach positiver Integritätsprüfung zunächst 24 technische Teacher-Positionen, dann eingefrorene Kalibrierung/Audit 128+128, Kosten und tatsächliche Knoten erfassen. Original und eigene Labels getrennt halten; aussagekräftige Fehleranalyse nach Phase und Material. Eigene 200k-Teacher-Bewertung ist ein korrelierter Proxy, keine Wahrheit.
3. Bei erfolgreichem Gate kleine matched A/B-Pilotläufe (z. B. insgesamt 100k eigene-kontrollierte Positionen pro Arm, B 25k extern, gleiche Startgewichte, Seed, Optimizer, Expositionsbudget). C als kontrollierter Relabel-Vergleich, D nur bei Nutzen. Unabhängige Validierung und Early Stopping. Erst gepaarte Fixed-Node-Partien, anschließend frische Eröffnungen mit Zeitkontrolle und gepaartem 95%-KI. +50 Elo entspricht ca. 57,15 % Score; belastbare Behauptung ≥50 nur nach entsprechender unabhängiger Bestätigung. Umfang erst bei tatsächlich messbarem Gewinn erhöhen.
4. Eine externe absolute CCRL-Kalibrierung ist separat nötig; 3600/3700 bleiben Ziele. Lokale A4-Bewertungssättigung oberhalb ca. 950 cp ist ein separates Forschungsproblem; der aktuelle externe Filter |cp|≤600 kann es allein nicht beheben. Keine Vermischung mit Sättigungs-/Opus-Experimenten.

Abschluss 29.12.2026, 09:20 MEZ. Kein stiller Neustart der Kampagne nach Ablauf.
