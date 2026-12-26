# Lesender Such-Audit auf 39f631be und Nachträge zu den zwei Zeittests (2026-12-26)

Nur Quelltext und vorhandene Logs gelesen: kein Build, kein Testlauf, keine Messung, keine Codeänderung. CONFIRMED heißt
hier „durch Lesen am Codepfad belegt“, nicht reproduziert; Häufigkeit und Elo-Wirkung sind nirgends gemessen.

**MAX-A2-Optionen** (Matches): PawnHist=1 ContHist=1 CaptHist=1 BadCaptOrder=2 IIR=1 TTEval=2 Razor=1 LmrAdapt=1
LmrHist=1 HistPrune=1 FutLmr=1; Standardwerte u. a. Singular=1, Futility=1, SEEPrune=1. Aus: LiteLegal, QStaleLazy,
CorrHist, NodeTM, TM07, ProbCut, LMP, LmrCut, LmrFrac, QDelta, LowPlyHist, Threat*, Guard*. Ob der Cloud-Teacher diese
Optionen nutzt: hier NICHT GEPRÜFT.

## 1. Zeittests 10+0.1 (beide Arme je Match)

| | LmrCutoffCnt | LmrTTNoisy |
|---|---|---|
| Basis | 39f631be | 39f631be |
| Kandidat | 39f631be + `port-39f631be.patch` | d41faafe |
| Netz SHA-256 | 134fc41cd6585f69e22526b54495b3f47343e2b4539fcc48efaaaae1072d2f96 | gleich |
| TC, concurrency, Hash, Threads | 10+0.1, 3, 64 MB, 1 | gleich |
| Ergebnis | +2,0 [-5,7; +9,8], 1200 Paare | +5,1 [-2,5; +12,6], 1200 Paare |
| Ø Knoten/Zug je Arm | **FEHLT** (PGN ohne Knoten/Tiefe/Zeit) | **FEHLT** |
| NPS-Delta % | **FEHLT** (nicht protokolliert) | **FEHLT** |

Vorhanden, aber **kein** Ersatz für Knoten/Zug im Match: Paritätsläufe über 200 Stellungen, Tiefe 10, Summe Knoten
aus → an: LmrCutoffCnt 11,90 Mio → 10,51 Mio (-11,7 %), LmrTTNoisy 11,90 Mio → 11,88 Mio (-0,2 %).

Unterschiede zum 30k-Screen:

- LmrCutoffCnt: Screen auf Forschungsquelle (61a01e95 gegen 52fc134f), Release ohne PGO/LTO, Standardoptionen beidseitig,
  Hash 16, concurrency 4, 30.000 Knoten, 1200 Paare, andere Eröffnungen. Match: 39f631be, PGO+LTO, MAX-A2, Uhr.
- LmrTTNoisy: Screen mit denselben Binaries und Optionen wie das Match; Unterschiede nur 30.000 Knoten statt 10+0.1,
  concurrency 4 statt 3, 1500 Paare, andere Eröffnungen.

## 2. Prüfliste Suche (Zeilen in 39f631be)

Priorität: M = mittel, N = niedrig, - = keine Aktion.

