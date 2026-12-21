# Blackthink DataForge – statisches Audit und Plan (2026-12-21, nachts)

Methode: Code gelesen, Manifeste, Ledger, Protokolle und Dateizeitstempel ausgewertet. Keine Benchmarks, keine Engine-Läufe.
Kennzeichnung: **M** = gemessen (aus vorhandenen Dateien), **A** = daraus abgeleitet, **H** = Hypothese/Prognose, **?** = unbekannt.

**Korrekturen (22.12., siehe `../MASTER-ROADMAP.md`):** PGO wurde an der UCI-Engine am 21.12. gemessen (+9,5–11 % NPS, 1 Thread); Einzelthread-NPS dort 1,45–2,17 Mio. Nur für `bt_selfplay` ist PGO ungemessen. TT-Einträge enthalten keine Stellungen, die „Baum-Ernte" muss im Suchknoten geschehen. Incipit-Zahlen: Datensatzkarte nennt inzwischen ~78 Mrd. Stellungen und 5.000–15.000 Nodes.

## 1. Kurzfazit
- Aktuell **M**: 51,9 Partien/s (Gen16, 12 Worker, 200.000 Partien in 3.852 s), 39–42/s mit 8 Workern (Gen6/8/11/12).
- Verschenkt **A**: 9,5–14 % der Selfplay-Wandzeit durch gestaffelten Worker-Start; dazu ~10 min serielles QC nach jedem Lauf (Gen16: 594 s).
  Obergrenze bei unverändertem Suchbudget und bitgleichen Daten: Datenschritt (Selfplay+QC) 4.446 s → ~3.303 s, also bis zu **+35 % Positionen/h** (Obergrenze; reale Kernkonkurrenz senkt den Wert).
- **75 Partien/s bei 2.500 Nodes: offen.** Ohne Startverlust sind es rechnerisch ~60/s (**A**); der Rest müsste aus PGO/Codeoptimierung kommen (**?**).
- **100–200 Partien/s bei gleicher Suchqualität: dafür gibt es keinen Beleg.** Nur mit kleinerem Budget (andere Daten) denkbar.
- Die Pipeline ist im Kern solide: In-Prozess-Suche, ein persistenter Prozess je Worker, AVX2, inkrementeller Akkumulator, Finny-Tabellen, Eval-Cache, geringe Duplikatquote.
- Selfplay ist nur etwa die Hälfte eines Generationszyklus (Gen16 bis c0-Beförderung 127 min: Selfplay 64, QC+Pack 10, Training 35, Export/Tests 18).

## 2. Ist-Zustand

| Gen | Partien | Nodes/Zug | Worker | Wandzeit | akzeptierte Zeilen |
|---|---:|---:|---:|---:|---:|
| 2500-a/b/c, 8000 (vor Automatik) | 150k / 20,5k / 250k / 40k | 2.500 / 8.000 | – | ? | 28,5 Mio. (ohne 2500-b) |
| 6, 7, 8, 10–14, 16 | je 200k | 2.500 | 8 (13, 16: 12) | 3.852–5.116 s | je 12,55–12,74 Mio. |
| 9 | 50k | 10.000 | 14 | 3.516 s | 3,49 Mio. |
| 15 | 100k | 5.000 | 8 | 4.830 s | 6,68 Mio. |

**Bestand (nicht doppelt gezählt):**
- **M** 152,3 Mio. akzeptierte Zeilen aus den QC-Läufen der Gen-2-Kampagne (jeder Lauf für sich dedupliziert; Trainingspools sind Hardlinks/Kopien und zählen nicht).
- **M** 25,0 Mio. älterer N4-Pack; Überschneidung mit obigem und Herkunftsdetails **?**.
- **M** 1,37 Mio. Rohzeilen (sp-2500-b) ohne QC.
- Also **150–178 Mio.**; generationsübergreifende Duplikate sind nicht geprüft (**?**).

