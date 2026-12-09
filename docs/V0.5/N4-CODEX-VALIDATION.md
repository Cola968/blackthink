# N4 unabhängige Windows-Prüfung und Kampagnenstart

Stand: 2026-12-09. Arbeitszweig: `codex/n4-campaign`, abgeleitet vom unveränderten
`claude/n4-dev`-Commit `f2ac4c071718cf65f2e0eecb531b11c3fb6c11de`.

Dies ist ein technischer Zwischenbericht. Kein N4-Netz hat bisher eine
Stärkeprüfung gegen N3 bestanden; es wurde keine N4-Version freigegeben.

## Prüfumgebung und feste Artefakte

| Artefakt | SHA-256 |
|---|---|
| N4 Engine, Release AVX2 | `04a4584a62f415fb2114e2425e919e9454b31aceaef2017fa6d8858e92ccfdc8` |
| N4 `bt_selfplay` | `d77976e381abcffc7442580b56778ed09decf0d98402802f2c3dcb991db30090` |
| N3-Lehrernetz, H128 QAT WDL 0 % | `ae2d213b2d46d3b0f65d48f6efab96b28331aa8779d62c928195678da00b995e` |
| N3 `best.pt` | `096125881048cfaee087fb3ae7f3b3aa01fc5b5448557396575e0b2037ec75d5` |
| N3 resumierbarer Checkpoint | `ec1db97b40c11d4249f193c9da4ab58321bc30eea26cedb218eb5b32aaeb7db2` |
| N3 Trainingskonfiguration | `7e14c22cfd0e63e3857e0b1a663df243a3ce03ab105943501b2420a9f09159f2` |
| Verifizierter N3-Datensatzmanifest | `0a0c2270e5d781216080cdd3679085aa3540f3e526afeeef186debf7b5ffb4d7` |

Die Sicherungskopien und `N3-warmstart-exactness.json` liegen lokal unter
`work/blackthink-n4-production-2026-12-09/inputs`. Die Trainingsdaten sind der
vorhandene Blackthink-eigene N3-Datensatz, nicht externe Labels. D1–D6 waren
bereits für genau diesen Pack als bestanden dokumentiert.

## Architektur- und Inferenzprüfungen

- Das Windows-Release-Binary wurde aus dem unveränderten N4-Quellcommit mit
  LLVM-MinGW, C++20, `-O3 -DNDEBUG -mavx2 -mfma -mbmi2 -pthread` gebaut.
- `test_nnue_kb.exe`: OK. Die Prüfläufe meldeten für H32 und H256 in beiden
  Bucket-Schemata null Accumulator/Refresh-Abweichungen und null
  Scalar/AVX2-Abweichungen. Die Format-Tests umfassen H16, H128, H256 und H512,
  beide Material-Bucket-Schemata, beschädigte Dateien und unveränderte BT-A1
  Dateien. Finny-Test: 4 Cachetreffer nach 8 Refreshes.
- `tests/test_nnue_kb_train.py`: 5/5 bestanden in 47,3 s. Enthalten sind
  Python/C++-Gleichheit, A2-Export/Q3-Smoke, A1→A2-Training und
  Funktionsgleichheit nach dem Widening.
- `tests/test_nnue_datagen_native.py`: 2/2 bestanden in 9,3 s; native und
  Python-Aufzeichnungen waren bytegleich, Wiederaufnahme funktionierte in beide
  Richtungen.
- Zusätzlicher Check mit dem echten N3-Checkpoint: A1→A2-Widening mit
  Output-Bucket-Schema 0 ergab auf 100 zufälligen legalen Stellungen 100/100
  identische Python-Integerbewertungen und 100/100 identische C++-Engine-
  Integerbewertungen. Das bestätigt einen funktional identischen Warmstart,
  keinen Stärkegewinn.

## AVX2-, King-Bucket- und Finny-Mikrobenchmark

`bench_nnue_a2.exe 7`, sechs feste Teststellungen, ein Thread, drei Wiederholungen,
Bestwert. Die A2-Netze sind je Hidden-Größe exakte A1-Widenings; deshalb sind die
Suchknoten innerhalb jeder H-Gruppe identisch. Zufallsnetze verändern die
Suchbäume zwischen den H-Gruppen.

