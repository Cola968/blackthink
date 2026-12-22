# Blackthink – Master-Roadmap (einziger zentraler Plan)

Stand 2026-12-22, 09:10. Branch `claude/n6-nnue-repair`. Gilt auch nach Sitzungswechsel und Kontextkomprimierung.
Belege: `V0.7/DATAFORGE-AUDIT-2026-12-21.md` (Anhang, kein zweiter Plan), Koordination mit Codex: `bt-n51/docs/V0.5/N6-H512-SEARCH-COORDINATION-2026-12-14.md`.
Status: geplant · implementiert · ungetestet · in Validierung · bestanden · verworfen · blockiert. Kennzeichnung: **M** gemessen, **A** abgeleitet, **H** Hypothese.

## 0. Feste Regeln
- Nacht 22:20–09:00: max. 4 CPU-Threads, keine GPU, keine Benchmarks, leise. WHEA/Instabilität → Stopp.
- `main`, Release 0.6.0, Lichess-Token, Veröffentlichung, CCRL-Einreichung: nichts ohne ausdrückliche Freigabe des Besitzers.
- Holdout-/Audit-Stellungen und Kalibrierungseröffnungen nie ins Training. Keine fremden Daten, Netze oder Code.
- Keine Elo-Addition, keine Beförderung bei unklarem Ergebnis, keine Löschung von Daten ohne Freigabe.
- Infrastruktur-Freeze: Neues läuft isoliert und ersetzt nichts ohne nachgewiesenen Vorteil. Codex-Branches nicht anfassen.
- Ziel: 3.400 → 3.500 → 3.600 Elo (später 3.700+), gemessen. Leitkennzahl: nachgewiesener Elo-Gewinn je 100 Rechenstunden.

## 1. Morgenablauf 2026-12-22 (Konflikte beachten)
Ab 09:20 warten mehrere Ketten gleichzeitig: OVERDRIVE-Pipeline, `n7_morning_chain` (B-vs-A), `n7_release_stability_2p1`, dazu Codex-Fenster A (nicht per Lease geschützt). Dazu hält der angehaltene Gen16-v2-Trainer die GPU-Lease (blockiert alle Zeit-Tests).