**Ausbeute Gen16 (M):** 64,2 Rohzeilen/Partie, 62,8 akzeptiert; Duplikate/Ausschlüsse 2,3 %; Remis 34,4 %.
Partieende: Matt 65,4 %, Dreifachwiederholung 30,7 %, zu wenig Material 3,0 %, 50-Züge 0,7 %, Zuglimit 0,13 %.
**8.913 Partien (4,5 %) liefern keine einzige Zeile.** Halbzüge je Partie und damit die Filterverluste je Zug sind nicht protokolliert (**?**).

**Heutiger Tagesdurchsatz:** 3.258 Zeilen/s im Selfplay (**A**) → 281 Mio./Tag rein rechnerisch bei 24 h/12 Workern (**H**).
Realistisch mit normaler PC-Nutzung und leisem Nachtmodus: ~100 Mio./Tag (**H**; 4-Thread-Durchsatz nie gemessen).

## 3. Engpässe und Maßnahmen (Priorität)

| # | Zustand / Engpass (Datei) | Vorschlag | Gewinn | Qualitätsrisiko | Aufwand | Wärme/Lärm | Nachweis |
|--:|---|---|---|---|---|---|---|
| 1 | Eröffnungen werden je Worker seriell in Python erzeugt, erst dann startet er; letzter von 12 erst nach 546 s (`n6_native_supervisor.py`, Schleife `for w,(first,block…)`, `opening()`) | Jobdateien vorab parallel bzw. während des GPU-Trainings erzeugen, dann alle Worker gleichzeitig starten | bis 6–14 % Wandzeit (A) | keines: identische Jobdateien | klein | gleiche Last, kürzer | Jobdateien byte-gleich; Wandzeit vorher/nachher |
| 2 | QC läuft erst nach dem Selfplay, ein Python-Thread, SQLite je Zeile (`n6_native_qc.py` `run`/`validate_record`) | Blockweise parallel mitlaufen lassen, Dedup-Reihenfolge deterministisch halten | bis ~10 min je 200k (A) | keines bei gleicher Reihenfolge | mittel | +1 Thread | Pack-SHA gleich |
| 3 | Build nur `-O3 -march=znver3 -flto`, kein PGO (`gen2-native/build.ps1`) | PGO mit eigenen Trainingspositionen | ? | keines, wenn bitgleich | klein | gleiche Watt, mehr Nodes (H) | Bench-Signatur + Spielzüge identisch, NPS |
| 4 | Selfplay-Engine stammt aus altem Quellstand; spätere Hotpath-Arbeiten fehlen (`gen2-native/src`) | Ergebnisneutrale Optimierungen (FastCheck-Art) portieren | ? | mittel: Bitgleichheit prüfen | mittel | wie 3 | Parität auf ≥1.000 Partien |
| 5 | Worker-Zahl: Probe vom 21.12. (128 Partien, 5.000 Nodes) 6/8/12/16 → 14,8/17,4/22,8/24,0 Partien/s (M, kleine Stichprobe inkl. Anlauf) | 16 Worker in langem Lauf prüfen | 12→16: +5 % (M, unsicher) | keines | klein | vermutlich lauter (H) | Benchmark Abschnitt 8 |
| 6 | Neues `Search` je Partie: 16 MB TT + Historien neu allokiert (`selfplay_main.cpp:254`) | Objekt wiederverwenden, `enable_sparse_clear()` (`tt.cpp`) | wenige % (H) | nur bei vollständigem Reset neutral | klein | neutral | Züge/Scores bitgleich |
| 7 | 4,5 % Partien ohne Zeile; entschiedene Partien laufen bis Matt, Scores >±1000 werden verworfen (`selfplay_main.cpp:289`) | Adjudikation nach stabilem \|Score\| | ? (Anteil der Züge unbekannt) | WDL-Labels leicht verändert | klein | neutral | erst Zuganteil messen, dann A/B-Training |
| 8 | Abschlussprüfung liest alle Zeilen erneut (`scan_worker`) | mit #2 zusammenlegen | ~1 min (M: 32–72 s) | keines bei gleicher Prüfung | klein | neutral | Fehlerinjektion |
| – | `over()`/`tkey` mit `std::map<std::string>` | nicht lohnend | <1 % (H) | – | – | – | Profil |