| H | Netz | Knoten | ms | kN/s | Finny-Treffer |
|---:|---|---:|---:|---:|---:|
| 128 | A1 | 1,613,816 | 3,738 | 431.7 | – |
| 128 | A2 + Finny | 1,613,816 | 3,552 | 454.3 | 100 % |
| 128 | A2 ohne Finny | 1,613,816 | 3,398 | 474.9 | 0 % |
| 256 | A1 | 16,367,032 | 34,606 | 473.0 | – |
| 256 | A2 + Finny | 16,367,032 | 41,419 | 395.2 | 100 % |
| 256 | A2 ohne Finny | 16,367,032 | 40,747 | 401.7 | 0 % |
| 512 | A1 | 721,503 | 1,586 | 455.0 | – |
| 512 | A2 + Finny | 721,503 | 1,582 | 456.2 | 100 % |
| 512 | A2 ohne Finny | 721,503 | 1,605 | 449.4 | 0 % |

Das ist ein einzelner CPU-Mikrobenchmark mit untrainierten Gewichten. Er zeigt
einen messbaren A2-Kostenanstieg bei H256 und keinen stabilen Finny-Vorteil über
alle H-Größen. Er bestätigt keine Spielstärke und ist kein Freigabekriterium.

## Generator-Smoke und produktiver Lauf

Ein separater 20-Partien-Smoke mit N3 als Lehrer lief auf Windows mit zwei
Workern 7,0 s lang: 172 Partien/min, null Python-Fallbacks. Die Stichprobe ist
zu klein für eine belastbare Durchsatzprognose. `native.json` bindet Engine,
Generator und Lehrer exakt an die oben aufgeführten Hashes.

Die Produktivkampagne wurde anschließend gestartet und lief bei der letzten
Statusprüfung weiter:

- Prozess: PID 16424, kontrolliert durch den exklusiven Kampagnenlock.
- Kampagnenverzeichnis: lokal `work/blackthink-n4-production-2026-12-09`.
- Ziel: mindestens 25,000,000 eindeutige gepackte Positionen.
- Startplanung: 1,150,000 deterministische Partien; 8 Worker; Seed 4242004;
  N3-Lehrer; 4,000 reguläre / 400 schnelle Suchknoten; 16 MiB Hash;
  8 Zufalls-Halbzüge; Sampling alle 3 Halbzüge.
- Ausschlussmenge: die drei zuvor festgelegten N3-Evaluationsöffnungssätze,
  zusammen 3,179 Positionen, SHA-256
  `bbade04a34696b057baccd9e1b2929ce07dd8ff72814a914888db4383059671a`.
- Die Konfiguration bindet Quellcommit, Engine, native Generator-Binary,
  Lehrernetz und Ausschlussdatei. Pro Spielindex sind Ergebnisse atomar
  gespeichert; Wiederaufnahme überspringt valide vorhandene Partien. Der
  Controller hat einen Betriebssystem-Lock und erweitert den deterministischen
  Spielbereich, bis der Pack mindestens 25 Mio. Zeilen enthält.
- Letzte Produktionsbeobachtung (13:39 Lokalzeit): 10,320 / 1,150,000 Spiele,
  etwa 797 Spiele/min bei acht Workern, drei Python-Fallbacks. Die beiden
  zusätzlich beobachteten Fallbacks wurden als gültige Fallbackpartien
  protokolliert; es gibt keinen Datenverlust. Das ist ein früher Durchsatzwert,
  noch keine stabile Langzeitprognose. Gepackte Positionszahlen gibt es noch
  nicht, da Export und Pack erst nach Abschluss des aktuellen Spielbereichs
  beginnen. Der neustartsichere Controller ergänzt anschließend deterministische
  Spiele, bis mindestens 25 Mio. eindeutige gepackte Zeilen vorliegen.

Der Controller besteht aus `tools/n4_campaign.py`; die ergänzten
`tests/test_n4_campaign.py` bestanden 3/3 (atomare Speicherung, eindeutige
Prozessführung, Zielbereichsverlängerung und Statusaufruf). Vor Start wurden
keine laufenden Trainer-/Generatorprozesse festgestellt. N4-Datengenerierung
läuft auf der CPU; GPU-Training ist ein separater, exklusiver Prozess.

## Erste N4-Lernkurven

Nach bestätigter GPU-Leerlaufprüfung startete PID 10484 den seriellen
RTX-4070-Pilot auf dem vorhandenen D1–D6-geprüften N3-Pack. Verläufe und
Checkpoints liegen in
`work/blackthink-n4-production-2026-12-09/architecture-pilot`.