| Nr | Ort | Prüfpunkt und Begründung | Status | In MAX-A2 | Prio |
|---|---|---|---|---|---|
| 1 | src/search.cpp:682-683 | HistPrune hat keine Schach-/Matt-Ausnahme: ein ruhiger Schach- oder Mattzug mit History unter -2500·Tiefe wird bei Tiefe ≤4 (Nicht-PV, nicht 1. Zug, kein Killer) übersprungen. Futility (679-681) und SEE-Prune (686, nur Matt) sind geschützt. | CONFIRMED | aktiv | M |
| 2 | src/search.cpp:317 | QStaleLazy überspringt den Legalitätstest, sobald die Seite Figuren hat: Patt mit nur gefesselten/blockierten Figuren erhält Stand-Pat (Gegenprobe des Owners `R5bk/8/5KB1/8/8/8/8/8 b`). | CONFIRMED | aus | N |
| 3 | src/search.cpp:549-552 | Mit LiteLegal=1 liefert Reverse-Futility den statischen Wert ohne Terminalprüfung (Patt möglich). Der TT-Cutoff (492) überspringt sie ebenfalls; Patt-Knoten selbst speichern aber keinen Eintrag (556). | CONFIRMED | aus | N |
| 4 | src/search.cpp:131-134 | minor_index: `BISHOP << 1` verliert Bit 63 und wird per OR mit Springern vermischt (Kollisionen). Nur Weiß betroffen. | CONFIRMED | aus (CorrHist=0) | N |
| 5 | src/search.cpp:494 | IIR wirkt auch bei ply 0: ohne Wurzel-TT-Eintrag (z. B. searchmoves, das nicht speichert, 877) wird die Wurzeltiefe um 1 gekürzt, gemeldet wird die volle Tiefe. | CONFIRMED | aktiv, nur Sonderfall | N |
| 6 | src/search.cpp:694-701 | Die Excluded-Suche läuft am selben ply und kann pv_[ply]/pv_len_ hinterlassen, wenn danach kein Zug alpha hebt; der Elternknoten kann diese Zeile kopieren. Vermutlich nur PV/Ponder kosmetisch. | SUSPECT | aktiv | N |
| 7 | src/search.cpp:490, 877 | TT-Werte ignorieren Partiehistorie (Repetition); wegabhängige Remiswerte können wiederverwendet werden. Verbreitete Vereinfachung. | SUSPECT | aktiv | N |
| 8 | src/tt.cpp:41 | Halfmove <64 teilt einen Eimer: Nicht-Matt-Werte von Zählerstand 0 und 63 sind austauschbar, obwohl der 50-Züge-Horizont verschieden ist. | SUSPECT | aktiv | N |
| 9 | src/search.cpp:585-590, 734 | cutnode_ wird vor dem Nullzug-Kind nicht gesetzt (veralteter Wert). | SUSPECT | aus (LmrCut=0) | N |
| 10 | src/tt.cpp:93-96; search.cpp:490, 325 | Matt-Scores nahe der 50-Züge-Grenze: Hauptsuche prüft Distanz, qsearch nutzt sie nur bei halfmove 0. | CLEAR | aktiv | - |
| 11 | src/tt.cpp:43-69 | XOR-Schema, Bucket im geschützten Datenwort, leerer Slot gilt als Fehlschlag. | CLEAR | aktiv | - |
| 12 | src/tt.cpp:63-65 | Ersetzung: tiefere Einträge derselben Generation bleiben, Hashzug bleibt erhalten. | CLEAR | aktiv | - |
| 13 | src/tt.cpp:81-91 | Matt-Umrechnung ply-relativ in beide Richtungen. | CLEAR | aktiv | - |
| 14 | src/search.cpp:67-82 | Repetition: Suchpfad zweifach, Partie davor dreifach; durch halfmove begrenzt, Nullzug setzt halfmove 0. | CLEAR | aktiv | - |
| 15 | src/position.cpp:168-188, 433-440 | En-passant nur bei legalem Schlag im Schlüssel; Nullzug entfernt ihn vor dem Seitenwechsel. | CLEAR | aktiv | - |
| 16 | src/position.cpp:200-210 | Ungenügendes Material nur bei toten Stellungen (≤1 Leichtfigur oder Läufer einer Farbe). | CLEAR | aktiv | - |
| 17 | src/search.cpp:449, 474-475 | 50-Züge-Regel: Matt geht vor; Wurzel ausgenommen. | CLEAR | aktiv | - |
| 18 | src/search.cpp:305-311, 462-468 | MAX_PLY: Matt/Patt vor 50 Züge vor Bewertung; Array-Größen passen. | CLEAR | aktiv | - |
| 19 | src/search.cpp:620-642; search.hpp:72-77 | ProbCut-TT-Unterdrückung nur bei EXACT/UPPER unter pc_beta (Korrektur vorhanden). | CLEAR | aus | - |
| 20 | src/search.cpp:691-700 | sbeta = tt_score - 2·depth nur bei Nicht-UPPER, Tiefe ≥ depth-3, keine Matt-Scores; keine Rekursion, erster Alternativzug wird nie beschnitten. | CLEAR | aktiv | - |
| 21 | src/search.cpp:701 | Multi-Cut gilt auch in PV-Knoten; verbreitete Entwurfsentscheidung, kein Korrektheitsfehler belegt. | CLEAR | aktiv | - |
| 22 | src/search.cpp:694-698, 877 | Excluded-Suche: kein TT-Cutoff, kein NMP/RFP/Razor/TTEval, kein TT-Store. | CLEAR | aktiv | - |
| 23 | src/search.cpp:816-824 | CaptHist: Index nach unmake, EP = Bauer, Bonus/Malus beschränkt. Bei ruhigem Cutoff kein Malus für Schläge (Entwurf). | CLEAR | aktiv | - |
| 24 | src/search.hpp:48-53; search.cpp:214-215 | BadCaptOrder=2: verlierende Schläge sicher hinter allen ruhigen Zügen; Beförderungen ausgenommen. | CLEAR | aktiv | - |
| 25 | src/search.cpp:85-87, 107-111, 181-184 | History-Updates bleiben in ihren Grenzen (int16). | CLEAR | aktiv | - |
| 26 | src/search.cpp:170-177, 851-861 | PawnHist-Index (Seite, 256 Bauern-Eimer, Typ, Feld) und Update nach unmake konsistent. | CLEAR | aktiv | - |
| 27 | src/search.cpp:94-112, 364-368 | ContHist-Stack in Suche und qsearch gesetzt; Nullzug markiert NO_PIECE. | CLEAR | aktiv | - |
| 28 | src/search.cpp:506-510 | TTEval=2 nur passende Bound-Richtung, Tiefe ≥ depth-2, keine Matt-Scores. | CLEAR | aktiv | - |
| 29 | src/search.cpp:566-571 | Razoring: Patt prüft die qsearch; Abbruch beachtet. | CLEAR | aktiv | - |
| 30 | src/search.cpp:578-615 | NMP: nicht ohne Figuren, nicht doppelt, 50-Züge-Schutz, Matt gekappt, Verifikation stellt nmp_min_ply_ wieder her. | CLEAR | aktiv | - |
| 31 | src/search.cpp:714-776 | LMR: r in [0, depth-2], Wiederholungssuchen in richtiger Reihenfolge. | CLEAR | aktiv | - |
| 32 | src/search.cpp:345-358 | qsearch: in Schach alle Ausweichzüge; Beförderungen immer; Mattschläge nicht per SEE entfernt. | CLEAR | aktiv | - |
| 33 | src/search.cpp:781, 1016-1027; search.hpp:78-92 | NodeTM-Beförderungsindex passt in 192 Plätze; Zähler je Iteration zurückgesetzt. | CLEAR | aus | - |
| 34 | src/search.cpp:896-912 | Zeitbudget: hart ≤ verfügbar, weich ≤ hart, mindestens 1 ms. | CLEAR | aktiv | - |
| 35 | src/search.cpp:59-65, 956, 1046 | Knoten-/Zeitgrenzen; Tiefe 1 wird nicht durch Knotengrenze abgeschnitten; Ponder setzt die Uhr aus. | CLEAR | aktiv | - |
| 36 | src/search.cpp:962-998 | Aspiration endet (Fenster wird voll), unvollständige Iteration wird verworfen. | CLEAR | aktiv | - |
| 37 | src/search.cpp:888-894; uci.cpp:335-361 | Helper-Reset: Killer, Excluded, Parameter, Netz je Suche; History bleibt bis ucinewgame/Optionswechsel; Tabelle geteilt, nur Hauptsuche erhöht die Generation. | CLEAR | nur Threads>1 | - |
| 38 | src/search.cpp:19-33; uci.cpp:246-255 | Optionswechsel (außer TM07) leert Heuristiken und TT. | CLEAR | aktiv | - |
| 39 | src/see.cpp:85-157 | Schwellen-SEE: EP, Röntgenangriffe, Fesselungen, Königsschlag, Beförderung beim ersten Zug. Beförderung beim Rückschlag nur als Bauernwert (Näherung), Schachlegalität nicht modelliert (dokumentiert). | CLEAR | aktiv | - |
| 40 | Laufzeit: Stack-Tiefe, Datenrennen Helper | nicht durch Lesen entscheidbar bzw. Teil des Threading-Audits der Elternsession. | NOT CHECKED | - | - |
| 41 | src/movegen.cpp, make/unmake, src/nnue.cpp, evaluator, Autoload, bench(), Teacher-Build | Aufteilung: prüft die Elternsession. | NOT CHECKED | - | - |
| 42 | Threat*, Guard*, LowPlyHist, Correction-Update, LmrFrac, DiagRootTrace | nur überflogen, kein Urteil. | NOT CHECKED | aus | N |

Summe: 42 Prüfpunkte; CONFIRMED 5 (davon in MAX-A2 aktiv: Nr. 1, Nr. 5 nur im Sonderfall), SUSPECT 4, CLEAR 30,
NOT CHECKED 3. Keine Änderung vorgeschlagen oder vorgenommen; Nr. 1 wäre nach Aufhebung des Stopps der erste Kandidat
für einen Regressionstest.