**GPU im Selfplay:** Alpha-Beta mit 2.500 Nodes erzeugt winzige, sequenzielle Auswertungen; GPU-Batching wäre ein Umbau mit anderer Suche. Nicht empfohlen. SIMD für die NNUE ist bereits vorhanden (AVX2; die CPU hat kein AVX-512).

**Unkonventionell (H, alle mit Qualitätsnachweis):**
- *Baum-Ernte:* exakte TT-Einträge ab Mindesttiefe als Zusatzpositionen speichern – nahezu kostenlos, aber flachere Labels ohne eigenes Ergebnis.
- *Zwillingspartien:* an knappen Stellungen den zweitbesten Zug ausspielen – gleiche Eröffnung, anderes Ergebnis.
- *Uneinigkeits-Relabel:* nur Stellungen tief nachsuchen, bei denen Champion-Netze stark abweichen (bereits geplant).
- *Eröffnungs-Vorfilter:* klar entschiedene Zufallseröffnungen früh ersetzen.

## 4. Szenarien (62,8 akzeptierte Zeilen/Partie; reine Selfplay-Zeit, **H**)

| Partien/s | Zeilen/s | 100 Mio. | 1 Mrd. | 10 Mrd. |
|---:|---:|---:|---:|---:|
| 51,9 (heute) | 3.258 | 8,5 h | 3,6 Tage | 35,5 Tage |
| 75 | 4.710 | 5,9 h | 2,5 Tage | 24,6 Tage |
| 100 | 6.280 | 4,4 h | 1,8 Tage | 18,4 Tage |
| 150 | 9.420 | 2,9 h | 29 h | 12,3 Tage |
| 200 | 12.560 | 2,2 h | 22 h | 9,2 Tage |

10 Mrd. ≈ 159 Mio. Partien. Theoretisches Maximum der CPU: **?** (aggregierte NPS nie gemessen; Benchmark liefert sie).
Wege: 75/s = #1 + #3/#4 (unbewiesen). 100/s+ = zusätzlich kleineres Budget oder Adjudikation, also andere Daten.

## 5. Speicher
- BTDATA1: 32 B/Zeile → 100 Mio. 3,2 GB, 1 Mrd. 32 GB, 10 Mrd. 320 GB. Frei **M**: 66 GB, Untergrenze 15 GB.
- Spielformat im Stil von Viriformat (Startstellung + 4 B je Halbzug: Zug + Score): **H** 4–8 B je akzeptierter Zeile → 10 Mrd. 40–80 GB. Passt nicht sicher komplett.
- Daher: kompaktes Spielarchiv + **rollierendes Fenster** (z. B. 1–2 Mrd.) + feste Zufallsreserve älterer Generationen; Trainer dekodiert beim Laden. „10 Mrd." heißt kumuliert erzeugt, nicht gleichzeitig gespeichert.
- Löschen alter Daten nur mit ausdrücklicher Freigabe.

## 6. Training auf der RTX 4070
**M:** H512 etwa 0,45–0,50 Mio. Zeilen·Epochen/s (a13c0, a14c0, a16c0; BT-A3-Lauf 2.225 s ≈ 0,45).

