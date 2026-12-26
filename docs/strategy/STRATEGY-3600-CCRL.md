# Blackthink: Entwicklungsplan auf mindestens 3600 offizielle CCRL-Elo

Stand 2026-12-26. Reines Strategiedokument: keine Läufe, kein Training, keine Codeänderung, keine Veröffentlichung.
Es ändert die vereinbarte Entwicklungsreihenfolge nicht (MASTER-ROADMAP bleibt der einzige operative Plan); es ergänzt Ziele, Kriterien und Optionen.

**Kennzeichnung:** **[B]** belegt (Datei oder offizielle Seite) · **[H]** begründete Hypothese · **[X]** experimentelle Idee · **[A]** Allgemeinwissen über andere Engines, hier nicht am Quelltext geprüft.
Elo-Werte aus verschiedenen Tests werden nirgends addiert.

**Revision 2 (26.12.):** Durchsatzaussage korrigiert (§6.3), Benchmarkpool gegen CCRL geprüft (§2.5), Besitzerentscheidungen (§13) und täglicher Fortschritt ohne PC (§14) ergänzt.
**Revision 3 (26.12.):** Analyse der Gegnergruppen-Differenz (§15) und Ressourcenprofile (§16); Endspiel-Aussage in §5 korrigiert. Messprotokoll: `MESSPROTOKOLL-V2.md`.

## 0. Kurzfassung

1. 3600 auf der CCRL-Blitz-Liste liegt nicht an der Weltspitze: In der Liste vom 25.12.2026 führt Stockfish 19 mit 3805, und 3600 wäre Platz ~76 der Einzel-CPU-Liste (~109 in der Gesamtliste mit Mehrkern-Einträgen). **[B]**
2. Der Abstand bleibt groß: beste interne Schätzung 3373 ±20 (Gegnerstreuung 3210–3589). Diese Schätzung ist **keine** CCRL-Wertung. **[B]**
3. Größte Hebel nach heutiger Evidenz: (a) Trainingsdaten in Menge **und** Labelqualität, (b) Netzarchitektur, (c) systematisches Such-Tuning (SPSA), (d) Syzygy und Endspiel. Reihenfolge und Größe sind Hypothesen. **[H]**
4. Größtes Projektrisiko ist Messdurchsatz und fehlende externe Verankerung. **[H]**
5. 100 Mio. Stellungen „in einer Nacht“ war **falsch gerahmt**: Das galt nur für 2 500-Knoten-Zeilen mit 12 Workern, die unter der Nachtregel nicht laufen dürfen. Mit 4 Threads sind es etwa zwei Nächte, mit tieferen Labels ein Vielfaches (§6.3). **[H]**
6. Die Kalibrierung ist nicht durch veraltete Referenzwerte verzerrt, aber je nach Gegnerauswahl liegt die Schätzung zwischen 3334 und 3395 (§2.5). **[B]**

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
Vorläufige Besitzerentscheidung: **Closed Source**. Der Lizenztext ist noch offen; `docs/V0.5/CCRL-LICENSE-REVIEW.md` führt als offen: Lizenztext (L1), rechtliche Frage zum GPL-Werkzeug vs. Netz/Eröffnungen (L2), Rechteinhaber und Kontakt (L3), mingw-Lizenztexte (L4). Test-Lizenzentwurf und Third-Party-Notices liegen als Entwurf vor. Keine Rechtsberatung. **[B]**

### 2.5 Benchmarkpool gegen aktuelle CCRL-Referenzen

Abgleich mit `rating_list_all.html` (Stand 25.12.2026). **[B]**

| Gegner im Pool | Verwendeter Wert | Liste 25.12. | Neueste/stärkste gelistete Version derselben Engine |
|---|---:|---:|---|
| Stash 30 / 33 / 37 | 3153 / 3273 / 3421 (in Kalibrierung 3419) | 3153 / 3273 / 3421 | 37.0: 3421 |
| Zangdar 2.30, Drofa 4.1.0, Princhess 0.19, Black Marlin 5.0, Cadie 2.1 | 3283–3288 | unverändert | z. B. Black Marlin 6.0: 3373 |
| Ethereal 12.75 / Berserk 6 / Alexandria 3.5 / Reckless 0.6 | 3425 / 3460 / 3404 / 3378 | 3425 / 3461 / 3404 / 3378 | 14.25: 3724 / 3761 / 8.0.0: 3757 / 0.9.0: 3770 |
| RubiChess 2.1 / Arasan 25.3 | 3454 / 3632 | 3454 / 3632 | – |
| Obsidian 7.0 / PlentyChess 0.3.0 / Koivisto 8.0 | 3573 / 3593 / 3592 | unverändert | 16.0: 3749 / 8.0.0: 3773 / 9.0: 3683 |
| Stockfish 10, 11, 12, 15, 17, 19 (1 CPU) | 3512–3793 | gleich (±1) | 19: 3793 |
| Stockfish 6–9 | nicht verifiziert, nicht in der Schätzung | nicht gefunden | – |

