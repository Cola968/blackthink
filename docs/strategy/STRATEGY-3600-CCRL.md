# Blackthink: Entwicklungsplan auf mindestens 3600 offizielle CCRL-Elo

Stand 2026-12-26. Reines Strategiedokument: keine Läufe, kein Training, keine Codeänderung, keine Veröffentlichung.
Es ändert die vereinbarte Entwicklungsreihenfolge nicht (MASTER-ROADMAP bleibt der einzige operative Plan); es ergänzt Ziele, Kriterien und Optionen.

**Kennzeichnung:** **[B]** belegt (Datei oder offizielle Seite) · **[H]** begründete Hypothese · **[X]** experimentelle Idee · **[A]** Allgemeinwissen über andere Engines, hier nicht am Quelltext geprüft.
Elo-Werte aus verschiedenen Tests werden nirgends addiert.

## 0. Kurzfassung

1. 3600 auf der CCRL-Blitz-Liste liegt nicht an der Weltspitze: In der Liste vom 25.12.2026 führt Stockfish 19 mit 3805, und 3600 wäre Platz ~76 der Einzel-CPU-Liste (~109 in der Gesamtliste mit Mehrkern-Einträgen). **[B]**
2. Der Abstand bleibt groß: beste interne Schätzung 3373 ±20 (Gegnerstreuung 3210–3589). Diese Schätzung ist **keine** CCRL-Wertung. **[B]**
3. Größte Hebel nach heutiger Evidenz: (a) Trainingsdaten in Menge **und** Labelqualität, (b) Netzarchitektur, (c) systematisches Such-Tuning (SPSA), (d) Syzygy und Endspiel. Reihenfolge und Größe sind Hypothesen. **[H]**
4. Größtes Projektrisiko ist Messdurchsatz und fehlende externe Verankerung, nicht Hardware. **[H]**

## 1. Ausgangslage

| Punkt | Wert | Quelle |
|---|---|---|
| MAX-A2, Netz Mirror AVG3, 10+0.1, 1 Thread, 670 Partien | 3373 ±20 (Stichprobe); Einzelgegner 3210–3589, SD 73 | `analysis/night-20261222/BENCHMARK-BERICHT.md` |
| Mirror AVG3, 2108 Partien (anderer Build, andere Gegnerauswahl) | 3341 [3328; 3354] | `docs/V0.7/CALIB-MIRROR-AVG3-2026-12-22.md` |
| MAX-A2 gegen Champion, gleiches Netz | +69,7 [57,7; 81,9] (10+0.1); +71,4 [49,8; 93,6] (30+0.3, SPRT-Stopp, nach oben verzerrt); +41,0 [17,0; 65,4] (1+0.01) | `LOCAL-VS-CLOUD.md` |
| Netzfortschritt seit Gen13 | nicht unabhängig bestätigt (AVG3 vs Gen16 c0: −6,8 [−30,5; 15,8]) | ebenda |
| H768 gegen H512, feste Knoten, 2000 Partien | −3,1 [−13,1; 6,8], 6,6 % langsamer | `LATEST.md` |
| Trainingspool | bis 56,7 Mio. Zeilen; ~11 Mio. je Generation | Ledger, `LOCAL-VS-CLOUD.md` |
| Durchsatz Selbstspiel / Training | 3 258 Stellungen/s / ~490 000 Zeilen/s (H512) | MASTER-ROADMAP |
| Hardware | Ryzen 7 5700X, RTX 4070 12 GB, 32 GB RAM; ~62–66 GB frei | Roadmap, Besitzer |

Die externe Schätzung wuchs von 3341 auf 3373, der interne Suchgewinn war ~+70: Selbstspiel-Gewinne übertragen sich nicht 1:1 nach außen (beide Zahlen sind zudem nicht direkt vergleichbar). **[B/H]**

## 2. CCRL: was „3600 offiziell“ bedeutet

### 2.1 Bedingungen (gelesen am 26.12.2026)
Quellen: <https://computerchess.org.uk/ccrl/404/about.html> (Blitz), <https://computerchess.org.uk/ccrl/4040/about.html> (40/15), Liste <https://computerchess.org.uk/ccrl/404/>.