| Netz | 100 Mio. ×20 | 1 Mrd. ×4 | 1 Mrd. ×20 | 10 Mrd. ×1 | 10 Mrd. ×4 |
|---|---:|---:|---:|---:|---:|
| H512 (A, linear hochgerechnet) | 70 min | 2,3 h | 11,6 h | 5,8 h | 23 h |
| H768 (H, Faktor 1,0–1,5) | 70–105 min | 2,3–3,5 h | 12–17 h | 6–9 h | 23–35 h |
| H1024 (H, Faktor 1,0–2,0) | 70–140 min | 2,3–4,6 h | 12–23 h | 6–12 h | 23–46 h |

Ob GPU oder Datenlader begrenzt, ist **?**. H768/H1024 nie trainiert; BTNN v3 fehlt noch.

## 7. Kalibrierung und Schutz gegen schlechte Daten
- Je Lauf Teacher-Hash, Nodes, Engine-Hash (liegt in `run.json`) und Datum mitführen; nie ohne diese Angaben mischen.
- Heute λ=0 (nur Score): Skalendrift zwischen Teachern prüfen. Je Generation aus eigenen Daten eine Kurve Score → Ergebnis anpassen; feste Referenzstichprobe mit neuem Champion nachlabeln. Median |Score| 209–219 bei Gen13/15/16 (M).
- Altersgewichtung/Fenster statt unbegrenztem Pool; generationsübergreifend deduplizieren; Verteilung (Phase, Material, Remisquote) je Pack berichten.
- Versiegelte Holdouts nie ins Training; je Generation eigener Validierungsblock.
- Schwacher oder defekter Teacher: nur beförderte Champions, Hash-Prüfung (vorhanden), Rücksprung bei STC-H0.

**Vergleich mit Incipit** (öffentliche Angaben, Details nicht verifiziert): laut Datensatzseite rund 49,2 Mrd. bewertete Stellungen aus 419 Mio. eigenen Partien im Viriformat, Netz mit 32 gespiegelten King-Buckets und 1024er Feature-Transformer.
Das sind rund 117 Stellungen je Partie (A); wir speichern 63 Zeilen nach Filterung – nicht direkt vergleichbar. Wie Incipit WDL über Generationen kalibriert, Twin Games, DFRC und Budgets einsetzt, habe ich **nicht** geprüft.
DFRC bringt Eröffnungsvielfalt, braucht aber Rochade-Unterstützung in Zuggenerator und Format (bei uns zu prüfen, ?).
Quellen: <https://github.com/adamtwiss/incipit>, <https://huggingface.co/datasets/adamtwiss/incipit-data>

## 8. Benchmark (vorbereitet, NICHT ausgeführt)
Fest: ein Netz (Champion a16c0), ein Engine-Hash, `--seed 990001`, 8 Zufallshalbzüge, Hash 16, exklusives CPU-Fenster, je 3 Wiederholungen in wechselnder Reihenfolge.

    n6_native_supervisor.py --engine <bt_selfplay> --eval-file <a16c0> --out <neu> --workers 12 --games 2400
      --nodes N --fast-nodes N --sample-every 1 --block-games 100 --seed 990001      (N = 500, 1000, 1500, 2500, 5000)

Adaptiv: a) `--nodes 5000 --fast-nodes 1000 --sample-every 3` (heute möglich); b) zufällige Budgetwahl je Zug und Verlängerung bei Score-Sprung (braucht Code).
Messen: Wandzeit, CPU-s, Zeilen/s, Zeilen/Partie, Nullpartien, Duplikate, Remis, Temperatur/Lärm; für Partien/Wh ein Messgerät (sonst ?).
Qualität: (1) Labelfehler gegen 50k-Nodes-Referenz auf 5.000 Holdout-Stellungen, (2) **bei gleicher Rechenzeit** je Arm trainieren, gleiche Schritte, fixed-node- und TC-SPRT.
Benchmarkdaten gehen nicht ins Training.

## 9. Drei Verfahren