| Zeit | Schritt | Verantwortlich |
|---|---|---|
| 09:00 | Kalibrierung endet; Ergebnisse sichern; Morgenbericht | Claude |
| 09:05 | Gen16-v2-Trainer (PIDs 19896/10628) **fortsetzen** (Auftrag „Gen16 auslaufen lassen"), ~35 min GPU + Tests; `auto/PAUSE` erst danach gezielt behandeln; kein Gen17-Autostart (Gen17-Wache) | Claude |
| 09:20–09:40 | Codex-Fenster A (2 Threads, `-j2`); dafür vorher Lease setzen, damit kein Zeit-Test parallel läuft | Claude |
| danach | nacheinander per Lease: Gen16-v2/v3-Tests → OVERDRIVE-Vergleiche → B-vs-A → 120+1-Stabilität | Claude |
| danach | Gen17-Datenversuch, H768-Pilot, Audit-Experimente | nach Freigabe/Fenster |

Hinweis: Gen16 hat laut Zustand noch v3 sowie die p16-Kontrollen `''` und `f` im Rezept. Sie gehören zu „Gen16 auslaufen lassen". v2 ist nur durch Fortsetzen des Prozesses erhaltbar; ein Neustart trainiert von vorn.

## 1a. Ressourcen und Reservierungen (Stand 22.12. 10:20)
- Automatisches Codex-Fenster (`gen2-run/codex_window.py`, Aufgabentext noch aus Gen 6): seit 22.12. nur noch mit aktueller Anforderung `auto/CODEX_WINDOW_REQUEST` (Datum + Aufgabe); Sicherung `codex_window.py.bak-20261222`. Lease-Regeln unverändert.
- Unwirksam, weil abgelaufen: `auto/night_quiet.json` (bis 20.12.), Pilot in `leases/policy.json` (bis 20.12.). Nachtschutz heute: Scheduler/`night_enforce` und Kontrolle durch Claude.
- Bewusst aktiv: `n7/night/HALT`, Gen17-Wache, `lichess/PAUSE`, Freigabedateien für `conthist_confirm` und `disagree_train_chain`.
- Alte Windows-Aufgaben `Blackthink-N4-Campaign-Resume` und `-Milestone-Pipeline` (ohne nächste Laufzeit, zuletzt 20.12.): nicht geändert, Löschen nur auf Zuruf.

## 2. Aufgabenliste

| ID | Aufgabe / Ziel | Status | Wer | Abhängig von | Prio | Offene Tests / Ressourcen | Akzeptanz | Nächster Schritt |
|---|---|---|---|---|---|---|---|---|
| K1 | Externe Kalibrierung Mirror AVG3 | bestanden (Messung): 3341, 95 %-KI 3328–3354, kein CCRL-Rating; +29,4 [+10,6; +48,5] vs A11W bei gleichen Gegnern/Eröffnungen | Claude | – | 1 | 2108 Partien | erfüllt | Bericht `V0.7/CALIB-MIRROR-AVG3-2026-12-22.md` (inkl. Methodik); Rohdaten-Branch `claude/analysis-calib-mirror-20261222` (539df5b2, Holdout) |
| K2 | Mirror AVG3 vs Gen16 c0 | bestanden (Messung): −6,8 [−30,5; +15,8], 308 Partien, kein Unterschied belegt | Claude | K1 | 1 | – | erfüllt | ggf. mehr Partien, externe Kalibrierung Gen16 c0 |
| G16 | Gen16: v2, v3, p16-Kontrollen (c0 bestanden/provisorisch, v1 verworfen) | in Validierung (v2 seit 09:02 fortgesetzt) | Claude | GPU | 1 | GPU, fixed + STC | bisherige Beförderungsregeln | auslaufen lassen; Gen17-Wache aktiv |
| G17 | Gen17 Mirror: A3 auf Gen16- statt Gen14-Daten, gleiche und volle Menge | geplant | Claude | G16 | 2 | GPU ~1–2 h, fixed + TC | TC-Gewinn mit KI > 0 | Packs/Rezept festlegen |
| W1 | BTNN v3 / A3-Wide inkl. H768+H1024 (`1d2571b8`) | in Validierung: alles grün außer **einer veralteten Zahl** in `nnue` (bench 34018 erwartet, 34256 auch beim Champion); Trainingstest folgt | Codex (Zahl), Claude (Tests) | Codex-Fix | 1 | kurzer Nachlauf `nnue` | alle Tests grün | Nachlauf |
| W2 | H768-Pilot (**bedingte Freigabe 22.12.**, heute nach Gen16 und GPU-Teacher), danach H640/H1024 | wartet auf Gates | beide | W1, G16, S20 | 2 | GPU; Training vor 22:20 | Gates: (1) A3-Wide inkl. H768/H1024-Gradienten bestanden (2) GPU-Probetraining + Export + Neuladen + Bewertungsgleichheit (3) Eltern `avg3.pt` 6848393f (ergibt `.bnn` 49aef591, zu verifizieren) (4) H512-Kontrollarm: gleiche Daten (voller Gen16-Pool), Schritte, Seed, Rezept (5) eine Engine für beide Netze (6) Parameter/Laufzeit/VRAM dokumentiert. Kein Release-Übergang; bei Fehlern nicht erzwingen | Gate-Skript nach W1 |
| S1 | Lazy Accumulator | **nicht bewertet**: A3-Testnetze laden auf dem Lazy-Zweig nicht | Codex | Testfix | 3 | Parität, dann NPS | Parität, NPS-Gewinn | Codex |
| S2 | Staged MovePicker (`b7889b1f`) | eingereiht: Paritätstest `search` | Codex (Code), Claude (Test) | Lease | 3 | Parität, dann NPS | bitgleich + schneller | Statisch gefundener Paritätsfehler (Killer live gelesen; Test nur 12k Knoten): an Codex gemeldet |
| S3 | TT / Rule50 | Test `3a7685ce`: 7 Fehler; 1 davon Testfehler (known_check=0), 6 ungeklärt (erwarteter Cutoff bleibt aus); weder belegt noch widerlegt | Codex | Testfix | 2 | Wiederholung | Befund vor finalem Release | Codex |
| S4 | Adaptive LMR, LMR 175 vs 225, weitere Suche | geplant | Codex/Claude | CPU-Fenster | 3 | SPRT + TC | H1 und TC nicht negativ | Testplan `N7-SEARCH-TEST-PLAN.md` |
| S5 | History: PawnHist (fixed +8,5 H1), CaptHist/ContHist unklar, ProbCut unklar, LowPlyHist verworfen | in Validierung | Claude | OVERDRIVE | 2 | TC offen | Kombination als Ganzes gemessen | `n7_conthist_confirm` wartet auf Freigabedatei |
| S6 | OVERDRIVE 0.7.0-Kandidat vs 0.6.0 (Regression bestanden) | in Validierung: fixed 25k **+25,6 [+15,8; +35,4]**, 1000 Paare, H1 (Suche + Netz zusammen vs 0.6.0; nicht trennbar); TC offen; **ohne History-Optionen** (Mirror-Arme fehlten am 22.12. 09:20) | Claude | S5 | 2 | perft, UCI, Determinismus, NNUE-Parität, Matt, Zeit; fixed, TC, 120+1, extern | alle Stufen bestanden; keine Veröffentlichung ohne Freigabe | direkte Vergleiche |
| S7 | FastCheck/PGO der Engine: D vs A TC +13,9 [+0,4; +27,5], klassisch unklar; B vs A offen | in Validierung | Claude | 09:20 | 2 | B-vs-A auf 23.12. verschoben | Bestätigung mit neuen Eröffnungen | Morgenkette |
| S8 | Correction/Continuation History | implementiert, teils getestet | Codex | S5 | 3 | SPRT | H1 + TC | nach OVERDRIVE |
| S9 | Threat Awareness, NNUE Threat Features (Prototyp ~−14 % NPS, kein Elo-Beleg) | geplant | beide | W1 | 4 | Pilot + TC | TC-Gewinn | Merkmalsmatrix |
| S10 | Pawn-Pair-Features, mehrschichtige NNUE, PSQT | geplant | beide | Architekturtests | 4 | Pilot | TC-Gewinn | Sättigungsmatrix |
| S11 | King-Bucket-Mirroring (BT-A3) | bestanden intern (+36,6 fixed, +40,1 TC vs Gen13 c0) | Claude | K1 | – | externe Bestätigung | K1 | – |
| S12 | Zeitmanagement | geplant | ChatGPT/Codex | – | 4 | TC | TC-Gewinn | Inventar liegt vor |
| S13 | SPSA-Parameter | geplant | Codex | S6 | 4 | CPU-Fenster | H1 | nach Kandidatenfixierung |
| S14 | SIMD/Cache-Optimierungen | geplant | beide | Profil | 3 | NPS + Parität | bitgleich + schneller | Profil erstellen |
| S15 | DNA-Spielstilanalyse; Holdout-Aggregat der Kalibrierung mit Codex-Parser `74592df` gelaufen (`gen2-run/dna/`, 2108/2108) | Zähler liegen vor, ohne Deutung; kein Training/Tuning | Claude/Codex | K1 | 5 | Referenzanalyse nur separat freigegeben | Bericht | – |
| S16 | Endspielqualität, Syzygy (Download nur mit Freigabe) | geplant | Claude | K1 | 3 | Analyse | Befund | Endspielauswertung der Kalibrierung |
| S17 | Ältere Suchkandidaten: CorrHist (+1,3, unklar), CorrExcl, BadCaptOrder, LmrHist + HistGravity, RootEffortOrder, SEE-Umwandlungs-Guard; Codex-Dokumente Search-Scaling-Campaign und Search-Trace | Stand je Kandidat zu klären | Codex/Claude | OVERDRIVE | 4 | SPRT + TC | H1 und TC nicht negativ | Fensteranfragen Codex 22.12.: SEE-Reuse, Dynamic Aspiration, LMR/LMRDiv, CaptHist+BadCaptOrder, RootEffortOrder; nach Gen16 nacheinander |
| S18 | Sättigungsmatrix (`docs/V0.7/NNUE-SATURATION-MATRIX.md`, Codex-Branch) mit Nachtergebnissen nachführen | geplant | Claude | K1, G16 | 4 | – | Matrix aktuell | nach Gen16 |
| S19 | Sättigungsfrage H512: Stufe 1 fertig (`V0.7/H512-SATURATION-STAGE1-2026-12-22.md`): **weder belegt noch ausgeschlossen**, Val-Loss taugt nicht zur Auswahl | in Validierung | Claude | G16 | 1 | Stufe 2/3 | Ursache mit Belegen getrennt | siehe 2b |
| S20 | GPU-Teacher Durchsatztest (Freigabe 22.12.: 1 h, **nach vollständigem Test Gen16 v2, vor v3**, kein Großlauf); bei vielversprechendem Durchsatz danach kleiner Qualitätsvergleich GPU-Teacher vs Suchlabels | wartet in der Lease-Schlange | Claude | Gen16 v2 | 1 | bis 21:30 | Bericht mit 1e8/1e9/1e10, Bewertungen ≠ akzeptierte Positionen | auswerten |
| S21 | Suchänderungen getrennt vom Netz: OD vs MD (gleiche FastCheck+PGO-Behandlung, beide Mirror AVG3) | eingereiht: fixed 25k nach OVERDRIVE-TC, TC in der Nachtwarteschlange | Claude | S6 | 2 | 600 Paare fixed, 400 Paare TC | Elo mit KI | abwarten |
| S22 | H1024 eigenständig untersuchen (nach H768; auch bei schwachem H768 nicht ausgeschlossen): technisch vollständig vorbereiten (Gradienten, Export, Laden, Probetraining, NPS); voller Lauf separat zu entscheiden | geplant | beide | W1, W2 | 2 | GPU, NPS | gleiche Daten/Schritte | Probetraining zusammen mit H768-Gate |
| S23 | Versiegeltes Mess-Set mit tiefen Referenzlabels (nie Training, keine Kalibrierungsdaten) | geplant | Claude | CPU-Fenster | 1 | Labeln | ordnet bekannte SPRT-Ergebnisse richtig | Auswahlregel festlegen |
| S24 | **OVERDRIVE MAX** (Besitzer 22.12.): MAX-A1/A2 = OVERDRIVE-Build + vorhandene Optionen, Netz Mirror AVG3, gegen Mirror-Champion MD; Kriterien in `tools/n7_max_run.py`; MAX-B (Tempo: King-Bucket-Änderung, TTPrefetch, ggf. Lazy nach Parität) braucht Merge + PGO-Build. Basis-Branch `claude/n7-overdrive-max` | A1 fixed 25k +15,9 [+3,8; +28,2] (600 Paare), A2 läuft; TC folgt | Claude | Lease | 1 | fixed 600 Paare je Variante, TC 500 Paare | TC-Untergrenze > 0 = neuer Rekord | Ergebnis, dann Ablation bzw. Eingrenzen |
| S25 | Stufen-Testpipeline (`tools/n7_pipeline.py`, Freigaben 22.12.): Warteschlange `gen2-run/pipeline/queue.jsonl` (12 Einzeloptionen), Nachtwarteschlange `night.jsonl` (22:20–08:40, 2 Partien, ohne GPU); Parallelbetrieb zum GPU-Training erst nach bestandener Reproduzierbarkeits- und Durchsatzprüfung | implementiert, in Validierung | Claude | Lease | 1 | Überlappungsprüfung beim nächsten Training | 24-h-Durchsatzvergleich am 23.12. | erste Ergebnisse berichten |
| S26 | Vergleichsmatrix A–F: {H512,H768,H1024} × {bisherige, verbesserte Labels}; nur begrenzte Piloten, gleiche Daten/Schritte/Startnetz; D–F erst nach Qualitätstest der Labels (S23, S20) | geplant | Claude | W1, S20, S23 | 1 | GPU | je Zelle fixed + TC | A/B heute/morgen, C danach |
| R1 | Release 0.6.0: 120+1, skalarer NNUE-Test, Ähnlichkeits-Audit, Lizenz, Paketintegrität | 120+1 bestanden: 200 Partien, 0 Forfeits, +13,9 [−6,9; +34,8] vs A11W; Rest offen | Claude | Fenster, Besitzer | 2 | 120+1 | 0 Forfeits/Crashes | ab 09:20 |
| R2 | CCRL-Einreichung | verschoben (Besitzer) | Besitzer | – | – | – | Freigabe | – |
| Q1 | Bestätigungsläufe (a16c0/a13c0, AVG3/a16c0, a16c0/a14c0) | blockiert (`n7/night/HALT`) | Claude | CPU-Fenster | 3 | 3 × 3000 Paare | SPRT | neu einplanen |
| Q2 | Uneinigkeits-Relabel-Pilot | implementiert bis Stufe 1; Training wartet auf Freigabe | Claude | GPU | 3 | 3 Arme | D besser als R | Labelanalyse prüfen |
| Q3 | Faktorisierung, Gen15-Tiefe, ORACLE-Volatilitätskopf, REGRET, TIME MACHINE | geplant (ORACLE/REGRET: ChatGPT) | – | – | 5 | – | eigene Kriterien | Dokumente liegen vor |
| Q4 | Lichess-Bot | pausiert (Besitzerwunsch) | Claude | – | – | – | – | nur auf Zuruf |
| Q5 | Blackthink Policy / Adaptive Search / Confidence, Roadmap 0.7–1.0 | geplant | – | – | 5 | – | – | – |

## 2b. Zusammengeführte Subagent-Empfehlungen (22.12.), Reihenfolge; keine neuen Freigaben
1. **S23 Versiegeltes Mess-Set** (für S19, D1, Label-Arm, GPU-Teacher-Qualität, Netzauswahl; ~½ Tag + Labeln). Zuerst.
2. **Vorhandenes ausreizen** (S19): 12 Mirror-ext-Netze und AVG3 von a16c0 testen; zweiter Seed als Rauschmaß. Kaum GPU.
3. **W1 → W2/D1:** nach bestandenem A3-Wide 2×2 {H512,H768}×{25,100 Mio}; Label-Arm 2,5k vs 10k (~11 Mio; der 200k-Pilot ist dafür zu klein).
4. **Ziele verbessern, je eine Änderung** (H): Score/Ergebnis-Kalibrierung je Generation, Verlustexponent 2,0 vs ~2,5; GPU-Teacher erst, wenn sein Fehler gegen die tiefe Referenz kleiner ist als der der 2,5k-Labels.
5. **Tempo** (mit Codex): Lazy Accumulator (S1; `push` aktualisiert heute immer beide Akkumulatoren), Finny-Refresh bündeln.
Datenpipeline (D5, je bitgleich prüfen; Angaben des Subagents, noch nicht nachgeprüft): Zugfolgen/Scores je Halbzug mitschreiben (BTD hat keine Rochade-/EP-/Uhrfelder); Zählung verworfener Suchen (Schach, |Score|>1000) vor billigerem Budget; Trainer profilieren (0,49 Mio Zeilen/s); TT je Partie wiederverwenden; Deduplizierung vor >1 Mrd. neu entwerfen (SQLite würde ≥80 GB brauchen, A).
Zurückgestellt: H2048, Mehrschicht/Pairwise/Sparse, Pawn-Pairs, neue Buckets, neue Optimierer, GPU-Massenlabeling. Threat-Features nur als kleiner Vorversuch nach H768 (S9).

## 3. Forschung Trainingsdaten (kein Großlauf; 10 Mrd. bleibt Fernziel)
**Zentrales Ziel: 30.000–35.000 hochwertige, möglichst unabhängige, nutzbare Positionen/s** (heute **M** 3.258; also 9–11×). Dafür gibt es noch **keinen belegten Weg**. Gewinne werden nie multipliziert, nur als Ganzes gemessen.

Das frühere Turbo-Ziel (400–600 Partien/s, Theorie bis 1.000/2.000) ist durch das Positionsziel abgelöst, aber nicht gestrichen: Analyse und Benchmarkmatrix stehen im Audit, Teil 2.

### D1 Skalierungsexperiment (höchste Priorität der Datenforschung)
- H512; 12,5 / 25 / 50 / 100 / 150 Mio. Verschachtelte Stichproben, gezogen **nach Partien**, gleiche Mischung der Generationen.
- Arm „gleiches Budget": je 1,0 Mrd. gesehene Zeilen (~35 min je Lauf, ~3 h). Arm „gleiche Epochen" (20): 8/17/34/68/102 min, ~3,8 h. (**A** aus 0,49 Mio. Zeilen/s)
- **Warmstart verfälscht:** `a13c0-best` hat bereits auf Daten der Gen 9–13 gelernt, kleine Arme erben sie. Lösung: gemeinsamer Start aus einem Netz, dessen Trainingsdaten nicht im Pool liegen (Herkunft erst prüfen), sonst Start von null mit genügend Budget, dann nur relative Aussagen.
- Holdout: versiegelter, neu reservierter Block, in keinem Arm; dazu vorhandene Ausschlussschlüssel.
- Spielstärke: alle Arme gegen dieselbe Referenz, fixed-node 3.000 Paare (≈ ±6 Elo, **A**), Endpunkte zusätzlich TC. Zweiter Seed für die beiden besten.
- Danach H768 und H1024 (erst nach W1) auf 25/100/150 Mio. mit gleichem Budget.

### D2 Search Tree Mining
- Korrektur: TT-Einträge enthalten **keine Stellung** (nur Schlüssel). Ernten geht nur im Knoten während der Suche oder entlang der PV.
- Nur **exakte** Werte; Upper/Lower-Bounds (die Mehrheit bei Nullfenster-Suche) sind keine Labels. Keine QSearch-Stand-pat-Knoten, kein Schach, kein Schlagzug als bester Zug.
- PV-Stellungen sind stark mit den nächsten Spielstellungen korreliert (das Spiel folgt der PV). Unabhängiger sind Non-PV-Knoten, dort aber selten exakt.
- Kein Spielergebnis für Nebenzweige; unsere Rezepte nutzen λ=0, daher vorerst nutzbar.

| Zeilen/Partie | Zusatz je Suche (114/Partie, heute 63) | Zeilen/s bei 52 Partien/s |
|---:|---:|---:|
| 100 | 0,3 | 5.200 |
| 200 | 1,2 | 10.400 |
| 400 | 3,0 | 20.800 |
| 600 | 4,7 | 31.200 |
| 1.000 | 8,2 | 52.000 |

Das sind Rechenbeispiele. Wie viele taugliche Knoten eine 2.500-Nodes-Suche liefert, ist unbekannt. Ein Knoten tief im Baum hat oft nur 50–300 Nodes Unterbaum, also viel schwächere Labels (**H**). Schreibaufwand ist klein, **QC in Python (46 µs/Zeile, max. ~22.000 Zeilen/s) wäre der Engpass**.
Nachweis: (1) Zähler je Partie nach Typ/Tiefe/Unterbaumgröße, (2) Labelfehler gegen 50k-Referenz, (3) Duplikat- und Korrelationsquote, (4) gleich große Trainingsarme mit/ohne Baumzeilen.

### D3 GPU-Teacher und Destillation
- Nötige Labelrate für 10 Mrd. (24 h/Tag): 1 Tag 115.700/s · 3 Tage 38.600/s · 5 Tage 23.100/s · 10 Tage 11.600/s.
- GPU-Durchsatz vorwärts ist vermutlich nicht der Engpass (**H**; H512 **trainiert** schon mit 490.000 Zeilen/s). Ungemessen für H2048/H4096; Datendekodierung dürfte begrenzen.
- **Labeln ist nicht Erzeugen:** 10 Mrd. neue Stellungen in 1 Tag bräuchten 115.700 Stellungen/s aus der CPU.
- Ein Teacher muss **nachweislich besser** sein als die heutigen 2.500-Nodes-Labels. Ein größeres Netz auf denselben Labels kann sie höchstens gut annähern (**H**). Deshalb: tieferer Relabel-Anteil (10k–25k), ggf. Ergebnisanteil, H1024–H4096 (H4096 ≈ 25 Mio. Parameter), Überanpassung bei 150 Mio. Zeilen beachten.
- Kriterium vor jedem Masseneinsatz: statischer Fehler auf Holdout gegen 50k-Referenz kleiner als der der Suchlabels, danach Student-Training und TC.

### D4 Spielen und Labeln trennen (voller Aufwand, A/H bei 15 Mio. Nodes/s)
| Spiel-Nodes | Label | Zeilen/s (nur Suche) | Anmerkung |
|---:|---|---:|---|
| 100 | GPU-Teacher | ~83.000 | Spielqualität/Vielfalt fraglich |
| 250 | GPU-Teacher | ~33.000 | einziger rechnerischer Weg ins Zielband ohne Baumernte |
| 1.000 | GPU-Teacher | ~8.300 | |
| 100 | + 10 % mit 5.000 | ~22.000 | |
| 250 | + 10 % mit 5.000 | ~15.700 | |
| 1.000 | + 10 % mit 5.000 | ~6.500 | |

Zusätzlich anfallend: QC (nativ nötig), Eröffnungen (nativ), Dekodierung, GPU-Zeit in Konkurrenz zum Training (bisher negative Erfahrung mit Parallelbetrieb).
Gegenbeleg: Incipit erzeugt laut Datensatzkarte mit **5.000–15.000** Nodes je Zug, nicht mit wenigen hundert.

### D5 Bestehende Pipeline (bitgleich, isoliert)
1. Eröffnungen vorab parallel erzeugen: 9,5–14 % Wandzeit (**A**). Nachweis: Jobdateien byte-gleich.
2. QC parallel/nativ: ~10 min je 200k. Nachweis: Pack-SHA gleich.
3. PGO für `bt_selfplay`: an der UCI-Engine **M** +9,5–11 % NPS (PGO), +9–15 % mit FastCheck (1 Thread, Gen13 c0). Für den Selfplay-Build ungemessen. Nachweis: Blöcke byte-gleich, dann Zeit.
4. Worker 12 vs 16 im langen Lauf (kleine Probe: +5 %).
Alles erst in Tagesfenstern (Kompilieren/Messen).

### D6 Fast / Deep / Adaptive
Fast 1.000–1.500 je Zug · Deep Relabel 10k–25k auf ausgewählten Stellungen · Adaptive 25 % der Züge mit 5.000 (gespeichert), Rest 1.000. Benchmarkmatrix: Audit Abschnitte 8 und 17 (50–15.000 Nodes; 50 und 10k/15k als Randarme). Jeder Arm: Elo bei **gleicher Rechenzeit**, sonst keine Skalierung.

### D7 GPU-Architekturen
| | Idee | Einschätzung | Stufe |
|---|---|---|---|
| A | CPU-Suche, gebündelte GPU-Eval | für Alpha-Beta schlecht (Latenz je Knoten) | nur PoC-Zahl |
| B | viele asynchrone Partien | Batches möglich, großer Umbau (Coroutinen, winzige TT) | nach PoC |
| C | komplettes CUDA-Selfplay | Divergenz, Neubau; fremde Selbstauskünfte uneinheitlich | zurückgestellt |
| D | Policy-Value-Generator + Relabel | braucht Policy aus eigenen Daten | später |
| E | GPU labelt, CPU spielt (D3/D4) | **aussichtsreichste** | zuerst |

PoC (nach Freigabe, ~1 h, GPU frei): PyTorch-Vorwärtslauf unseres H512 und eines H2048, Batch 256–65.536, FP16/INT8, mit und ohne Transfer/Dekodierung; Ausgabe Labels/s, VRAM, Watt. CUDA-Graphs/Triton erst, wenn PyTorch nicht reicht.

### D8 Fremde Engines (öffentliche Angaben, nicht nachgemessen)
- **Incipit** ([Repo](https://github.com/adamtwiss/incipit), [Datensatzkarte](https://huggingface.co/datasets/adamtwiss/incipit-data)): 15.000 Nodes (frühe/n15a), 8.000, 5.000 je Zug; WDL je Datensatz an eigene Ergebnisse angepasst (Scores = 400·logit(E)), Rohsätze nicht mischen; Twin Games erwähnt, Nutzen nicht dokumentiert; DFRC 10–15 % der Daten; Relabel älterer Sätze mit 5-Steiner-Syzygy; Viriformat (4 B je Zug); ~78 Mrd. Stellungen / 654 Mio. Partien (~120 je Partie, abgeleitet; README nennt 67 Mrd.). Suchbaumdaten und Teacher-Netze: nicht dokumentiert.
- **Stockfish** ([Wiki](https://github.com/official-stockfish/nnue-pytorch/wiki/Training-datasets)): u. a. 5.000 Nodes je Zug aus DFRC-Buch.
- Noch offen: Coda, Reckless, PlentyChess, Stormphrax, Ethereal, Berserk, Lc0, Viridithas, Bullet, OpenBench im Detail; Lizenzprüfung öffentlicher Datensätze.

Folgerung (**H**): WDL-/Skalenkalibrierung je Datensatz und DFRC sind billige, bisher ungenutzte Qualitätshebel; DFRC braucht Chess960-Rochade in unserer Engine (prüfen).

### D9 Speicher, Skalierung, Betrieb
- Frei **M** 66 GB (Untergrenze 15). 10 Mrd. roh 320 GB; spielbasiertes Format 40–80 GB (**H**). Rollierendes Fenster + Reserve, Prüfsummen, Manifeste; Löschen nur mit Freigabe. Schreibvolumen 10 Mrd. ≥ 320 GB (SSD-Verschleiß unkritisch, **H**).
- Stufen 100 M / 300 M / 700 M / 1 Mrd / 1,5 / 3 / 5 / 7 / 10 Mrd nur bei Gewinn laut D1; je Stufe neuer Champion, Holdout, Elo-Gate. Warmstart, Mischung alt/neu, Relabel-Anteil je Stufe als eigener Test.
- Ressourcenprofile (Entwurf, keine Änderung am Manager): Nacht 4 Threads/keine GPU · Abwesenheit 12–16 Threads oder GPU (nicht beides ohne Messung) · normale Nutzung ≤8 · Gaming 0 · Zeit-Tests exklusiv. Energie je Million Stellungen erst mit Messgerät (CPU) bzw. `nvidia-smi` (GPU).

## 4. Hindernisse Richtung 3.600 und offene Entscheidungen
Hindernisse (**H**): unbekannter externer Stand des AVG3 (K1 läuft), begrenzte Netzkapazität H512 (MAX 512 im Release-Format), Suchrückstand gegenüber Spitzenengines, ein PC für Daten+Tests, wenig SSD-Platz.
Offen für den Besitzer (nicht vor morgen nötig): GPU-Fenster für D1 (D7-Durchsatztest ist freigegeben); 5-Steiner-Syzygy-Download (~1 GB) ja/nein; DFRC-Unterstützung als Ziel ja/nein.

## Autonomiebetrieb 23.–27.12.2026 (120 h; Plan, Start erst nach Freigabe des Besitzers)

**Rahmen (Besitzer 2026-12-22):** kein Codex; Eingriffe nur über Claude; Nachtmodus aufgehoben bis 28.12. 08:00 (Annahme), danach automatisch wieder normal. Temperatur-, Stabilitäts- und Ressourcenschutz unverändert. Keine Adminaktionen, keine Löschung von Trainingsdaten, keine Veröffentlichung, keine kostenpflichtigen Ressourcen, keine automatische Release-Übernahme. Codex-Branches werden nicht geändert; Korrekturen nur auf eigenen `claude/…`-Branches.

**Lokaler Betrieb ohne Claude:** deklarative Warteschlange mit Supervisor (vorab festgelegte Gates, max. 1 Wiederholung, 3 Fehler in Folge = Halt, Statusdatei, Wiederaufnahme nach Prozessabbruch). Regeln für Folgeentscheidungen stehen vorab in der Queue; keine Ad-hoc-Promotion.

| Tag | Exklusiv (Zeitkontrolle, NPS) | Parallel (Training, Fixed-Node, Daten) |
|---|---|---|
| 22./23. Nacht | P1 MAX-A2 gegen Champion 30+0.3 | – |
| 23. | P1 externe Neukalibrierung MAX-A2, Protokoll wie 21./22. (~10 h) | P2 Ablation fertig; P3 Bau/Tests/Parität Lazy, StagedPicker; P5 Entwicklungsset bauen |
| 24. | P3 Lazy/Staged mit MAX-A2 (NPS, dann SPRT); P2 beste Kombination | P4 H512-Kontrolle + H768; P5 8 Knotenstufen |
| 25. | P4 H768 gegen H512 (gleiche Knoten, gleiche Zeit) | P4 H1024; P8 DataForge-Durchsatz; neue Daten |
| 26. | P4 H1024-Test | P5 Trainingsarme bei gleicher Rechenzeit (Knoten gegen Menge); P6 adaptive Budgets/selektives Relabel |
| 27. | Bestätigung der besten Kombination (lange TC), externe Kalibrierung | P7 H1024-Teacher statisch prüfen; einmalig finaler Holdout; Bericht |

- **Label-Studie:** neues Entwicklungsset (20k, andere Validierungs-Shards); das versiegelte Set vom 22.12. bleibt finaler Holdout.
- **P7:** nur trainierte Netze. H2048-Training erst, wenn statisches H1024 den Fehler gegenüber H512 um mindestens 20 % senkt.
- **Abbruch/Schutz:** GPU ≥80 °C Training anhalten (fortsetzen <72 °C), ≥83 °C GPU-Auftrag beenden, nach zweitem Mal keine GPU-Arbeit mehr; WHEA-Fehler = alles stoppen; frei <20 GB keine neue Datenerzeugung, <10 GB Halt; RAM <2,5 GB jüngsten Auftrag anhalten; Kandidaten-Forfeit = Test ungültig; SPRT H0 = Kandidat verwerfen.
- **Ausweichaufgaben:** GPU blockiert → Label-Studie, Ablationen, Einzeloptions-SPRTs. CPU blockiert → Training. Platte knapp → nur Tests. Technische Abnahme scheitert → Kandidat zurückstellen, mit MAX-A2 weiter.
- **Risiken:** Platte 62 GB frei, bisher ~6 GB/Tag (24-h-Betrieb: bis ~15 GB/Tag möglich); Neustart durch Windows Update stoppt alles bis zur Anmeldung; 3500/3600 Elo sind Ziele, kein Versprechen (gemessen 3341, Schnelltest).

### Parallelbetrieb CCRL-Partien + Training (Besitzerauftrag 2026-12-22)
Test `tools/n7_ccrl_concurrency.py` (eingereiht): Kernaffinität (Partien auf Kern 6/7, Training auf 0-5), SF10-Bench (Eigenbau, Signatur 3939338) ohne/mit Training, Kriterium vorab: mittlerer NPS-Verlust und obere 95-%-Grenze <= 2 % je Kern, A-Streuung <= 1,5 %. Ergebnis `gen2-run/n7/ccrl-concurrency/REPORT.md`. Parallelbetrieb ist eine **mögliche Abweichung von den CCRL-Testbedingungen**; Ressourcenregeln erst nach bestandenem Test **und** Freigabe des Besitzers ändern. Bis dahin unverändert: Zeitkontrolle exklusiv.

### Prioritäten des Besitzers 22.12. ~16:35 (gelten vor der Tagesfolge oben)
Nach 100-W-Trainingstest und CCRL-Parallelversuch: **P1** Lazy Accumulator + StagedPicker abnehmen, einzeln auf MAX-A2, Tempo + Elo (`tools/n7_max_features.py`, Zweige `claude/n7-max-lazy|staged`, lokal) · **P2** H768 mit H512-Kontrolle · **P3** neue Suchoptionen screenen (QMateReuse `87bfd6f3`, CheckStateReuse `c0c66258`, SEE-Reuse `aac2fa98`, TT-Prefetch `09e8e017`, King-Bucket-Update `3723bdd4` = Tempo; GainHist `9d3ac3d7`, ThreatLMR `683d3c59`, ComplexityLMR `bdc9c3c9`, AspDynamic `d999a0fd`, CaptHistOrder `0ff228fb` = Stärke) · **P4** Pawn-Pair, Threat, Pairwise für Integration vorbereiten (bisher „zurückgestellt“, jetzt Vorbereitung) · **P5** H1024 nach ersten H768-Ergebnissen.
Weitere Gen16-Rezepte **zurückgestellt, nicht gestrichen** (`gen2-run/auto/PAUSE`; a16f nicht trainiert). Pipeline-Tagesläufer angehalten (Warteschlange erhalten).

### Leistungslimit und Thermik (Besitzer 22.12. ~17:08)
Fünf-Tage-Trainingsplan mit **100 W** (vom Besitzer gesetzt, Lüfterkurve optimiert). `tools/n7_power.py` prüft vor jedem GPU-Training das gesetzte **und** wirksame Limit (`gen2-run/auto/POWER_LIMIT.json`); Abweichung = kein Start (nach Neustart gilt wieder 200 W). Stabilitätsnachweis >= 30 min mit Sekundenprotokoll, Ziel dauerhaft < 75 °C, im H768-Training; Pause ab 80 °C, Abbruch ab 83 °C. Autonomiebetrieb erst nach vollständig bestandenem Supervisor-Test inkl. Trainingswiederaufnahme.

## Autonomieplan 23.–27.12., Fassung 2 (22.12. ~18:15; ersetzt die Tagesfolge im Abschnitt davor)

Ziel: möglichst viel **nachgewiesener** Elo-Gewinn je Rechenstunde. Ausgang: Mirror AVG3 3341 (externer Schnelltest, kein CCRL-Rating); MAX-A2 +69,7 gegen die eigene Vorversion bei 10+0,1. 3500/3600 sind Ziele, keine Zusage.

### Ressourcen (Fenster 23.12. 09:00 – 28.12. 08:00, ~119 h)
| Ressource | Messwert / Schätzung |
|---|---|
| GPU RTX 4070, 100 W | H512-Training 482.000 Positionen/s; H512 20 Epochen auf 51 Mio. ~35 min; H768 ~50 min, H1024 ~70 min (geschätzt) |
| CPU 8C/16T | Selfplay ~3.260 akzeptierte Positionen/s (25 Mio. ~2,2 h); Fixed 25k 1.200 Partien ~6 min; 10+0,1 ~1.000 Partien/h (8 parallel) |
| Externe Kalibrierung | ~10 h (Protokoll wie 3341: 10+0,1, 2 parallel, 1.800 externe Partien) |
| Platte | 62 GB frei; Paket 1–1,7 GB, 25 Mio. neue Positionen ~3–4 GB |

Aufteilung je 24 h: ~12 h exklusive Zeitkontrolle (keine Nebenlast), ~12 h Training, Datenerzeugung, Fixed-Node, Label-Arbeit. Training und CPU-Matches gleichzeitig nur mit überwachter Überlappung (<= 15 % Trainingsverlust). CCRL-Partien nie neben Training (Test 22.12. nicht bestanden).

### Experimente, Kriterien, automatische Folge
| Nr. | Experiment | Kriterium (vorab) | bei Erfolg | bei Misserfolg | Skript |
|---|---|---|---|---|---|
| E1 | MAX-A2 vs Champion 30+0,3 (heute Nacht) | SPRT [0,+5] | MAX-A2 = Suchbasis für E2–E7 | 10+0,1-Basis behalten, Optionen mit Ablationsbeleg (HistPrune, FutLmr) einzeln prüfen | bereit (Nachtläufer) |
| E2 | Externe Kalibrierung MAX-A2 (23.) | Bericht mit 95-%-KI, gleiches Protokoll | neue externe Bezugszahl | – | Läufer vorhanden, anzupassen |
| E3 | MAX-A2 ohne LmrAdapt und Razor | Fixed 25k 1.200 Paare: Untergrenze > 0 | TC 10+0,1 SPRT [0,+5] | verworfen | zu schreiben (klein) |
| E4 | H768 vs H512-Kontrolle (heute) | Fixed 25k 1.000 Paare, NPS, TC SPRT [0,+5] | H768 erzeugt Daten (G1); E6 | Fixed >= +10, TC negativ: Tempoarbeit (E5); Fixed <= 0: Labels/Daten zuerst (E8), breitere Netze hinten | bereit (Pilot) |
| E5 | Lazy auf H768, später H1024 | NPS >= +3 %, Ergebnisse identisch | TC zusammen mit H768 | zurückgestellt | zu schreiben (klein) |
| E6 | H1024 vs H512, gleiche Daten | wie E4 | Kandidat für G2 | zurückgestellt | Pilot anzupassen |
| E7 | Neue Suchoptionen einzeln auf MAX-A2 | Tempo: identisch und NPS >= +1 %. Stärke: Fixed 25k 600 Paare Punkt > +5, dann 1.200 Paare, dann TC | Sammelkandidat MAX-C, Bestätigung mit neuen Eröffnungen | verworfen (vermerkt) | Build-/Screen-Läufer zu schreiben |
| E8 | Label-Studie 250–10.000 Knoten (Entwicklungsset), dann Trainingsarme bei gleicher Rechenzeit (1k×viel, 2,5k, 5k×wenig) | Arm-Sieger nach Fixed + TC | Rezept für G1/G2 | 2.500 Knoten bleiben | zu schreiben |
| E9 | Adaptive Suchbudgets, selektives Relabeln, hybrider Teacher | nur falls E8 Label-Empfindlichkeit zeigt | kleiner Trainingsarm | entfällt | Analyse |
| E10 | Trainiertes H1024 als statischer Teacher | Fehler gegen H512 statisch -20 % | H2048-Vorversuch | entfällt | vorhanden (Label-Prüfung) |
| E11 | DataForge: akzeptierte Positionen/s | gemessener Gewinn bei gleicher Label-Qualität | neue Erzeugungseinstellung | unverändert | zu schreiben |
| E12 | Pawn-Pair, Threat, Pairwise vorbereiten | Windows-Tests, Formatentwurf, Parität | Prototyp nach dem 27. | – | Codex-/Forschungszweige |

### Trainingsgenerationen und Architekturen
- **G0** (vorhanden): Datenpool `pack-auto-16-train-p4` (51 Mio.) für H768/H512-Kontrolle und H1024.
- **G1** (25.): 25 Mio. neue Positionen mit dem besten Netz aus E1/E4; Rezept aus E8. Trainiert: H512 und die in E4/E6 überlebende Breite.
- **G2** (26.): nur wenn G1 gegen G0 in Fixed **und** TC gewinnt; sonst Ursache suchen (Labels, Datenmenge).
- Architekturvarianten im Fenster: H512, H768, H1024 (alle BT-A3); H2048/Pairwise/Pawn-Pair/Threat nur Vorbereitung.
- Gen16-Rezepte zurückgestellt. Keine automatische Übernahme in Release oder öffentlichen Champion.

### Ablauf
| Tag | Exklusiv (Zeitkontrolle/NPS) | Training/Fixed/Daten |
|---|---|---|
| 22./23. Nacht (4 Threads) | E1 | – |
| 23. | E2 (~10 h) | E3 Fixed, E7 Builds und Screens, E8 Entwicklungsset |
| 24. | E3/E4 TC, E5 | E6 H1024, E8 Knotenstufen |
| 25. | E6/E7 TC | G1-Daten, E8 Trainingsarme, E11 |
| 26. | Arm-Sieger TC | G1-Training, G2-Entscheidung, E9/E10 |
| 27. | Bestätigung des besten Kandidaten, externe Kalibrierung, einmaliger finaler Holdout | Bericht |

Fällt etwas aus, rückt die nächste bereite Aufgabe nach (Reihenfolge E-Nummern innerhalb derselben Ressource).

### Absicherung (Stand 22.12.)
| Gefahr | Schutz | geprüft |
|---|---|---|
| Speicher | < 20 GB keine Datenerzeugung, < 10 GB Halt; nichts wird gelöscht | Attrappen |
| Prozessabsturz | 1 Wiederholung, Übernahme laufender Aufträge, 3 Fehler = Halt | echt (Match, Training) |
| Beschädigter Checkpoint | wird umbenannt aufbewahrt, Training startet vom Ausgangsnetz | echt (Attrappendatei) |
| Blockierender Prozess | Stillstand > 90 min ohne Ausgabe oder Zeitgrenze = Stopp; Leases verfallen ohne Lebenszeichen | Attrappen |
| Neustart / 200 W | keine GPU-Reservierung und kein CUDA-Training ohne 100 W gesetzt und wirksam | Attrappen; echter Neustart nicht geprüft |
| Temperatur | Pause ab 80 °C, Abbruch ab 83 °C oder unlesbar | Attrappen |
| Hardwarefehler | neuer WHEA-Eintrag = alles stoppen | Attrappen |
| Fehlerdialoge | unterdrückt, Fehlercode statt Klick | echt |

**Offen:** (1) Zwei alte N4-Anmeldeaufgaben würden nach einem Neustart eigene Jobs ohne diese Prüfungen starten (Entscheidung des Besitzers). (2) Nach einem Neustart läuft nichts bis zur Anmeldung. (3) Skripte für E2, E3, E5–E8, E11 fehlen noch.

### Speicherplatz-Prognose 23.–27.12. (Stand 22.12. 18:45, gemessen 60 GB frei auf C:)
| Posten | Grundlage (gemessen) | 5 Tage |
|---|---|---:|
| Selfplay-Pakete (roh, Q, Train, Pool) | Gen16 = 3,5 GB je 25 Mio. | 2 Generationen + 1 Reserve: 10,5 GB |
| Trainingsläufe/Checkpoints | H512 0,28 GB je Lauf | ~20 Läufe: 6 GB |
| Netze, Builds, Protokolle | fastcheck 0,4 GB, .bnn 0,7 GB gesamt | ~1,5 GB |
| PGN + Spielstände | ~1,2 MB je 1.000 Partien | 200.000 Partien: ~0,5 GB |
| **Summe** | | **~19 GB → rund 40 GB frei am Ende** |
Ungünstiger Fall (bisherige Tagesrate 5,9 GB, alle Tage): ~30 GB → ~30 GB frei. Schwellen bleiben 20 GB (keine Datenerzeugung) und 10 GB (Halt). `tools/n7_cleanup.py` entfernt nur eindeutige Reste (ckpt-tmp, profraw, Lease-tmp; älter 24 h); derzeit 0,2 MB, also kein nennenswerter Gewinn.

### H768-Ursachenanalyse (22.12. 20:55; H768 weder befördert noch verworfen; H1024 zurückgestellt; H512 bleibt Hauptarchitektur)
**Befund: Der Pilot hat die Breite nicht getestet. Die 256 zusätzlichen Neuronen sind tot.**
- Aufweitung: neue Eingangsgewichte 0, Bias 0,5, neue Ausgangsgewichte 0. Aktivierung konstant → alle 256 Neuronen erhalten identische Gradienten (Spannweite exakt 0 = Symmetrie).
- Ihr Ausgangsgewicht erreichte maximal 0,0040; das QAT-Gitter (QB 64) rundet bis 0,0078 auf 0. Damit ist der Gradient auf die neuen Eingangsgewichte exakt 0: sie sind nach 62.560 Schritten unverändert 0. Quantisiert: 0 von 4.096 neuen Ausgangsgewichten ≠ 0. H768 rechnet also wie H512.
- Verlust über 20 Epochen: Training und Validierung beider Breiten innerhalb ±0,2 %. Fixed 25k: −2,6 [−13,1; +7,9].
- Quantisierung: H512 Val-MSE float 0,003071 / int 0,003075 (mittlere Abweichung 7 cp). H768 float 0,007771 / int 0,003074 (117 cp): die toten Neuronen wirken nur im Float-Netz als gemeinsamer Versatz (33–101 cp je Bucket), den die Quantisierung entfernt. Export-Gittertreue je 1,0 cp.
- NPS H768 gegen H512: −5,9 % (Pilot-Engine ohne PGO), −10,3 % (MAX-Build mit PGO). Lazy auf H768: +0,4 % (H512 −1,9 %), Ergebnisse identisch: kein messbarer Gewinn.
- Die Abnahmeprüfungen (Gleichheit, Gradiententest, Smoke) haben das nicht erkannt: keine prüfte, ob sich die neuen Gewichte im QAT-Training bewegen.

**Rezept „H768 v2“ (nicht vor morgen, erst CPU-Kleinversuch):**
1. Neue Neuronen paarweise: gleiche zufällige Eingangsgewichte je Paar, Ausgangsgewichte +1/64 und −1/64. Zu Beginn exakt funktionserhaltend (auch ganzzahlig), Gradienten ab Schritt 1, Paare unterschiedlich, innerhalb des Paars laufen sie auseinander.
2. Vorab-Gate nach Kleinversuch und nach Epoche 1: ≥ 90 % der neuen Neuronen mit Ausgangsgewicht ≠ 0 im Gitter, Eingangsgewichte verändert, Aktivierungen positionsabhängig und nicht paarweise gleich.
3. Lernrate 2e-4 beibehalten; Dauer nicht verlängern (bester Val-Verlust in Epoche 3–5, danach steigend, Lücke Val/Train 38 %). Beste und letzte Epoche exportieren.
4. Größeren/vielfältigeren Pool erst als zweiten Schritt, für H512 und H768 gleich (die Überanpassungslücke betrifft beide).

### Besitzerentscheidung 22.12. ~20:56
- **H768 v1 = fehlgeschlagener Architekturversuch** (tote Neuronen); **kein** negatives Ergebnis über die Breite. Sein TC-Test ist aus der Nachtwarteschlange entfernt.
- Kurztest MAX-A2 gegen Champion MD, gleiches Netz, 1+0,01, 200 Paare: **+41,0 [+17,0; +65,4]**, 123/201/76, 0 Forfeits; NPS 1,78 gegen 1,98 Mio. (10+0,1, 500 Paare: +69,7 [+57,7; +81,9]).
- Nacht (2 Partien parallel, max. 4 Threads): MAX-A2 30+0,3 (max. 500 Paare) → ohne LmrAdapt → ohne Razor → ohne beide (je 200 Paare, 10+0,1, gegen volles MAX-A2; Genauigkeit etwa ±25 Elo) → ältere Vergleiche. Externe Kalibrierung: nicht vorbereitet, 23.12.
- **H768 v2** morgen erster Trainingsauftrag, wenn alle Vorprüfungen bestehen. Die Prüfungen (Parität, Gradient durch QAT, Unterschiedlichkeit, inaktive Neuronen nach Epoche 1/5/10/20, Float gegen quantisiert) gelten dauerhaft für jede Architekturerweiterung, insbesondere H1024.

### Untersuchung „Woran liegt die Leistungsgrenze?“ (Besitzerauftrag 22.12. ~21:40; Durchführung ab 23.12., nichts neben laufenden Tests)
| Frage | Vorgehen | Aufwand/Stand |
|---|---|---|
| Duplikate, effektive Stellungszahl, Nachbarähnlichkeit, Phasen, Label-Verteilung, Train/Val-Überschneidung | `tools/n7_data_audit.py PACK OUT` je Paket (Gen14–16, Pool p4) | fertig; Stichprobe 400k: 97,8 % Nachbarn aus derselben Partie, Duplikate 0,02 %, Val in Train 0,06 % (Stichprobe, Vollauswertung offen) |
| Effektive Datenmenge | Trainingsarm mit 1/4, 1/2, voller Menge und Arm mit jeder 4. Stellung (weniger verwandt) bei gleicher Schrittzahl | GPU, nach H768 v2 |
| Label-Qualität/Suchtiefe | Label-Studie E8 (Entwicklungsset, 250–10.000 Knoten) | vorbereitet (`n7_label_quality.py`) |
| Taktisch/strategisch/schwer | Stichprobe 20k: Schach/Schlagzug vorhanden, |statisch − tiefe Suche| als Schwierigkeitsmaß; Verlust je Klasse | CPU |
| Val-Verlust gegen Elo | alle vorhandenen Netze mit SPRT-Ergebnis: Val-Verlust und Elo in einer Tabelle, Rangkorrelation | klein |
| Lernrate/Rezept H768 | erst nach v2-Spieltests: LR 1e-4/2e-4/4e-4, Early Stop (Geduld 3) gegen 20 Epochen, gleiches Raster für H512 | GPU |
| Unabhängiger Testsatz | **neu erzeugte** Selfplay-Partien (neuer Seed), `--testset` schließt jede Stellung aller Pakete aus, 200k-Knoten-Referenz; nie zur Checkpoint-Wahl. Das versiegelte Set vom 22.12. stammt aus Validierungsteilen und gilt dafür **nicht** | Erzeugung 23.12. |

**Entscheidungslogik:** Gewinnt mehr/vielfältigere Daten bei gleicher Architektur (Elo unter Zeitkontrolle) → Datenmenge; gewinnen bessere Labels bei gleicher Menge → Datenqualität; gewinnt ein Rezept bei gleichen Daten → Trainingsverfahren; erst wenn H768 bei gleichem Vorgehen unter Zeitkontrolle vor H512 liegt → Architektur.

**Overfitting-Überwachung:** `tools/n7_overfit.py` in Haupt- und schnellem Trainer; Warnung immer, Early Stop/LR-Halbierung nur auf Wunsch. Geprüft: Einheit, Nachspiel der echten Kurven, früher Stopp, LR-Senkung, Abbruch und Wiederaufnahme bit-identisch (beide Trainer, CPU); ohne Optionen Gewichte unverändert. Nicht geprüft: auf der GPU in einem echten Lauf.

### DataForge-Pilot (Besitzerfreigabe 22.12. ~22:00) und Autonomie-Vorbereitung
Datensätze A–D, Qualitätsanalyse und Versuchsplan: `gen2-run/n7/dataforge/PLAN.md` (auch im Morgenbericht). Aufträge vorbereitet in `gen2-run/autopilot/queue.pending.jsonl` (4 Trainings, 3 Matches, neuer Testsatz, externe Kalibrierung MAX-A2); **nicht aktiv**. Aktivierung 23.12. nach Prüfung.