| | Blitz | 40/15 |
|---|---|---|
| Zeit | 2′+1″ auf Intel i7-4770K (Umrechnung über Stockfish-10-Benchmark) | 40 Züge/15 min, wiederholend, gleiche Referenz |
| Hash | 128 oder 256 MB, gleich für alle | 256 oder 512 MB |
| Tablebases | 4-, 5- oder 6-Steiner | ebenso |
| Buch | generisch, max. 12 Züge je Seite; eigenes Buch abschaltbar (sonst keine Teilnahme) | ebenso |
| Ponder, Lernen | aus | aus |
| Spitze | 3805 (Stockfish 19, 8 CPU) | 3649 (Stockfish 18, 4 CPU) |
| Platz bei 3600 | ~76 (Einzel-CPU), ~109 (alle) | ~62 |

„Our members are free to choose any engines they like to test“; die Gruppe beurteilt Originalität ausdrücklich nicht. Die Legende der Liste kennt die Kategorien *Commercial, Free, Open source, Private* – geschlossene Engines kommen also vor. **[B]**
**Nicht gefunden:** ein formales Einreichungsverfahren, eine Pflicht zum öffentlichen Download oder Lizenzvorgaben auf den About-Seiten. Das Forum (kirill-kryukov.com) wurde nicht gelesen. Die übliche Praxis (Release bereitstellen, im Forum/TalkChess bekannt machen, Tester greifen es auf) ist **[A]** und vor jeder Einreichung zu bestätigen.

### 2.2 Zielliste festlegen
Empfehlung: **Blitz, 1 CPU** (entspricht Benchmark-Referenzen und Projektstand). 40/15 ist eine eigene Skala (Spitze ~3650); 3600 dort wäre deutlich anspruchsvoller. Entscheidung des Besitzers. **[H]**

### 2.3 Skalenfehler der internen Messung
10+0.1 auf 5700X ist deutlich kürzer als 2′+1″ auf i7-4770K (auch nach Hardwareumrechnung). Buch 8 Halbzüge statt bis 12 Züge, keine Tablebases, 64 MB Hash. Referenzwerte stammen von teils alten Gegnerversionen. Jede Abnahme (§10) braucht deshalb einen CCRL-nahen Kontrolllauf.

### 2.4 Lizenz und Veröffentlichung
Projektlizenz **unentschieden**, Besitzerwunsch Closed Source; `docs/V0.5/CCRL-LICENSE-REVIEW.md` führt als offen: Lizenztext (L1), rechtliche Frage zum GPL-Werkzeug vs. Netz/Eröffnungen (L2), Rechteinhaber und Kontakt (L3), mingw-Lizenztexte (L4). Test-Lizenzentwurf und Third-Party-Notices liegen als Entwurf vor. Keine Rechtsberatung. **[B]**

## 3. Architektur: Blackthink und starke Engines

### 3.1 Was der Quelltext zeigt **[B]** (`dot/gen17-strength-20261225`)
- Netz: (768 × 8 King-Buckets, A3 mit Spiegelung → H) × 2 → 1, SCReLU, 8 Material-Output-Buckets. `MAX_HIDDEN = 512` in diesem Stand (der PGO-Messbuild erlaubt bis 1024). Keine dichten Zwischenschichten, kein Pairwise, keine Threat-Features im Standardnetz. AVX2, Finny-Cache, inkrementell.
- TT: ein 16-Byte-Eintrag je Slot, lockless (xor-verifiziert), ohne Cluster.
- Suche: Alpha-Beta/PVS mit NMP (verifiziert), RFP, Razoring (aus), Futility, SEE-Pruning, Singular (an), ProbCut/IIR/LMP (aus), LMR, Killer/History/Pawn-History/Correction-History (teils aus), Lazy SMP, NodeTM (aus). Keine Double-/negativen Extensions im geprüften Stand.
- Kein Syzygy in `src/`.