| | Fast | Deep | Adaptive |
|---|---|---|---|
| Budget | 1.000–1.500 je Zug (H) | 10.000–25.000 Relabel auf ausgewählten Bestandsstellungen | 25 % Züge 5.000 (gespeichert), 75 % 1.000 |
| Zweck | Breite, WDL | schwere Fälle | Labelqualität je Rechenstunde |
| Risiko | flache Labels | Verzerrung durch Auswahl | weniger Zeilen/Partie |
| Nachweis | Gleich-Zeit-A/B | Zufalls- gegen Uneinigkeits-Relabel | Gleich-Zeit-A/B |

## 10. Stufenplan (Prognose, ~100 Mio./Tag, H512; heute ~150 Mio. vorhanden)

| Stufe | neu nötig | Datentage | plus Training/Tests | weiter nur wenn |
|---|---:|---:|---:|---|
| 100 Mio. | erreicht | – | – | Lernkurve (unten) vorhanden |
| 300 Mio. | ~150 Mio. | 1,5 | 2 | TC-Gewinn, KI über 0 |
| 700 Mio. | 400 Mio. | 4 | 2 | Gewinn je Verdopplung ≥ ~10 Elo |
| 1,5 Mrd. | 800 Mio. | 8 | 2 | ebenso; Fensterformat fertig |
| 3 Mrd. | 1,5 Mrd. | 15 | 3 | Vergleich H768 |
| 5 Mrd. | 2 Mrd. | 20 | 3 | Freigabe |
| 7 Mrd. | 2 Mrd. | 20 | 3 | Freigabe |
| 10 Mrd. | 3 Mrd. | 30 | 4 | Freigabe |

Gesamt ≈ 4 Monate mit normaler Nutzung; reines Selfplay rund um die Uhr ≈ 5 Wochen. Je Stufe: Champion-Gate wie bisher, unabhängige Holdouts, externe Kalibrierung an 1,5/5/10 Mrd.
Energie (**H**, Annahme 150–200 W Gesamtsystem, ungemessen): 10 Mrd. ≈ 130–170 kWh nur Selfplay.

## 11. Lohnt sich die Menge?
Noch nicht belegt. Es gibt **keine Lernkurve Datenmenge → Elo** für unser Netz.
Interne Einzelbefunde (nicht addieren): Mirror-Umbau ~+37 bis +40 Elo bei einem GPU-Training; Gen16 +23 (fixed-node) bei rund zwei Stunden Selfplay+Training; Gen15 (halb so viele Partien, doppelte Nodes) verworfen – andere Teacher/Rezepte, daher nur schwacher Hinweis.

**Erster Schritt vor jedem Großlauf:** vorhandene Daten in 12,5 / 25 / 50 / 100 / 150 Mio. staffeln, gleiche Trainingsschritte, je fixed-node gegen denselben Gegner und TC für die Spitzenpunkte. Kein neues Selfplay, wenige GPU-Stunden.
Flacht die Kurve ab, sind Architektur (Mirror, H768) und Labelqualität wirtschaftlicher als 10 Mrd.
Kennzahl: Elo je 100 Rechenstunden mit KI, je Experiment getrennt ausgewiesen.

---

# Teil 2: Forschungsziel 400–600 (1.000) Partien/s

## 12. Antwort vorab
- **400–600 vollständige Partien/s mit Suchlabels in heutiger Qualität (2.500 Nodes) sind auf dieser Hardware nicht erreichbar.** Dafür wären rund 8–10× so viele Nodes/s nötig wie heute.
- Engpass ist die Rechenleistung der CPU für die Suche, nicht UCI, Prozessstarts oder I/O.
- Mit unveränderter Suche realistisch: ~60/s (A) bis 75/s (H); rund 100/s nur, wenn PGO und Hotpath-Arbeit viel bringen (H, unbewiesen).
- Wichtiger: **Partien/s ist die falsche Zielgröße.** Für „10 Mrd. in wenigen Tagen" zählen akzeptierte Positionen × Labelqualität je Sekunde.

