# Blackthink: Forschungs-Masterplan (Stand 23.12.2026)

Zusammenführung von neun Berichten in `work\gen2-run\n7\agents\`: `audit\AUDIT.md` [AU], `time-mgmt\ANALYSE.md` [TM], `nnue-arch\ANALYSE.md` [NA], `nnue-evolution\ANALYSE.md` [NE], `search-perf\ANALYSE.md` [SP], `dataforge-ultra\DESIGN.md` [DF], `plans\PROJEKT-PLUS-100.md` [P100], `plans\FUENF-TAGE-AUTONOMIE.md` [AUT], `plans\REMOTE-MONITORING.md` [RM].

**Status:** Für diese Berichte wurde heute Nacht nichts gebaut, ausgeführt oder neu gemessen. Zahlen stammen aus vorhandenen Läufen und Dateien. Seit dem Audit wurde der Fehler beim Auswerten der Urteile in `n7_pipeline.py` behoben und an Beispielzeilen getestet. Trainings-Records tragen ein `u32 game_index` (nur je Kampagne eindeutig). Keine Elo-Prognosen; Einzelgewinne werden nie addiert.

## 1. Kurzfassung

- Am belastbarsten: MAX-A2 gegen MD bei 10+0,1 mit +69,7 [+57,7; +81,9] (nur gegen die eigene Vorversion) und die Bestätigung AVG3 gegen g13c0 (fixed +36,6, TC +40,1) [AU].
- Offen: MAX-A2 30+0,3 (zuletzt gelesen 60 Paare, +64,4 [+32,7; +97,2], zwei Paare unter Fremdlast) [AU].
- Zurückzuziehen: StagedPicker-Bewertung, NPS H768v2, H768 v1 als Aussage zur Netzbreite.
- Nächste Schritte: Protokoll- und Messfehler beheben, Morgenauswertung, dann H768 v2 spielen, TM07 zu Ende testen und MAX-A2 extern kalibrieren.
- +100 Elo allein durch Daten und Netze ist ein Ziel, keine Prognose [P100].

## 2. Zurückgezogene oder unzuverlässige Ergebnisse [AU]

| Ergebnis | Urteil | Grund |
|---|---|---|
| StagedPicker NPS -0,73 %, `diff_on_vs_off=0` | **zurückziehen** | Code war inaktiv: nur bei `BadCaptOrder=0`, MAX-A2 setzt 2 (`bt-max-staged/src/search.cpp:366,:681`) |
| NPS H768v2 gegen H512 +1,4 % | **zurückziehen** | neben laufenden Partien gemessen |
| H768 v1 fixed -2,6 [-13,1; +7,9] | **keine Breitenaussage** | 256 neue Neuronen tot |
| H768 v1 NPS -5,9 % / -10,3 % | nur Rechenkosten | ein Durchgang |
| Lazy NPS -2,17 % (H512) / +0,4 % (H768) | neu messen | unter Messauflösung, Aktivität nicht gezählt; zulässig nur "kein Gewinn nachgewiesen" |
| LOO FutLmr -11,6 [-22,9; -0,3] | neu messen | Grenze knapp unter 0 bei 7 Armen |
| LOO IIR, TTEval, Razor, LmrAdapt, LmrHist | weder Beitrag noch Schaden belegt | KI enthält 0; nicht darauf basierend entfernen |
| AVG3 FINAL +27,1 / +37,1 (SPRT) | mit Vorbehalt | Frühstopp kann Punktwerte nach oben verzerren |
| g14-Zwischentests; 1+0,01 +41,0; Extern 3341 [3328; 3354] | Hinweis bzw. mit Vorbehalt | KI mit 0 / Ruhe nicht dokumentiert / Schnelltest, kein CCRL-Rating |

**Morgens ohne Rechenfenster:** 30+0,3 zusätzlich ohne Paare idx 2/3 auswerten und beide Rechnungen berichten (gleiches Urteil, sonst unentschieden); Urteil aus der `verdict:`-Zeile in `tc.log` lesen. Lauf nicht abbrechen.

## 3. Bekannte Fehler, vor Experimenten zu beheben

| # | Fehler | Abhilfe / Abnahme | Quelle |
|---|---|---|---|
| F1 | Urteilsauswertung H1/H0: **behoben** (siehe Status). Das Audit nennt zusätzlich: `n7_pipeline.py:80` liest die letzte `final:`-Zeile eines fortgeschriebenen Logs; ob das mitbehoben ist, ist hier nicht belegt | Log ab Start-Offset lesen; Test H1, H0, unentschieden, Abbruch nach altem `final` | AU 2.2 |
| F2 | Hashes nur für `cand/base/net` (`n7_pipeline.py:237`), Netz-Overrides fehlen; Fortsetzen prüft nur den Knotenmodus (`sprt.py:264-267`); abgelehntes Netz spielt klassisch weiter (`uci.cpp:257-266`) | Fingerabdruck aller Binärdateien, Netze, Optionen, TC, Eröffnungen je State-Zeile; Abbruch bei Abweichung oder "EvalFile rejected" (3 h) | AU 2.3 |
| F3 | Feature-Abnahme erkennt inaktiven Code nicht (`n7_max_features.py:61-62`) | Aktivitätsnachweis (Zähler > 0 oder geänderter Baum); `max-a2-staged-tc` nicht reaktivieren | AU 2.1, SP |
| F4 | NPS-Messung: gleiche "off"-Werte 2,7 % auseinander | feste Knoten, A/B abwechselnd, >= 20 Paare, Kernaffinität, exklusive Lease; A/A-KI enthält 0 und ist schmaler als ±1 % | AU 2.5, SP 2 |
| F5 | Val/Train überschneiden sich (1,6 %, meist Endspiele); nur eine Val-Datei zur Epochenwahl | unabhängiger Testsatz (Experiment 4) | NE, DF |
| F6 | Virtuelle Features: Summe `ft`+`vft` kann die Loader-Grenze verletzen (`nnue_train.py:249-251`, `nnue.cpp:167-172`) | vor Experiment 17 klemmen | NA V1 |
| F7 | Autonomie nicht aktivierbar: Queue verklemmt (fehlende `needs`), CPU-Jobs hängen an GPU-Jobs, GPU-Wartezeit zählt als Laufzeit, Kalibrierung meldet "done" trotz Abbruch, Queue deckt 5 Tage nicht ab | Blocker 1-5 und Abnahmeliste in AUT; Aktivierung nur durch den Besitzer. Vorher Nachtmonitor/Nachtqueue mit `AWAY_24H` abstimmen | AUT |

Weitere Rahmenbedingungen: GPU-Sperre `auto/GPU_SAFETY_PAUSE.json` ist gesetzt, GPU nur mit Freigabe (900 MHz / 100 W) [P100]. Freie Platte widersprüchlich (~150 GB laut Auftrag, 60-62 GB laut Roadmap am 22.12.): vor Datenerzeugung messen. Fernüberwachung: nichts eingerichtet; empfohlen ist eine private Statusdatei im Cloud-Ordner, erst nach Freigabe des Anbieters [RM].

## 4. Gelöste Widersprüche

| Thema | Widerspruch | Gefolgt wird |
|---|---|---|
| `TMStopPct`/`TMMtg` | SP (E6) schlägt 60-70 vor; TM: 100 und 26 sind mit H0 gescheitert, Serie geschlossen | **TM**, weil es Messergebnisse kennt. Zwischenwerte ungetestet, nachrangig; SP-E6 entfällt |
| Partienummer | frühere Annahme / `dataforge/PLAN.md`: nicht gespeichert | **DF** und Statusfakt: `game_index` vorhanden; Pool-Dateien noch gegen Heuristik prüfen (E0) |
| Val-Dateien DataForge/H768 | Auftragsannahme: verschieden | **NE**: gleicher SHA, Verluste direkt vergleichbar |
| H768-Gate | NA: Fixed-KI-Untergrenze > 0; NE: TC [0,+5]; AU: TC nur bei Fixed-Untergrenze > -10 | TC-Zulassung nach **AU** (bestehende Regel; Fixed benachteiligt Tempo nicht), Übernahme nach **NE**; NA selbst nennt Fixed bei langsameren Netzen nur Vorfilter |
| Trainings-Abnahme | NA/P100: SPRT [0,+5]; DF: TC-Untergrenze > 0 plus Seed 7 | DataForge-Arme nach **DF** (vorab festgelegt); Übernahme sonstiger Netze nach P100 (SPRT und größer als Seed-Streuung) |
| Ablationen | Warteschlange: drei TC-Screens zu je 200 Paaren | **AU**: ±25 Elo Auflösung reicht nicht, stattdessen Fixed mit 1.200 Paaren |
| Lazy | AU: neu messen; SP: zurückstellen | erst Zähler auslesen (**SP**), unter ca. 10 % Ersparnis zurückstellen; NPS nach F4 |
| Sparse/Mehrschicht | P100 führt Architektur als Stufe 4 | **NA**: Sparse lohnt für das heutige Netz nicht; Studie erst nach H768-TC und versiegeltem Testsatz |

## 5. Experimente nach Priorität

Die Rangfolge ist eine qualitative Einschätzung aus erwartetem Nutzen, Evidenz, Aufwand und Risiko, keine Elo-Prognose. Evidenz: M = Messsignal, C = Codebefund, H = Hypothese.

| Rang | Experiment | Nutzen (erwartet) | Evidenz | Aufwand | Risiko |
|---:|---|---|---|---|---|
| 1 | H768 v2 gegen H512 | hoch, entscheidet Netzbreite | M (nur Loss) | Matchzeit | niedrig |
| 2 | TM07 zu Ende testen | hoch | M (offen) | < 1 h | niedrig |
| 3 | Externe Kalibrierung MAX-A2 | hoch (Einordnung, kein Gewinn) | M | 1-2 h | niedrig |
| 4 | Testsatz und Seed-Rauschmaß | hoch (Voraussetzung) | C/M | 0,5-1 Tag | niedrig |
| 5 | DataForge-Pilot A-D | mittel bis hoch | M (Loss) | GPU + 3 Matches | niedrig |
| 6 | Labeltiefe / selektives Relabeln | mittel bis hoch | H | CPU-Stunden | mittel |
| 7 | Build-Matrix `-march`/LTO | mittel (Tempo) | C | 2-3 h | niedrig |
| 8 | Schlagzug-History-Malus | mittel | C/H | 1 h | niedrig |
| 9 | Pawn-History in `hist_score` | mittel | C/H | 2 h | niedrig |
| 10 | LMR für verlierende Schlagzüge | mittel | C/H | 2 h | mittel |
| 11 | Ungetestete Suchschalter | offen | H | nur Matchzeit | niedrig |
| 12 | NodeTM | mittel | H | < 1 h | mittel |
| 13 | Datenmenge und Vielfalt | offen, evtl. hoch | H | hoch | mittel |
| 14 | Trainingsrezept (lr, Stopp) | mittel | M (Loss) | 4 GPU-Läufe | niedrig |
| 15 | Teil-Iteration nicht verwerfen | niedrig bis mittel | C/H | 2 h | mittel |
| 16 | FutLmr / LmrAdapt+Razor neu messen | klein (Aufräumen) | M (schwach) | 1 h | niedrig |
| 17 | Virtuelle Features | niedrig bis mittel | C/H | 2 h | niedrig |
| 18 | SEE-/Bitboard-Doppelarbeit | klein (Tempo) | C | 4 h | niedrig |
| 19 | TT-Score als Stand-Pat | klein bis mittel | C/H | 2 h | niedrig |
| 20 | Faktorisierter Ausgabekopf | offen | H | 0,5 Tag | niedrig |

**Gemeinsame Protokolle** (Kandidat gegen Kontrolle, gepaarte Eröffnungen, Schalter Default aus):
- *Suche [SP]:* Fixed 25k 600 Paare (weiter bei Punkt > +5), dann 1.200 (weiter bei Untergrenze > 0), dann TC 10+0,1 SPRT [0,+5], max. 3.000 Paare. Aus = bitgleich, an = Baum nachweislich geändert.
- *Zeit [TM]:* nur TC, 1 Thread, exklusiv. Stufe A 3+0,03 SPRT [0,6], Stufe B 10+0,1 SPRT [0,5] mit neuen Eröffnungen, je max. 2.000 Paare. Abnahme: H1 in A; in B H1 oder bei Kappung Punkt > 0 und Untergrenze > -3; keine zusätzlichen Forfeits. Vor Release 120+1 und 2 Threads ohne Forfeit.
- *Netz [NA]:* gleiche Daten, Seed, Schritte, Startnetz; eine Änderung je Arm; Export-Gate (<= 1,0-1,5 cp, Engine = Python, AVX2 = skalar); Fixed 25k 1.000 Paare als Filter (ca. 25 min bei 12 parallel); Übernahme nur mit TC-SPRT [0,+5] und zweitem Seed. Val-Loss entscheidet nie.
- *Tempo [SP]:* bestmove/Knoten/Score/PV identisch (>= 100 Stellungen, 200k Knoten); NPS-Untergrenze > 0 und Punkt >= +1 %; TC-SPRT nur für das Paket.

**1. H768 v2 gegen H512.** Stand: technisch gesund (keine toten Neuronen), Val-Vorsprung 0,14 % aus je einem Seed, kein Spielergebnis gefunden (`n7\h768v2\`) [NE]. Test: NPS nach F4, fixed 25k 1.000 Paare, TC 10+0,1 SPRT [0,+5] max. 600 Paare, falls Fixed-Untergrenze > -10. Abnahme: TC bestanden; Fixed positiv und TC nicht: Tempoarbeit; Fixed <= 0: zuerst Labels/Daten. Zeit: ca. 1-2 h fixed und ca. 5 h TC bei 2 parallel. Abhängigkeit: F2 (bis dahin beide Netz-Hashes manuell notieren).

**2. TM07.** Stand: implementiert, aus (`bt-max-lazy/src/search.cpp:1028-1045`); früher +9,7 [-3,2; +22,7] bei 3+0,03, offen, auf altem Netz (`n51-night-2026-12-12\sprt\tm07.done.json`). Test: Zeit-Protokoll neu, alte Paare nicht poolen. Zeit: A ca. 10 h, B ca. 30 h (Hochrechnung). Abhängigkeit: keine. Ob `bt-max-lazy` dem Kandidaten entspricht, ist zu prüfen. Optional vorher Zeit-Protokollzeile je Zug (V0, 2-3 h).

**3. Externe Kalibrierung MAX-A2.** Stand: 3341 gilt für Mirror AVG3 [AU/P100]. Test: gleiche Referenzen, Eröffnungen, TC; optional NPS OD gegen MD. Abnahme: Differenz mit KI berichten, nie mit Selbstspiel addieren. Zeit: ca. 10 h exklusiv. Abhängigkeit: 30+0,3-Urteil, F7 Blocker 4 falls über Autopilot.

**4. Testsatz und Rauschmaß.** Neue Partien, neuer Seed, alle Packs ausgeschlossen, 200k-Referenz, nie zur Epochenwahl; H512-Kontrolle mit Seed 7 [NE, P100]. Abnahme: ordnet vorhandene Netze mit bekanntem SPRT-Ergebnis richtig; Seed-Streuung bekannt. Zeit: CPU ca. 0,5 Tag plus Labeln, 35 min GPU plus 1 Match. Dazu CPU-Diagnosen: Fehler je Bucket, Clip-Anteile [NA V0], Neuronen-Ablation [NE Prio 6].

**5. DataForge-Pilot A-D.** Stand: A/B trainiert, B bestes Val -0,28 % gegen A (ein Seed); für C/D kein Trainingsverzeichnis gefunden (`n7\dataforge\`) [NE]. Test: nach bestehendem Plan, Val zusätzlich alle 100 Schritte in Epoche 1-2. Abnahme: TC-Untergrenze > 0 gegen A, Seed 7 fixed bestätigt; gleiche Rechenzeit getrennt bewerten (C/D ca. 4,5x teurer je Stellung). Zeit: ca. 30 min GPU + 3 Matches. Abhängigkeit: GPU-Freigabe. Die neue `dfu`-Pipeline ist ungeprüft; ihr E0 (Tests, `game_index`, Durchsatz) kommt vor jeder Nutzung.

**6. Labeltiefe und selektives Relabeln** (NE Prio 7, P100 Stufe 3, DF E1-E4 zusammengeführt). Test: erst 2.500/10k/40k gegen 200k-Referenz (10k muss den quadratischen p-Fehler um >= 25 % senken), dann dieselben Stellungen 2,5k gegen 10k bzw. Original / 5 % zufällig / 5 % nach Priorität. Abnahme: TC-Untergrenze > 0, auch bei gleicher Rechenzeit. Zeit: Relabel 5 % von 100 Mio. ca. 1,7 h, 100 % ca. 35 h (Schätzung). Abhängigkeit: Experiment 4; Engine-Aufruf zum Relabeln fehlt noch. Reliability-Gewichte sind unkalibriert.

**7. Build-Matrix.** Stand: kein `-march`, kein `-flto` (`CMakeLists.txt`, `n7_overdrive_build.py`); nur NNUE-Kernels nutzen AVX2; CPU Zen 3 [SP]. Test: `x86-64-v3`/`znver3`, mit/ohne LTO, jeweils PGO; vorher `n6_pgo_build.py`-Ergebnisse prüfen; danach Sampling-Profil (3 h). Tempo-Protokoll. Abhängigkeit: F4, freies Fenster.

**8. Schlagzug-History-Malus auch bei ruhigem Cutoff.** `bt-max-lazy/src/search.cpp:816,:825`. Such-Protokoll.

**9. Pawn-History in `hist_score`.** Zählt in der Ordnung (`:231`), fehlt in LMR/History-Pruning (`:682-688`); Marge nicht gleichzeitig ändern. Such-Protokoll.

**10. LMR für SEE<0-Schlagzüge.** Heute nie reduziert (`:714`); 1 Ply, nicht im/bei Schach, mit Re-Search. Such-Protokoll.

**11. Ungetestete Schalter** `LmrFrac`, `RFPImp`, `ImprovingFallback`, `NMPEvalR` (`uci.cpp:55-72`), einzeln. Nicht erneut: `LMP`, `LmrCut`, `QDelta`, `LowPlyHist`. Zu `LowPlyHist` passt das Screen-Ergebnis H0 [AU].

**12. NodeTM.** `search.cpp:1016-1027`, aus, nie auf Stärke gemessen. Unverändert allein testen; nur bei Signal eichen (Tiefe >= 7, Mittel ca. 1,0). Zeit-Protokoll. Kombination mit TM07 erst nach Einzeltests und mit Deckel.

**13. Datenmenge und Vielfalt** [P100 Stufe 2]. 25/50/100 Mio., Stichprobe nach Partien, gleiches Schrittbudget, weniger Stellungen je Partie, breitere Eröffnungen; Warmstart-Einfluss vorher klären. Abnahme: 100 gegen 25 Mio. TC-Untergrenze > 0. Zeit: je 25 Mio. ca. 2,2 h CPU und 3,5 GB, 35 min GPU je Arm. Abhängigkeit: Platte, GPU, Ergebnis von 5.

**14. Trainingsrezept H512.** Stand: Val-Minimum bei Epoche 5 bzw. 1, danach schlechter [NE]. Arme: Early Stop, lr 1e-4, Cosinus über 6 Epochen, Halbierung bei Plateau. Val nur zur Vorauswahl (Abstand > Rauschmaß), Match für Sieger und Basis. Zeit: 4 x <= 35 min GPU. Abhängigkeit: 4.

**15. Teil-Iteration übernehmen.** Bei Abbruch wird die laufende Iteration verworfen (`search.cpp:985-991`). Vorher prüfen, dass der Bestzug zuerst gesucht wird; Häufigkeit harter Abbrüche messen; Datengenerierung ausnehmen. Fixed-SPRT [0,5], dann Zeit-Stufe A. Folgeexperiment nur bei Erfolg: Abbruch innerhalb der Iteration (TM V4).

**16. Ablationen wiederholen.** "Ohne LmrAdapt+Razor" und FutLmr mit neuen Eröffnungen, je 1.200 Paare fixed. Entfernen nur bei Untergrenze > 0 plus TC-SPRT [0,+5]. Zeit: ca. 20 min je 1.200 Paare bei 12 parallel, ca. 4 h für beide bei 2 parallel. Abhängigkeit: 30+0,3-Urteil.

**17. Virtuelle Features.** Implementiert (`--virtual-features`, `tools\n7_fold_virtual.py`), kein Stärketest gefunden; Reihen 5-8 sehen 5,9 % der Stellungen [NA]. Arm mit/ohne nach F6. Netz-Protokoll, dazu Bucket-Fehler. Zeit: 2 x 35 min GPU. Bei Erfolg danach neuer Königs-Bucket-Schnitt (NA V4a).

**18. Doppelarbeit entfernen.** SEE zweimal je Schlagzug (`search.cpp:214,:348,:686`); Bitboards bei jedem Zug (`evaluator.cpp:161-173`). Tempo-Protokoll, gebündelt. Danach nach Profil: TT-Prefetch, Eval-Cache, gekachelter Refresh.

**19. TT-Score als Stand-Pat in qsearch.** negamax nutzt ihn (um `search.cpp:510`), qsearch nicht (`:334`); keine Mattwerte. Such-Protokoll.

**20. Faktorisierter Ausgabekopf.** 8 unabhängige Köpfe (`nnue_train.py:193`); nur im Training gemeinsam plus Delta. Netz-Protokoll, nicht im selben Arm wie 17. Zeit: 2 x 35 min GPU. Abhängigkeit: Bucket-Diagnose aus 4.

**Reserve (nicht gerankt):** Singular negative Extension; TT-Cluster; "leichter Zug"; Budget nach Phase; Inkrement/`movestogo`-Robustheit (Nichtregression [-5,0]); Gegneruhr; Ponder-Gutschrift (Bot pondert nicht); LV-Stichprobe und Fast-Duplikat-Filter (DF E4/E5); PSQT-Direktpfad; Ausgabe-Buckets; Ergebnisanteil lambda > 0; Pairwise/Schichtstapel; Bauernpaar-/Threat-Merkmale; H1024/H2048 (H2048 nur, wenn H1024 den statischen Fehler um >= 20 % senkt). StagedPicker wird nicht weiterverfolgt, solange `BadCaptOrder=2` gilt.

**Projektgrenzen +100 [P100, Vorschläge, vorab festzuschreiben]:** Referenz R0 einfrieren; Erfolg nur extern mit Punkt >= +100 und Untergrenze >= +80; Zwischenprüfung nach Stufe 3 (< +40: derzeit unwahrscheinlich); Stopp nach zwei Generationen mit TC-Gewinn < +10, Platte < 20 GB ohne Löschfreigabe oder WHEA/GPU-Sperren. Teacher-Wechsel nur bei TC-Gewinn und nicht schlechteren Labels; Test auch gegen ein 2-3 Generationen altes Netz [NE].

## 6. Offene Forschungsthemen (noch nicht bearbeitet)

Die Berichte enthalten dazu keine eigene Untersuchung; genannt ist nur, was sie am Rand berühren.

| Thema | Berührt | Offen |
|---|---|---|
| Stockfish-Konzepte | nichts Systematisches; NA verlangt Eigenimplementierung ohne fremden Code, Netze, Daten | Abgleich von Such- und Netzkonzepten, Lizenzprüfung |
| Such-Intelligenz | Einzelschalter (8-11, 19) | Zusammenspiel der Heuristiken, systematisches Parameter-Tuning, SMP |
| Trainingswissenschaft | Rezept, Rauschen, Labels | Verlustfunktion, Optimierer, Lernkurven über Datenmenge, Beitrag einzelner Neuronen |
| Hardware-Optimierung | Build, AVX2, NPS | Profil, Speicher/Cache, Parallelitätsgrad, GPU-Durchsatz bei 900 MHz |
| Endspiele | Val-Überschneidung, Bucket 0; 5-Steiner-Syzygy als Besitzerentscheidung | Endspielsuite, Tablebases, Endspielschwächen |
| Taktik | Risiko spät gefundener Taktik (NodeTM) | Taktiksuite, Analyse übersehener Züge |
| Gegneranalyse | externe Anker, Gegneruhr; N6-A8F: Abstieg in Verlustpartien beginnt im Mittelspiel | Verlustpartien gegen fremde Gegner auswerten |
| Spielstil | nichts | Definition, Messgröße, Verhältnis zur Stärke |
| Innovationslabor | Sparse/Pairwise, adaptive Teacher-Suche im Generator | Verfahren und Abbruchregeln für spekulative Ideen |

## 7. Offene Entscheidungen des Besitzers

GPU-Fenster je Stufe; DFRC und 5-Steiner-Syzygy (Download); Löschregel für alte Datenpakete; Umfang externer Kalibrierungen (Vorrang vor Experiment 16?); Netzformatänderungen; Aktivierung der Autonomie; Fernüberwachung und Anbieter.

## Nachtrag (Orchestrator, 23.12.)

Der offene Punkt zu F1 (alte final:-Zeile nach Abbruch) ist ebenfalls behoben und mit Beispielprotokollen getestet: n7_pipeline.py wertet nur noch die Ausgabe des aktuellen Laufs aus.