### 3.2 Unterschiede zu Obsidian, Viridithas, Stormphrax, Alexandria, PlentyChess, Berserk **[A]**
Nicht an deren Quelltext geprüft; vor Entscheidungen verifizieren (Aufgabe R1 unten).
- Netze: meist großes L1 (≈1024–2048+) mit Pairwise, dichte Schichten (z. B. 16→32→1), Output-Buckets; bei einigen (u. a. Reckless, PlentyChess) Threat-Inputs.
- Daten: viele Netzgenerationen, Milliarden Stellungen.
- Tuning: verteilte Testframeworks (OpenBench), sehr viele SPSA-Parameter, Änderungen einzeln mit Zehntausenden Partien bestätigt.
- Suche: Varianten von Correction History, Continuation History, Double/Triple Singular, negative Extensions, fein gestufte LMR-Anpassungen.

### 3.3 Vorhanden oder fehlend
| Technik | Stand bei uns |
|---|---|
| King-Buckets, Spiegelung, Output-Buckets, SCReLU, QAT, Weight Averaging, Finny | vorhanden **[B]** |
| Faktorisierung (virtuelle Features) | im Trainer angelegt, laut Analyse vom 21.12. nicht genutzt/getestet **[B]** |
| Lazy Accumulator, Staged MovePicker, BTNN v3 (breit) | implementiert, nicht abgenommen **[B]** |
| Threat-Features | Prototyp (~−14 % NPS, kein Elo-Beleg) **[B]** |
| Pairwise, dichte Schichten | fehlen (Pairwise-Prüfcode existiert in Forschungszweigen) **[B]** |
| Correction/Continuation/Pawn History | vorhanden, meist unbestätigt **[B]** |
| SPSA-Kampagne | vorbereitet (PR #30/#35), nicht gelaufen **[B]** |
| Syzygy | PR #37 (Root-only) offen, nicht im Stand **[B]** |
| Lizenz/Release | offen **[B]** |

## 4. Grenzen von H512 und Architekturoptionen

**Ehrlich:** Ob H512 gesättigt ist, ist weder belegt noch widerlegt (`H512-SATURATION-STAGE1`): Netzgröße, Datenmenge und Labeltiefe wurden nie isoliert verglichen. Val-Loss sagt Elo nicht voraus. **[B]** Der H768-Nulltest (gleiche Daten) passt zu „Daten/Labels begrenzen zuerst“, beweist es aber nicht. **[H]**

| Option | Möglicher Nutzen [H] | Kosten/Risiko | Voraussetzung | Abbruchkriterium |
|---|---|---|---|---|
| Faktorisierung | stabilere seltene Buckets; Engine unverändert | QAT-Fehler beim Falten | Paritätsgate | <+5 (Punktschätzung, 400 Paare fixed) → kein Scale-up |
| H768 | mehr Kapazität | ~6,6 % NPS | ≥100 Mio. Zeilen | kein TC-Gewinn |
| H1024 | dito, stärker | NPS deutlich niedriger, Accumulator-Kosten | Lazy Accumulator abgenommen; H768 trägt im Zeittest | H768 trägt nicht |
| Zwischenschichten (L1→16→32→1) | nichtlineare Interaktionen; oft großer Sprung in anderen Engines **[A]** | neues Format, int8-Sparse-Inferenz, Paritätsarbeit | BTNN v3+, Skalar=AVX2-Tests | TC ≤ 0 nach zwei Rezepten |
| Pairwise (CReLU) | halbiert Kopplungsbreite bei gleicher Ausdruckskraft **[A]** | Training instabil ohne passende Initialisierung | zusammen mit Zwischenschichten prüfen | Loss/Elo schlechter als SCReLU-Kontrolle |
| Threat-Inputs | taktische Information ohne Suche | NPS-Verlust, inkrementelle Updates komplex | großer Datenpool (mehr Features = mehr Daten) | TC-Gewinn trotz NPS-Verlust nicht nachweisbar |

Regel: Architekturvergleiche nur mit **gleichen Daten, gleichen Schritten, gleichem neutralem Start** und zwei Seeds; fixed-node und Zeittest getrennt. **[B: Projektregel]**

## 5. Viel Spielstärke aus wenig Rechenleistung

Aufwand je Messung (Schätzung [H], aus H768-Lauf ±10 Elo bei 2000 Partien): ±5 Elo braucht grob 8 000 Partien; bei 10+0.1 und 6–8 parallelen Partien rund 12–16 h.

Priorität nach *erwartetem Nutzen je Stunde* [H]:
1. Fehlerfreiheit: Label-Historie (T1–T4), Tablebase-/Remis-Behandlung, Zeitverluste 0. Billig, verhindert teure Fehlmessungen.
2. Syzygy (mindestens Root + Suche, 5-Steiner ~1 GB): CCRL erlaubt bis 6-Steiner; 325 von 380 Niederlagen im Benchmark endeten mit ≤12 Figuren (Ursache unbelegt). **[B/H]**
3. Bereits implementierte, unbestätigte Optionen in Bündeln vorfiltern (fixed-node), dann nur Überlebende im Zeittest.
4. SPSA auf wenige, einflussreiche Parameter (LMR, RFP, NMP, Futility, SEE, History-Divisoren) mit 2+0.04, Ergebnis per SPRT bei 10+0.1.
5. Tempo (Lazy Accumulator, PGO-Standard, TT-Cluster) – nachweisbar durch identische Knotenzahlen und NPS.
6. Netz-Daten (§6) – teuerster, aber vermutlich größter Hebel.

Messökonomie: Gates vorab festlegen, SPRT [0; 5] statt [0; 10] nur bei kleinen erwarteten Effekten, gepaarte Eröffnungen, nie Test-Holdouts ins Training.

## 6. Trainingsdaten: Qualität und Menge

### 6.1 Heute
~11 Mio. Zeilen je Generation aus 200k Partien à 2 500 Knoten, Teacher = Vorgänger, Pool bis 56,7 Mio. Frühe Generationen brachten große Schritte, spätere (Gen 7, 9, 10, 11 überwiegend H0) kleine oder keine. **[B]** Plausibel: Selbstdestillation mit flachem Teacher erreicht ein Plateau. **[H]**

### 6.2 Qualitätshebel [H], jeweils gegen Kontrolle mit gleicher Rechenzeit zu prüfen
- Labeltiefe: 5k/10k statt 2,5k; Pilot-Labelfehler gegen 200k: 0,00318 (2,5k), 0,00202 (10k), 0,00089 (40k). **[B]** Spielstärkewirkung offen.
- Selektives Relabel nach Uneinigkeit/Fehlerschwere (Stufe 1 implementiert).
- Ergebnisanteil (λ/WDL-Kalibrierung je Datensatz).
- Eröffnungsvielfalt, optional DFRC (braucht Chess960-Rochade).
- Endspielanteil gezielt (siehe §5.2), ohne die Verteilung zu verzerren.
- Korrekte Historie, Rochade, EP, Halbzugzähler in jedem Label-Pfad; fail-closed bei Netz-Ladefehler.
- Partieweise Splits, Deduplizierung, Manifeste mit Prüfsummen, versiegeltes Mess-Set.

### 6.3 Mengenstufen
Erzeugungszeit bei 3 258 Stellungen/s, Training H512 bei 490k Zeilen/s und 20 Epochen; reine Rechenzeit ohne QC, IO, Tests. Rohgröße 32 Byte/Zeile. **[H]** (lineare Hochrechnung)

| Stufe | Erzeugen (neu ab 0) | Roh | Training je Lauf | Zweck / Gate |
|---|---|---|---|---|
| 25 M | ~2 h | 0,8 GB | ~17 min | Kontrollpunkt, Rezept-/Seed-Rauschen messen |
| 50 M | ~4 h | 1,6 GB | ~34 min | heutiger Bereich; Labeltiefe-Arm (2,5k vs 10k bei gleichen Zeilen und gleicher Zeit) |
| 100 M | ~9 h (eine Nacht) | 3,2 GB | ~70 min | D1-Skalierung; 2×2 {H512,H768}×{25,100} |
| 250 M | ~21 h (2–3 Nächte) | 8 GB | ~3 h | Weiter nur, wenn 100 M gegen 50 M im Zeittest gewinnt |
| 500 M | ~43 h | 16 GB | ~6 h | Zwischenschichten/Threats sinnvoll prüfbar; Streaming-Loader (RAM) |
| 1 Mrd. | ~85 h | 32 GB | ~11 h (weniger Epochen möglich) | nur bei Gewinn auf 500 M; Platte vorher klären |

Die QC in Python (~46 µs/Zeile) kostet bei 1 Mrd. ~13 h und sollte vorher nativ werden. Mit 10k-Labeln vervierfacht sich die Erzeugungszeit etwa (gleiche Zeilenzahl). Kumulierte Generationen (Mischfenster alt/neu) zählen für die Stufen mit, wenn die alten Daten nachweislich nicht schaden.

**Alternativen bei fehlendem Effekt:** Teacher-Ausbau (D3/D4: GPU labelt, CPU spielt), Baum-Ernte exakter Knoten (D2), tiefere Labels statt mehr Zeilen.

## 7. Suche, Tuning, Zeit, Endspiel

| Gebiet | Unausgeschöpft [H] | Nächste prüfbare Frage |
|---|---|---|
| SPSA | nie als Kampagne gelaufen | 10–20 Parameter, SPRT-Abnahme |
| LMR | Formel `0,75 + ln·ln/2,25`; LmrAdapt unklar (+2,6 [−14,8; 20,1]); LmrTTNoisy Screen +10,1, Zeittest damals offen **[B]** | Zeittestergebnis nachtragen, dann SPSA auf Basis/Divisor |
| Pruning | ProbCut Screens ±2; LMP früher abgelehnt (N3) | nach SPSA neu bewerten |
| Correction History | mehrstufig vorhanden, Varianten unbestätigt | Stack als Ganzes gegen Basis, nicht Einzelteile addieren |
| Move Ordering | BadCaptOrder, CaptHist, ContHist4 (+5,2 [−2,8; 13,2]), Staged Picker | Picker: identische Knoten + NPS |
| Extensions | Double/negative fehlen | je ein isolierter Kandidat |
| Zeitmanagement | NodeTM (+5,5 [−5,1; 16,1], großer Test lief) | Ergebnis übernehmen; 2′+1″-Profil testen |
| Endspiel | kein Syzygy; Remis-Fix für gleichfarbige Läufer liegt in PR #21, Stand in MAX-A2 nicht geprüft | Verlustpartien ≤12 Figuren klassifizieren; Syzygy |
| Mehrkern | Lazy SMP vorhanden, Spielstärke ungemessen; für die 1-CPU-Liste ohne Belang | erst bei Ziel Mehrkern-Liste |

## 8. Offene Grundlagenaufgaben (billig, vor großen Investitionen)
- **R1:** Netzarchitektur, Datenumfang und Suchmerkmale der Vergleichsengines aus deren Quellen/Dokumentation belegen (Ideen ja, Code/Daten nein).
- **R2:** CCRL-Verfahren im Forum bestätigen.
- **R3:** Umrechnungsfaktor 2′+1″ ↔ Ryzen (Stockfish-10-Benchmark) bestimmen.
- **R4:** Aktuelle CCRL-Werte der Benchmarkgegner und ihrer exakten Binärversionen dokumentieren.

## 9. Frühe CCRL-Einreichung bei intern 3400–3450?

**Ja, grundsätzlich sinnvoll – als Messung, nicht als Krönung.** [H]
Dafür: einzige echte Verankerung der Skala; findet Robustheitsfehler auf fremder Hardware; die Liste enthält viele Engines unter 3450, eine Einordnung ist normal.
Dagegen/Vorbedingungen: Lizenz (L1–L4) offen; Binary und Netz verlassen den privaten Raum; ein erstes Rating bleibt öffentlich; Tester sind frei, ob und wann sie testen.
**Vorbedingungen:** L1–L3 entschieden; Paket mit Notices; 120+1 und 2′+1″-äquivalent ohne Zeitverlust/Absturz über ≥1 000 Partien; UCI/Hash/Buch-Optionen sauber; Netz eingebettet oder sicher ladbar; interner Zielwert mit unterer 95-%-Grenze ≥ 3400 auf dem CCRL-nahen Kontrolllauf.
Veröffentlichung nur nach ausdrücklicher Freigabe des Besitzers.

## 10. Meilensteine

**Gemeinsame Abnahmeregeln:** eingefrorener Gegnerpool mit CCRL-Werten ±150 Elo um das Ziel (≥8 Gegner, ≥2 Familien, keine eigene Familie); ≥150 Partien je Gegner, gepaarte Eröffnungen; gemeinsame ML-Schätzung; **untere 95-%-Grenze (inkl. Referenzunsicherheit) ≥ Ziel**; zusätzlich Median der Einzelschätzungen ≥ Ziel − 25; 0 eigene Zeitverluste/Abstürze; mindestens 300 Partien beim CCRL-äquivalenten Zeitmaß; Gegner und Eröffnungen nie für Training/Tuning. Eine Stufe gilt nur mit neuem Eröffnungssatz bestätigt.

| Ziel | Technische Voraussetzungen [H] | Ressourcen [H] | Risiken | Alternativweg |
|---|---|---|---|---|
| **3400** | MAX-A2 stabil; AVG3 bestätigt; Zeit/Crash-Robustheit; Kontrolllauf 2′+1″ | ~3 000 Partien, 1–2 Nächte | 3373 liegt nahe, aber Skala kann fallen | Zeitmanagement und Syzygy-Root zuerst |
| **3450** | Syzygy; erste SPSA-Runde; offene Optionen geprüft; 100-M-Daten begonnen | einige Wochen Nächte | Selbstspielgewinne verpuffen extern | Labelqualität statt Menge |
| **3500** | Datenstufe 100–250 M mit nachgewiesenem Gewinn; H768 oder Zwischenschicht nach Nachweis; Lazy Accumulator | GPU-Tage, CPU-Wochen | Plateau der Selbstdestillation | tiefere Teacher, GPU-Labeling (D3) |
| **3550** | neue Netzarchitektur (Zwischenschichten/Pairwise, ggf. Threats) auf 250–500 M; zweite SPSA-Runde; Suche nachgezogen (Netz ändert Parameter) | Wochen GPU+CPU, stabiler Nachtbetrieb | Inferenzfehler, NPS-Verlust, Überanpassung der Tests | schmaleres Netz + bessere Daten |
| **3600** | 500 M–1 Mrd. hochwertige Stellungen über mehrere Netzgenerationen; ausgereifte Suche; Mehrfachbestätigung extern | Monate; Cloud-Gratisressourcen für Unkritisches | Testdurchsatz eines PCs; Aufwand eines Einzelnen | eigene Ideen (§11); 3600 zunächst auf 40/15 nicht zusagen |

Kein Zeitversprechen: Dauer und Erreichbarkeit hängen von Ergebnissen ab, die noch nicht existieren.

**Entscheidungspunkte:** Nach der D1-Skalierung (50 vs 100 M) entscheiden, ob Menge, Labeltiefe oder Architektur führt. Nach zwei erfolglosen Netzstufen die Label-/Teacher-Methode ändern statt weiter skalieren.

## 11. Eigene und unkonventionelle Ideen [X]
Jede Idee braucht: Hypothese, kleinsten Test, Abbruchkriterium, keine Vermischung mit dem Champion.

1. **Unsicherheits-/Volatilitätskopf** (ORACLE): zweiter Netzausgang schätzt den Suchfehler; steuert LMR, RFP-Marge, Relabel-Auswahl. Test: Korrelation mit |flach − tief| auf Mess-Set; Abbruch bei schwacher Korrelation.
2. **Lernende Korrektur:** aus eigenen Residuen (Suche − statisch) ein winziges Zusatzmodell statt handgebauter Correction-History-Tabellen. Abbruch: kein Vorteil gegen Tabellen bei gleichen Knoten.
3. **Gelerntes Reduktionsmodell:** kleiner Klassifikator aus eigenen Suchprotokollen (Zug-/Knotenmerkmale → „Re-Search nötig“) für LMR-Anpassung; streng auf NPS-Kosten prüfen.
4. **Verlustgetriebene Datenerzeugung:** Stellungsklassen eigener Niederlagen (≠ Holdout-Partien selbst) gezielt nachgenerieren.
5. **Endspiel-Spezialisierung:** zusätzliche Output-Buckets oder kleines zweites Netz für wenige Figuren; Vergleich gegen mehr Endspieldaten im selben Netz.
6. **Baum-Ernte** exakter Nicht-PV-Knoten als billige Zusatzlabels (D2), mit Korrelations- und Qualitätsmessung.
7. **Beweisorientiertes Testen:** Kandidaten-Bündel mit sequentiellem Gruppentest vorfiltern, um Partien zu sparen (Statistik vorab festlegen, kein nachträgliches Auswählen).

## 12. Wirkliche Hindernisse und Gegenmittel

| Hindernis | Art | Gegenmittel |
|---|---|---|
| Labelqualität/Selbstdestillations-Plateau | wahrscheinlich größtes [H] | tiefere/selektive Labels, stärkerer eigener Teacher, neutrale Starts, mehrere Generationen |
| Testdurchsatz (ein PC, kein 24/7) | sicher vorhanden [B] | Gates, fixed-node-Vorfilter, Nachtqueue mit Wiederaufnahme, Gratis-Cloud nur für reproduzierbare CPU-Arbeit |
| Netzformat und Inferenz | lösbar | BTNN v3, Paritätstests, Lazy Accumulator |
| Keine externe Verankerung | lösbar | Kontrolllauf 2′+1″, frühe Einreichung (§9) |
| Lizenz/Release | Besitzerentscheidung | L1–L4 |
| Speicher (62–66 GB frei, 32 GB RAM) | ab ~500 M spürbar | Streaming, Löschfreigaben, externe Platte nur mit Budgetentscheidung (Budget 0 €) |
| Aufwand/Koordination (mehrere Agenten, viele Zweige) | real | ein Plan, ein Champion, Ledger; unbestätigte Zweige schließen |
| Harte Hardwaregrenze | **nicht gefunden** | 100–500 M Stellungen sind auf der vorhandenen Hardware in Tagen erzeugbar; das garantiert keine Stärke |

## 13. Offene Entscheidungen für den Besitzer
1. Zielliste Blitz (Vorschlag) oder 40/15?
2. Lizenz L1, Rechteinhaber L3; Rechtsfrage L2.
3. Syzygy-Download (~1 GB) und Aufnahme in die Reihenfolge?
4. GPU-/Nachtfenster für die Datenskalierung D1.
5. Frühe Einreichung nach §9 gewünscht?

## Quellen
Repository: `LATEST.md`, `docs/MASTER-ROADMAP.md`, `docs/research/GENERATION-LEDGER.md` (Branch `claude/analysis-calib-mirror-20261222`), `analysis/night-20261222/BENCHMARK-BERICHT.md`, `docs/V0.7/CALIB-MIRROR-AVG3-2026-12-22.md`, auf `claude/research-nnue-20261223`: `docs/research/audit-20261226/{LOCAL-VS-CLOUD,AUDIT-CLAUDE}.md`, `docs/V0.7/H512-SATURATION-STAGE1-2026-12-22.md`, `docs/V0.7/FACTORIZATION-AND-GEN15-5000-FEASIBILITY-2026-12-21.md`, `docs/V0.5/CCRL-LICENSE-REVIEW.md`, `docs/research/GEN17-MORGENBERICHT-20261226.md`; Quellcode `src/` auf `dot/gen17-strength-20261225`.
CCRL: <https://computerchess.org.uk/ccrl/404/about.html>, <https://computerchess.org.uk/ccrl/4040/about.html>, <https://computerchess.org.uk/ccrl/404/>, <https://computerchess.org.uk/ccrl/4040/>.
Nicht geprüft: Roh-PGNs und Logs, lokale Packs, Quellcode fremder Engines, CCRL-Forum.