Sechs getrennte Arme: A1-H128 Kontrolllauf, A2-H128 King-Buckets, A2-H128
Material-Buckets, A2-H128 Widening vom N3-Checkpoint, A2-H256 und A2-H512.
Je Arm: QAT, WDL 0 %, Seed 2, zwei Epochen, erster Trainingsshard und der
vollständige eingefrorene Validierungssplit. Es läuft stets nur ein
GPU-Trainingsprozess; jeder Export wird auf Q3-Fidelity und Enginegleichheit
geprüft. Dies sind frühe Lernkurven, kein Ersatz für Training auf 25 Mio.
Positionen und keine Spielstärkeaussage.

Der serielle Pilot ist mit allen sechs Armen abgeschlossen. Validation Loss
nach zwei Epochen: A1-H128 0,020974; A2-H128 King-Buckets 0,024449;
A2-H128 Material-Buckets 0,024239; A2-H128 N3-Warmstart 0,001591;
A2-H256 0,022169; A2-H512 0,019540. Die warm gestartete Variante ist wegen
ihres N3-Starts nicht direkt mit den Scratch-Lernkurven gleichzusetzen. H512
liegt in diesem sehr kleinen Lauf unter den H128-/H256-Scratch-Losses; die
Bucket-Scratch-Arme liegen darüber. Diese Resultate priorisieren nur weitere
vollständige Trainings- und Spielstärketests. Es wurde kein Kandidat übernommen.
Der Pilotabschluss ist in `architecture-pilot/pilot-complete.json` festgehalten;
Gewichte und Checkpoints samt Hashes bleiben lokal archiviert.

Der vorab durchgeführte Ein-Thread-AVX2-Mikrobenchmark (oben) testete Finny
Tables ein- und ausgeschaltet. Über die drei H-Größen zeigte sich kein stabiler
Finny-Durchsatzvorteil; bei H256 war A2 mit Finny gegenüber A1 deutlich langsamer.
Das ist ein Performance-Signal für weitere Profilierung, kein Grund, die
korrekte Finny-Funktionalität zu entfernen.

Die erste Preflight-Implementierung behandelte unter Windows WDDM alle
Desktop-Rendering-Kontexte als GPU-Compute und verweigerte den Start. Das wurde
korrigiert: trainingsartige Prozesse oder mehr als 5 % GPU-Auslastung blockieren
weiterhin; übliche C+G-Desktopprozesse bei 0 % werden ignoriert. Keine Prozesse
wurden beendet. Der erste A1-H128-Pilot trainierte bis zum Checkpoint, scheiterte
danach beim Q3-Export, weil der Engine-Laufzeitpfad mit LLVM-MinGW-DLLs im
Exportprozess fehlte. Das wurde als verpflichtender `--runtime-dir` ergänzt;
der Pilot setzt aus dem gespeicherten Checkpoint fort. Der erste Fehlerlog ist
unter `architecture-pilot/attempt-1` erhalten.

## Lichess-Zwischenstand der N3-Version

Nach dem Wechsel zur verifizierten Kombination V11 + N3 wurden acht abgeschlossene
gewertete Bulletpartien gefunden. W/D/L aus Sicht Blackthink: 6/1/1. Das ist
keine belastbare Ratingmessung; die vorherige 100-Partien-Auswertung ist somit
erst zu 8/100 vollständig. Alle acht PGNs enthalten Versions-, Quellcommit-,
Binary- und NNUE-Hash. Die sechs PGNs, denen die Identität erst nachträglich
zugeordnet wurde, haben unveränderte Originale im lokalen Unterordner
`pgn/raw-originals-2026-12-09`.

Nach API-Bestätigung von null aktiven Partien wurde der einzelne Lichess-
Supervisor geordnet pausiert, um die lange CPU-/GPU-Kampagne nicht mit
Zeitpartien zu überlagern. Er wird nach dem Messabschnitt nur bei null aktiven
Partien wieder gestartet.

## Noch offene Freigaben

- Produktivdatengenerierung und danach vollständiger D1–D6-Bericht: in Arbeit.
- Vollständige N4-Lernkurven, N3-Vergleiche mit festen Knotenlimits und realen
  Zeitkontrollen: noch nicht abgeschlossen.
- V11+N3-Referenzkalibrierung mit mindestens drei Engines / 400 Partien und
  die größeren V17/V18-SPRTs: separate, noch nicht gestartete Wertungsläufe.
- Kein Architekturzweig und keine Suchänderung ist freigegeben.