## 13. Node-Budget je Zielrate
Grundlage (A, nicht direkt gemessen): N = 15 Mio. Nodes/s gesamt (Spanne 13–20), S = 114 Suchen/Partie (M aus dem älteren N3-Lauf mit 2.000 Nodes; für das heutige Netz ?).
Herleitung: 60,6 Partien/s × 114 × 2.500. 16 Worker: je Node 1,07 µs Worker-Zeit.

| Partien/s | Nodes je Partie | max. Ø Nodes je Zug | Worker-Zeit je Partie | je Zug | Verwaltung je Zug bei 80 % des Budgets für Suche |
|---:|---:|---:|---:|---:|---:|
| 100 | 150.000 | 1.316 | 160 ms | 1,40 ms | 281 µs |
| 200 | 75.000 | 658 | 80 ms | 702 µs | 140 µs |
| 300 | 50.000 | 439 | 53 ms | 468 µs | 94 µs |
| 400 | 37.500 | 329 | 40 ms | 351 µs | 70 µs |
| 500 | 30.000 | 263 | 32 ms | 281 µs | 56 µs |
| 600 | 25.000 | 219 | 27 ms | 234 µs | 47 µs |
| 1.000 | 15.000 | 132 | 16 ms | 140 µs | 28 µs |

„Max. Nodes" gilt ohne jede Verwaltung; mit 20 % Verwaltung sind es 80 % davon. Gemessener Verwaltungsanteil im alten N3-Lauf: 1,1 % (0,527 s je Partie, davon 0,521 s Suche).

**Was bei hohen Raten zusätzlich bricht (A, aus heutigen Zeiten):** QC braucht ~46 µs je Zeile in einem Python-Thread; bei 500 Partien/s (~31.000 Zeilen/s) wären das 1,4 Kern-Sekunden je Sekunde. Eröffnungserzeugung (~2 ms/Partie) bräuchte einen ganzen Kern. Beides müsste nativ werden. Schreiben (~1 MB/s) und Training (0,49 Mio./s) sind unkritisch.

## 14. Die zehn Ansätze
| # | Ansatz | Einschätzung | Grenze / Risiko |
|--:|---|---|---|
| 1 | Turbo-Engine | `bt_selfplay` ist schon prozessintern ohne UCI; zu holen: PGO, Allokationen je Partie, Diagnosezweige, Ordnung/TT auf kleine Budgets | Gewinn ? (Profil fehlt) |
| 2 | Dynamische Budgets 50–5.000 | sinnvoll für Qualität je Node, nicht für 500/s | Unser Linux-Versuch: +49 % Node-Effizienz im Replay, real nur +10 % Zeilen/s |
| 3 | Schnell spielen, selektiv nachlabeln | bester Hebel mit Suchlabels, siehe 15 | schwaches Spiel: verrauschtes WDL, andere Stellungen |
| 4 | Kleines Teacher-Netz H128/H256 | Gewinn höchstens 1/(1−s), s = NNUE-Anteil an der Node-Zeit (?) | schwächere Labels; H256 war früher deutlich schwächer |
| 5 | GPU-Batch statt CPU-Inferenz | für Alpha-Beta nicht lohnend: je Partie nur eine offene Auswertung, CPU-Eval < 1 µs gegen Rundlauf von zig µs (H) | Gewinn ebenfalls durch 1/(1−s) begrenzt |
| 6 | Asynchrone Pipeline, Tausende Spiele | löst die Batchgröße, braucht Coroutinen und winzige TT je Spiel | Umbau groß; Cache-Verluste (H) |
| 7 | SIMD, Cache, Pools, Affinität | AVX2, Finny, Eval-Cache vorhanden; Rest im Profil suchen | einstellige bis niedrige zweistellige % (H) |
| 8 | Vereinfachte Suche | weniger Erweiterungen/Heuristiken-Aufbau bei < 500 Nodes prüfen | Labelqualität, Nachweis per Referenz |
| 9 | Policy-Vorauswahl | es gibt keine Policy; müsste erst auf eigenen Daten trainiert werden; bei Alpha-Beta nur Zugordnung | Nutzen ? |
| 10 | Mehr Positionen je Partie | 62,8 akzeptiert bei ~114 Suchen (A); Filter (Schach, Schlagzug, >±1000) sind Qualitätsfilter | nicht aufweichen ohne A/B-Test |