Die Werte stimmen. Alte Gegnerversionen sind als Anker zulässig, sagen aber nichts darüber, wie stark die heutigen Versionen sind.

**Empfindlichkeit der 3373** (nachgerechnet aus den Ergebnissen im Benchmarkbericht; die Gesamtrechnung reproduziert 3373 exakt). Die Teilmengen wurden nachträglich gebildet und sind nur beschreibend:

| Gegnerauswahl | Partien | Schätzung |
|---|---:|---:|
| alle mit verifiziertem Wert | 670 | 3373 |
| nur Gegner unter 3500 | 350 | 3395 |
| nur Gegner ab 3500 | 320 | 3334 |
| ohne Zangdar | 630 | 3360 |
| nur Stockfish / ohne Stockfish | 200 / 470 | 3360 / 3377 |

**Mögliche systematische Verzerrungen:**
1. **Gegnerstärke:** 61 Elo Unterschied zwischen schwächeren und stärkeren Gegnern. Ursache unbelegt (Kurzzeit, Remisverhalten, Modellkompression, kleine Stichproben). **[H]**
2. **Einseitige Kalibrierung:** Alle sieben Anker der 3341-Messung (3153–3288) liegen unter dem Ergebnis. **[B]**
3. **Einzelausreißer:** Zangdar liefert in beiden Messungen den höchsten Wert (3407 bzw. 3589). Ohne ihn sinkt die Kalibrierung um 11 Elo. Binary und NNUE-Konfiguration prüfen. **[B/H]**
4. **Zeitkontrolle:** 10+0.1 ist weit kürzer als 2′+1″; Richtung des Fehlers unbekannt. **[H]**
5. **Bedingungen:** 64 statt 128/256 MB Hash, keine Tablebases, andere Binärvarianten und Hardware. **[B]**
6. **Verschiedene Builds:** 3341 und 3373 stammen nicht von derselben Engine und sind kein Fortschrittsmaß. **[B]**

**Folgerung:** ±20 ist nur der Stichprobenfehler. Bis zu einem CCRL-nahen Kontrolllauf sollte man **etwa 3330–3400, unverankert** nennen. **[H]**
Für künftige Abnahmen: Anker oberhalb und unterhalb des Ziels, mehrere Familien. Kandidaten um 3450–3550 aus der Liste sind z. B. Saturn 1.3, Clockwork 20260705, Bitfox 3.0.0, Schoenemann 0.5.0, Quirky 3.0, Serendipity 1.0 (Verfügbarkeit und Lizenz ungeprüft).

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
2. Syzygy (mindestens Root + Suche, 5-Steiner ~1 GB): CCRL erlaubt bis 6-Steiner; Die frühere Zahl „325 von 380 Niederlagen mit ≤12 Figuren“ ist **kein Hinweis auf eine Endspielschwäche**: 82 % aller Partien und 96 % der Siege enden ebenfalls so, weil bis zum Matt gespielt wird (§15). **[B]**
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

### 6.3 Mengen: was „eine Stellung“ ist

| Begriff | Bedeutung | Stand Gen16 **[B]** |
|---|---|---|
| Rohzeile | im Selbstspiel geschrieben | 64,2 je Partie |
| Akzeptiert | nach QC, innerhalb des Laufs dedupliziert, Holdouts ausgeschlossen | 62,8 je Partie; 2,3 % verworfen |
| Generationsübergreifend dedupliziert | über den ganzen Bestand | nicht geprüft; im Pool p4 0,66 % Duplikate gemessen |
| Unabhängig | aus verschiedenen Partien | **nein**: 97,8 % der Nachbarn stammen aus derselben Partie |
| Hochwertig | korrekter Zustand (Historie, Rochade, EP, Halbzüge) **und** ausreichend tiefes Label | Schwelle noch nicht belegt |