## 15. Entkoppelt: billig spielen, gezielt labeln (Rechenbeispiele, H)
Zeilen/s = N / (Spiel-Nodes × 1,81 + Anteil × Deep-Nodes), N = 15 Mio.

| Spiel | Nachlabel | Zeilen/s | Partien/s effektiv | 10 Mrd. |
|---|---|---:|---:|---:|
| 2.500, alle gespeichert (heute) | – | ~3.300 (M 3.258) | ~52–60 | 35 Tage |
| 250 | 25 % mit 5.000 | ~8.800 | ~140 | 13 Tage |
| 250 | 10 % mit 5.000 | ~15.800 | ~250 | 7 Tage |
| 200 | GPU-Teacher, keine Such-Labels | ~41.000 (nur CPU-Seite) | ~580 roh | ~3 Tage |

Die ersten beiden Zeilen „250" mischen Labelqualitäten: Die nicht nachgelabelten Zeilen tragen 250-Nodes-Labels. Ob das brauchbar ist, ist völlig offen.

## 16. Was wir bisher übersehen haben
1. **Eigener großer Offline-Teacher auf der GPU.** Ein deutlich größeres Netz, nur aus eigenen Daten trainiert, labelt Positionen statisch in Batches. Kein Transferproblem, weil nichts in einer Suche wartet. Offen: ob seine Bewertung an die von 2.500-Nodes-Suche heranreicht. Das ist der einzige gefundene Weg in Richtung „10 Mrd. in Tagen".
2. **Positionen statt Partien erzeugen:** Spielen (Vielfalt, Ergebnis) und Labeln (Qualität) als getrennte Stufen mit eigenen Budgets.
3. **Baum-Ernte** aus der ohnehin laufenden Suche (Abschnitt 3).
4. **Verzweigen aus vorhandenen Partien** (Start an interessanten Mittelspielstellungen) statt immer neu ab Zug 1. Erhöht Positionsvielfalt; zählt nicht als „vollständige Partie".
5. **Vorhandene 150 Mio. billig besser machen** (GPU-Relabel), bevor neue erzeugt werden.

## 17. Benchmarkmatrix (vorbereitet, nicht ausgeführt)
Nodes 100 / 200 / 300 / 500 / 750 / 1.000 / 2.500 × Worker 12 und 16; dazu adaptiv (25 % 5.000 + 75 % 1.000), Play-250+Relabel 10 %/25 %, H256-Teacher, GPU-Teacher-Labels.
Getrennt berichten:
1. rohe Partien/s; 2. akzeptierte Zeilen/s; 3. Gesamtdurchsatz inkl. Relabel und QC;
4. Labelfehler und Vorzeichen-/Rangtreue gegen eine unabhängige 50k-Referenz auf Holdout;
5. Elo trainierter Netze bei **identischer Rechenzeit** (gleiches Rezept, fixed-node und TC);
6. Energie (Messgerät nötig), GPU-Temperatur/Leistung, Lautstärkeurteil des Besitzers.
Abbruchregel: Ein Arm, dessen Netz bei gleicher Rechenzeit nicht mindestens gleichauf ist, wird nicht skaliert, egal wie hoch seine Partien/s sind.

**Reihenfolge:** (a) NPS und Profil von `bt_selfplay` messen (entscheidet über N, S, s), (b) Lernkurve Datenmenge → Elo, (c) GPU-Teacher-Vorversuch auf Bestandsdaten, (d) erst dann Turbo-Engine.