Bestand: 150–178 Mio. akzeptierte Zeilen aus allen Läufen (`DATAFORGE-AUDIT`), überwiegend 2,5k-Labels; kein dedupliziertes Gesamtpaket. **[B]**

Labelqualität: Validierungs-MSE gegen 200k 0,00318 (2,5k), 0,00202 (10k), 0,00089 (40k) (Issue #57). Separat auf menschlichen Stellungen gegen einen 1-Mio.-Teacher: mittlerer Fehler 26,7 cp (40k) gegen 11,7 cp (400k). Keine der Zahlen belegt einen Elo-Effekt. **[B]**

### 6.3.1 Zeit für 100 Mio. akzeptierte Zeilen (PC)

Modell aus `DATAFORGE-AUDIT` (**[H]**): ~15 Mio. Knoten/s mit 12 Workern; beim Selbstspiel ~1,81 × Budget Knoten je akzeptierter Zeile; beim Nachlabeln 1 Suche je Zeile. Konstante NPS angenommen.

| Label | Selbstspiel mit diesem Budget, 12 Worker | Nachlabeln vorhandener Zeilen, 12 Worker | je Nacht mit 4 Threads: Selbstspiel / Nachlabeln |
|---|---|---|---|
| 2,5k | 8,5 h | – | 50–62 Mio. / – |
| 10k | ~33 h | ~19 h | 12–16 Mio. / 23–28 Mio. |
| 40k | ~5,6 Tage | ~3,1 Tage | 3–4 Mio. / 6–7 Mio. |
| 200k | ~28 Tage | ~15 Tage | 0,6–0,8 Mio. / 1,1–1,4 Mio. |

- Stützpunkt: Gen9 (10k, 14 Worker) erreichte ~990 Zeilen/s, also ~28 h je 100 Mio. **[B]**
- Nachtspalte: MASTER-ROADMAP-Regel 22:20–09:00 = max. 4 Threads, keine GPU; Annahme 1 250–1 600 Zeilen/s bei 2,5k, **nicht gemessen**. Ob die Regel noch gilt, entscheidet der Besitzer.
- Nicht enthalten: QC (~10 min je 200k Partien), Eröffnungen, Ausfälle, Nutzung des PCs.
- Nachlabeln braucht die Stellungen erst (Erzeugung oder Bestand). Flach erzeugte Labels werden durch Deduplizieren nicht hochwertig.

### 6.3.2 Mengenstufen

Nächte bei 4 Threads; Training H512 mit 490k Zeilen/s und 20 Epochen. Alles **[H]**.

| Stufe | 2,5k-Selbstspiel | 10k-Selbstspiel | Roh | Training | Zweck / Gate |
|---|---|---|---|---|---|
| 25 M | <1 Nacht | ~2 Nächte | 0,8 GB | ~17 min | Kontrollpunkt, Seed-Rauschen |
| 50 M | ~1 Nacht | 3–4 Nächte | 1,6 GB | ~34 min | Labeltiefe-Arm (2,5k vs 10k, gleiche Zeit) |
| 100 M | ~2 Nächte | 6–8 Nächte | 3,2 GB | ~70 min | D1; 2×2 {H512,H768}×{25,100} |
| 250 M | 4–5 Nächte | 16–21 Nächte | 8 GB | ~3 h | nur bei Zeittest-Gewinn von 100 M gegen 50 M |
| 500 M | 8–10 Nächte | 31–42 Nächte | 16 GB | ~6 h | Zwischenschichten/Threats; Streaming-Loader |
| 1 Mrd. | 16–20 Nächte | 62–83 Nächte | 32 GB | ~11 h | nur bei Gewinn auf 500 M; Platte klären |

40k oder 200k sind für die großen Stufen auf diesem PC nicht sinnvoll; sie taugen für Mess-Sets und **selektives** Relabel. **[H]** Training braucht die GPU und damit ein Fenster außerhalb der Nachtruhe. Die QC (~46 µs/Zeile, Python) kostet bei 1 Mrd. ~13 h und sollte nativ werden.

**Alternativen bei fehlendem Effekt:** Teacher-Ausbau (D3/D4), Baum-Ernte exakter Knoten (D2), tiefere selektive Labels statt mehr Zeilen.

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
| Harte Hardwaregrenze | **nicht gefunden**, aber spürbar bei tiefen Labels | 2,5k-Zeilen in Nächten bis Wochen, 40k/200k nur selektiv (§6.3); Menge garantiert keine Stärke |

## 13. Entscheidungen des Besitzers (vorläufig, 26.12.)

| Thema | Entscheidung |
|---|---|
| Zielliste | CCRL Blitz primär, später zusätzlich 40/15 |
| Quelltext | Closed Source |
| Syzygy | langfristig berücksichtigen; kein Termin, Reihenfolge unverändert |
| Frühe Einreichung | grundsätzlich erwünscht; **keine Veröffentlichung ohne ausdrückliche Zustimmung** |
| Server | Ram sucht parallel kostenlose Entwicklungs- und Trainingsserver |

Offen: Lizenztext (L1), GPL-Werkzeugfrage (L2), Rechteinhaber (L3), Syzygy-Download (~1 GB), GPU-/Nachtfenster, Gültigkeit der Nachtregel.

## 14. Täglicher Fortschritt bei ausgeschaltetem PC

Ziel: möglichst an jedem Tag ein **nachprüfbares** Ergebnis. Elo nur, wenn der vorab festgelegte Test fertig ist; auch ein sauberes Nein zählt.

| Ohne PC möglich (CPU-Cloud) | Braucht den PC oder einen neuen Server |
|---|---|
| Korrektheits- und Paritätstests, Code-Audits, Analyse vorhandener Partien | GPU-Training |
| Fixed-Node-Tests freigegebener Kandidaten (rechnerunabhängiger als Zeittests; Netz und Binary mit Hash fixiert) | verbindliche Zeittests auf stabiler Hardware |
| kleine Datenläufe mit geprüftem Label-Pfad | große Datenstufen |
| Planung, Gates, Ledger | CCRL-nahe Kontrollläufe |

Grenzen: Cloud-Container sind flüchtig (Zwischenstände sichern), GEN17-Cloud-Labels hatten Defekte (vor neuer Datenerzeugung beheben), ihr Durchsatz ist nicht belastbar gemessen. Unbeaufsichtigter Dauerbetrieb ist nicht zugesichert.

Prüfliste für Rams Serverfunde:
1. Nutzungsbedingungen erlauben Rechenlast dieser Art.
2. 0 € ohne automatische Kostenumstellung.
3. Kerne/GPU, RAM, Platte, maximale Laufzeit, Persistenz.
4. Closed Source: Wer kann Code, Netze und Daten sehen? Keine öffentlichen Notebooks oder Buckets.
5. Keine Zugangsdaten im Repository.
6. Vor Einsatz: Bitgleichheit bzw. Bench-Signatur und NPS messen; Zeittests nie über verschiedene Rechner mischen.

## 15. Die Differenz zwischen den Gegnergruppen

Grundlage: die vorhandenen PGNs (`analysis/night-20261222/night-20261222-raw.zip`), neu ausgewertet, keine neuen Partien. Alle Auswertungen sind nachträglich gewählt und damit beschreibend.

### 15.1 Befunde **[B]**

| | Gegner < 3500 | Gegner ≥ 3500 |
|---|---:|---:|
| Partien, S/R/N | 350: 117/149/84 | 320: 12/80/228 |
| Schätzung | 3395 | 3334 |
| Remisquote | 43 % | 25 % |
| Ergebnis Weiß / Schwarz | 0,526 / 0,569 | 0,156 / 0,169 |
| mittlere Länge der Niederlagen (Halbzüge) | 150 | 138 |

- Differenz 61 Elo. Bootstrap-95-%-Intervall: 18 bis 109 (Partiepaare), 4 bis 113 (Eröffnungen), −1 bis 126 (Gegner). Auffällig, aber **nicht robust**.
- **Nur 20 verschiedene Eröffnungen** in allen 670 gewerteten Partien: Jedes Match begann am Anfang derselben Datei. Die Eröffnungen bestehen aus zufälligen Frühzügen und ähneln keinem CCRL-Buch.
- Passt man zusätzlich eine Skala an (Ergebnis = logistisch von k × Differenz), ergibt sich **k = 1,26** (95 %: 1,04 bis 1,50) und R = 3389. Unter diesen Bedingungen wirken Listenunterschiede also größer als auf der CCRL-Skala.
- Ohne Zangdar (Ausreißer, 85 %): Differenz 41, k = 1,14. Ohne Stockfish: Differenz 99, k = 1,40. Die Höhe hängt stark von der Gegnerwahl ab.
- Die vier Stockfish-Anker ab 3657 liegen eng beieinander (3305–3357) und zeigen keinen weiteren Abfall mit wachsender Stärke.
- Die Partien enthalten weder Uhrzeiten noch Bewertungen. Eine Fehleranalyse nach Spielphase ist damit nicht möglich; der Materialverlauf allein trennt die Gruppen nicht aussagekräftig.

### 15.2 Erklärungen und wie man sie trennt **[H]**

| Hypothese | Vorhersage | Trennender Test (erst nach Freigabe) |
|---|---|---|
| A: Kurze Zeitkontrolle spreizt Unterschiede | eine **andere** Engine nahe 3400 zeigt im selben Gauntlet dieselbe Differenz | Kontroll-Engine(s), z. B. Stash 37 oder Reckless 0.6, gegen dieselben Gegner und Eröffnungen |
| B: Blackthink-spezifische Schwäche gegen starke Gegner | Kontroll-Engine zeigt die Differenz nicht | derselbe Test |
| C: Eröffnungen/Stichprobe | Differenz schrumpft mit ≥300 verschiedenen, ausgewogenen Eröffnungen | neues, eingefrorenes Set |
| D: Einzelne Gegner-Binaries laufen nicht normal | NPS/Bench weichen von Herstellerangaben ab (Zangdar zuerst) | Binary-Prüfung |
| E: Differenz ist zeitabhängig | sie ändert sich bei 40+0,4 und CCRL-nah | gleiche Gegner, längere Zeit |

**A gegen B ist der wertvollste Test**: Mit mindestens 2 000 Partien je Prüfling (siehe `MESSPROTOKOLL-V2.md`) beantwortet er, ob wir eine Eigenschaft der Messung oder der Engine jagen.

Falls B bestätigt wird, der Reihe nach: (1) kritische Wendepunkte der Niederlagen mit **eigener** Engine bei sehr hohem Budget bestimmen, (2) nach Phase, Material, Königssicherheit, Taktik gegen Positionsspiel klassifizieren, (3) Suchtiefe und Zeitverbrauch mitprotokollieren, (4) daraus einzelne Kandidaten ableiten. Fremde Bewertungen gehen nie in Trainingsdaten.

**Dauerhaft ab der nächsten Messung:** Ergebnis je Stärkeband, k-Wert, ≥300 Eröffnungen, Uhr- und Bewertungskommentare im PGN.

## 16. Ressourcenprofile

Planungswerte, keine Zusagen. Die Nachtregel (22:20–09:00: max. 4 Threads, keine GPU, keine Benchmarks, leise) und die Entwicklungsreihenfolge bleiben unverändert.

### 16.1 Raten

| Größe | Wert | Herkunft |
|---|---|---|
| Selbstspiel 2,5k, 12 / 8 / 4 Worker | 3 258 / ~2 500 / 1 250–1 600 Zeilen/s | gemessen / aus 40 Partien/s abgeleitet / geschätzt |
| 10k-Labels | etwa ein Viertel davon | Modell §6.3 |
| Training H512 | ~490 000 Zeilen·Epochen/s; 100 Mio. × 20 ≈ 68 min | gemessen, hochgerechnet |
| Partie 10+0,1 | ~30 s je Slot | aus Startzeiten der Benchmark-Matches |
| Partie 2′+1″-nah | ~6 min je Slot | geschätzt |
| Cloud-Container, 10+0,1 | ~420 Partien/h | aus der GEN17-Restlaufprognose (26.12.) |
| Cloud-Container, Selbstspiel 2,5k | 500–900 Zeilen/s | **ungemessene Annahme** |

Messschärfe, 95 % (gepaart, zwei ähnliche Engines): 500 Partien ≈ ±20, 2 000 ≈ ±10, 4 000 ≈ ±7, 8 000 ≈ ±5 Elo. **[H]**

### 16.2 Profile

Die Spalten einer Zeile sind **Alternativen**, nicht gleichzeitig möglich.

| Profil | Rahmen | Daten 2,5k | Daten 10k | Training | Testpartien 10+0,1 |
|---|---|---|---|---|---|
| **P1 Tagesbetrieb** (Besitzer nutzt den PC) | ≤8 Threads; Gaming: 0; Zeittests nur exklusiv. Je Stunde | ≤9 Mio./h | ≤2,2 Mio./h | GPU nur nach Freigabe; 1 H512-Lauf 100 M ≈ 70 min | nur bei ungestörtem PC: 2–4 Slots, 240–480/h |
| **P2 Nacht** (geltende Regel, 10,7 h) | 4 Threads, keine GPU, keine Benchmarks | 48–62 Mio. | 12–16 Mio. | 0 | 0 |
| **P3 Dedizierte Nacht/Abwesenheit** (10 h, nur mit ausdrücklicher Freigabe) | 12–16 Threads **oder** GPU | ~117 Mio. | ~30–36 Mio. | bis ~17 Mrd. Zeilen·Epochen (praktisch: wenige Läufe mit Auswertung) | 6 Slots: ~7 000; CCRL-nah ~600 |
| **P4 PC aus** (ein 4-vCPU-Container, 10 h, sofern Sitzung läuft) | keine GPU, flüchtig | 18–32 Mio. | 4,5–8 Mio. | 0 ohne neuen GPU-Server | ~4 200 |

P4 setzt voraus, dass eine Sitzung aktiv ist und durchläuft; das ist nicht garantiert. Zeittests in der Cloud sind nur innerhalb desselben Rechners vergleichbar. Rams Server ändern P4 erst, wenn sie gemessen sind (§14).

### 16.3 Erkenntnis pro Rechenstunde

**Der Engpass ist die Auswertung, nicht das Training:** Ein H512-Lauf kostet ~1 h GPU, sein Urteil auf ±7–10 Elo aber 2 000–4 000 Partien, also 3–6 h bei 6 Slots. Mehr Netze oder Daten als auswertbar sind, bringen keine Erkenntnis.

| Rang | Arbeit | Rechenaufwand | Beantwortet |
|---|---|---|---|
| 1 | Vorhandene Daten auswerten, Code und Label-Pfad prüfen | fast 0 | Fehlerquellen, Messdesign |
| 2 | Kontroll-Gauntlet (§15.2 A/B) | 4 000–8 000 Partien | Ist die Schwäche echt? |
| 3 | Zeittest eines bereits vorgefilterten Kandidaten | 2 000–8 000 Partien | annehmen oder verwerfen |
| 4 | Fixed-Node-Vorfilter | billiger je Partie | welcher Kandidat den Zeittest verdient |
| 5 | Kontrollierter Daten-/Label-Arm (2,5k gegen 10k, gleiche Rechenzeit) | ~1–2 Nächte Daten + Training + 4 000 Partien | wohin die große Datenproduktion gehen soll |
| 6 | Massendaten | viele Nächte | erst sinnvoll nach Rang 5 |

Die Rangfolge ordnet neue Arbeit nach Informationswert; sie **ersetzt nicht** die vereinbarte Reihenfolge.

**Sinnvoller Rhythmus (nach Freigabe):** P2 nachts Daten für die nächste vorab definierte Frage; P3 gelegentlich für Training oder Gauntlet; P4 tagsüber oder nachts ein Test oder eine Analyse; morgens ein Ledger-Eintrag. Realistisch ist **eine Entscheidung mit etwa ±7–10 Elo je Testtag**, nicht ein Elo-Gewinn je Tag.

## Quellen
Repository: `LATEST.md`, `docs/MASTER-ROADMAP.md`, `docs/research/GENERATION-LEDGER.md` (Branch `claude/analysis-calib-mirror-20261222`), `analysis/night-20261222/BENCHMARK-BERICHT.md`, `docs/V0.7/CALIB-MIRROR-AVG3-2026-12-22.md`, auf `claude/research-nnue-20261223`: `docs/research/audit-20261226/{LOCAL-VS-CLOUD,AUDIT-CLAUDE}.md`, `docs/V0.7/H512-SATURATION-STAGE1-2026-12-22.md`, `docs/V0.7/FACTORIZATION-AND-GEN15-5000-FEASIBILITY-2026-12-21.md`, `docs/V0.5/CCRL-LICENSE-REVIEW.md`, `docs/research/GEN17-MORGENBERICHT-20261226.md`; Quellcode `src/` auf `dot/gen17-strength-20261225`.
CCRL: <https://computerchess.org.uk/ccrl/404/about.html>, <https://computerchess.org.uk/ccrl/4040/about.html>, <https://computerchess.org.uk/ccrl/404/>, <https://computerchess.org.uk/ccrl/4040/>, <https://computerchess.org.uk/ccrl/404/rating_list_all.html>. Zusätzlich: GitHub-Issue #57, `docs/V0.7/DATAFORGE-AUDIT-2026-12-21.md`, `docs/V0.5/N6-LABEL400-PHASE1-QC-2026-12-15.md`.
Nicht geprüft: Roh-PGNs und Logs, lokale Packs, Quellcode fremder Engines, CCRL-Forum.
