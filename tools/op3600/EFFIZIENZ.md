# Effizienzoffensive (Auftrag des Besitzers, 31.12.2026 13:00)
Maßstab: **bestätigter Elo-Gewinn je CPU- und GPU-Stunde** auf einem Ryzen 7 5700X, RTX 4070, 32 GB. Fernziel: Stockfish auf gleicher Hardware. G4 und Teacher XL haben Vorrang. Diese Liste ersetzt keine Versuche in OP3700-EXPERIMENTE.md, sie ordnet sie.

## 1. Bestandsaufnahme: schon vorhanden, nicht neu bauen
AVX2 im ganzen Netz, ganzzahlige Gewichte (int16/int8), schrittweise Berechnung von Haupt- und Angriffsteil, Zwischenspeicher für Königszüge (Finny), Auslassen von Nullen in der dichten Schicht, gemeinsamer Netzspeicher, PGO+LTO, bitgenauer Vergleich mit PyTorch; Warteschlange, Checkpoints, Pausen, Temperaturschutz, feste Auswahlregeln, zweite Runde mit frischen Eröffnungen. Lazy-Berechnung früher gemessen: +0,4 %, kein Gewinn.

## 2. Bilanz der Kampagne (Minuten gemessen; Elo nur aus Matches gegen G3 bei 5+0,05)
| Maßnahme | CPU-Matches | GPU | Ergebnis |
|---|---|---|---|
| Angriffsnetze thr1-thr18 (12 Bauarten, 393 min Matches) | 6,6 h | rund 8 h | thr12 +17,8 +- 13,0; extern +9,0 [-8,4; +26,1], nicht bestätigt |
| G4: neue Daten, vier Mischungen | 2,5 h | 0,6 h | **D +37,0 +- 8,6, A +29,1 +- 8,6** (dazu eine Nacht Datenerzeugung, 9 Worker) |
| Suchänderungen (RepUp, UncLmr) | 1,1 h | 0 | -2,6 +- 8,3 und -17,2 +- 11,2: kein Gewinn |
| getrenntes Bauernnetz | 0,3 h | 1 h | -8,3 +- 13,3: kein Gewinn |
Lesart: Am meisten je Stunde brachten **neue Daten plus kurzes Nachtraining (8 min GPU je Netz)**. Die Grafikkarte ist beim Netztraining nicht der Engpass, CPU-Zeit für Daten und Partien ist es.

## 3. Heute gemessen (13:05-13:15, Kern 0, ohne die Matches anzuhalten)
**a) Wo geht die Rechenzeit hin?** (G4-D, 13.346 Stichproben) Bewertung rund 55 %, davon Angriffsteil rund 25 % der Gesamtzeit (Zeilen addieren 14, Unterschiede suchen 8, Zustand 3), dichte Schichten 12, Hauptteil 11. Rest Suche, Zugsortierung, SEE.
**b) Angriffszeilen vorladen:** gleiche Knotenzahl, **-3,5 % +- 1,4**. Verworfen, Quelltext zurückgesetzt.
**c) Frisches Laufzeitprofil / Übersetzung für den eigenen Prozessor:** gleiche Knotenzahl, -5 % +- 5 / -9 % +- 6 gegen die jetzige Version. Kein Gewinn, bleibt.
**d) Wie viel vom Teacher-Fehler ist Label-Rauschen?** (eff/noise.py, 2.000 nie trainierte Stellungen, eigene tiefe Suche mit 40.000 Knoten als bessere Schätzung, nicht als Wahrheit; mittlerer quadratischer Fehler x 1000)
| | gegen gespeichertes Label | gegen 40.000 Knoten |
|---|---|---|
| gespeichertes Label (3.000 Knoten) | - | 1,04 [0,91; 1,20] |
| einzelne Teacher | 4,13-4,58 | 4,46-4,84 |
| **Mittel aller acht** | **3,91** | **4,19 [3,59; 4,84]** |
| halb Label, halb Teacher-Mittel | 0,98 | 1,64 |
- Der Fehler der Teacher ist überwiegend echt, nicht Rauschen. Tiefere Labels für alles können höchstens etwa ein Viertel davon berühren.
- Acht Netze gemittelt sind besser als jedes einzelne; Breite allein brachte 0,8 %.
- **Label und Teacher zu mischen macht das Label schlechter**, nicht besser. Destillation muss also über das Lernen helfen, nicht über bessere Zielwerte. Sie bekommt einen kleinen Pilot, keine Großinvestition.
- **5 % der Stellungen tragen 54 % des Fehlers**, 10 % tragen 68 %. Schlecht: 15-21 Figuren (6,4) und Bewertungen über 300 (6,2-8,6). Gut: Eröffnung und späte Endspiele.
- Der Abstand Label-Teacher findet sie billig (die obersten 10 % halten 59 % des Fehlers), aber nur 24 % der Label-Fehler. Die Uneinigkeit der Teacher ist schwächer (35 %).
- Grenze: gleiches Netz G3 in Label und Nachsuche; gemeinsame blinde Flecken sieht dieser Test nicht. Dafür der Prüfsatz von Ram.

## 4. Reihenfolge
Jede Maßnahme: Vorversuch, Auswahlmatch, frische Bestätigung, 20+0,2, dann extern. Gleiche Schritte, gleiche Rechenzeit. Kosten und Ergebnis kommen in Tabelle 2, auch Verluste.
| Rang | Maßnahme | Kosten | Entscheidung | Wann |
|---|---|---|---|---|
| E1 | **Wie viele Stellungen brauchen wir, und hilft ein Curriculum?** Arme H, E, L gegen D, siehe Abschnitt 7 | rund 40 min GPU, 3 Matches | Zufallshälfte gleich gut: Datenmenge ist nicht der Hebel, Erzeugung wird gezielter. Fehlerhälfte besser als Zufall: priorisiertes Training | GPU nach dem Transformer, Matches 01.01. |
| E2 | **Erzeugung auf den Fehlerschwerpunkt**: mehr Anteil 15-21 Figuren und klare Vorteile, Rest unverändert | keine Zusatzkosten | Mischung, die im gleichen Match besser ist | nach E1, spätestens G5-Nachfolger |
| E3 | Teacher-Student: Student lernt Label, Label+Mittel der Teacher, Label+vertauschte Teacherwerte | 25 min GPU, Labels auf GPU | nur bei Matchgewinn | erst wenn ein Teacher G4-D schlägt (Abschnitt 7) |
| E4 | Angriffsteil billiger: weniger Zeilen (Nr. 18, 26), gleiche Figuren einmal zählen | 30 min GPU | Prüffehler gleich und Tempo mindestens +5 %, dann Match | 01.01. |
| E5 | Policy (P0/P1/P2), taktische Zusatzstellungen | 2-3 h GPU | POLICY-PLAN.md | nach Teacher XL |
| E6 | WDL | - | gesperrt, bis die Prüfung vollständig ist | - |
| E7 | Adaptives Suchbudget beim Erzeugen: auffällige Zeilen mit 20.000 Knoten nachsuchen | rund +2/3 Rechenzeit bei 10 % der Zeilen | Obergrenze klein (d), deshalb hinten; das gilt auch für die t-Zeilen (Arm E) | zurückgestellt |

## 5. Lernkreislauf: was fehlt noch
Vorhanden: Erzeugen -> Filtern -> Prüfen -> vier Mischungen -> Auswahl -> frische Bestätigung -> langes Match -> extern, jeweils fortsetzbar.
Fehlt: (1) ein Programm, das diese Schritte ohne Handgriff verbindet, (2) Teacher-Wechsel mit Rückfall: neues Netz erzeugt nur Daten, wenn 5+0,05 und 20+0,2 klar über 0 liegen, sonst bleibt das alte, (3) Kostenbuch je Versuch (Tabelle 2 automatisch), (4) Versuchsauswahl nach erwartetem Elo je Stunde mit Zählung aller Versuche. Bau nach der ersten G4-Entscheidung; Champion und main ändern sich nie automatisch.

## 6. Stockfish: ehrlicher Abstand
Externe Startschätzung 3536 [3520; 3553]. Der Abstand zu aktuellen Spitzenengines beträgt noch Hunderte Elo und wird hier nicht mit einer Zahl versehen, bis er unter gleichen Bedingungen gemessen ist. Dieser Weg dauert viele Generationen; der Kreislauf muss deshalb billig und wiederholbar sein.

## 7. Die schwersten 5 % und das Curriculum (31.12. 13:35)
**Gemessen** (eff/hard.py, eff/rules.py, eff/placebo.py; nie trainierte Stellungen)
- Es sind bei jedem Netz **dieselben** Stellungen: Die schlechtesten 5 % von G3 tragen auch bei G4-A 53 % und bei G4-D 52 % des Fehlers.
- Überwiegend Taktik: Nach 300 Knoten ist ihr Fehler von 39,5 auf 22,3 gesunken, nach 3.000 auf 7,7. Häufiger als sonst: 15-21 Figuren (56 % gegen 31 %), Bewertung über 300 (58 / 28 %), bester Zug gibt Schach (18 / 8 %), ungedeckte Figur hängt (9 / 1 %). Bei 8 % (sonst 1 %) weicht das Label selbst um mehr als 0,1 ab.
- Von G3 zu G4-D sank ihr Fehler um 11 %, bei den übrigen um 6 %. Sie sind also zäh, aber nicht völlig unlernbar.
- **Placebo:** Zwei gleich gute Teacher zeigen in den nach Fehler gewählten Stellungen denselben scheinbaren Fortschritt (+0,28) wie echtes Training (+0,24). Ein Ranking von Auswahlregeln anhand solcher Zahlen ist deshalb wertlos. Nur ein Training mit Match entscheidet.
- **Die Teacher sind noch keine Lehrer:** Auf 20.000 Zeilen G4-D 3,99, G4-A 4,06, bester Teacher 4,57, Mittel von sechs 4,24. Nach 12.000 Schritten sind sie schlechter als der Schüler. Mischung aus 65 % G4-D und 35 % Teacher-Mittel: 3,88 (2,7 % besser). Destillation lohnt erst, wenn ein Teacher G4-D klar schlägt.
**Versuch E1** (curriculum.py, Auftrag 702, nach Graph und Transformer): gleiche Zeilen, gleicher Start, gleiche 9.700 Schritte, nur die Ziehung anders.
| Arm | Ziehung | Frage |
|---|---|---|
| D (vorhanden) | alle Zeilen gleich | Kontrolle |
| H | zufällige Hälfte der Zeilen | Wie viel ist redundant? |
| E | 60 % gleich, 40 % aus den 10 % größten Fehlern | schlichte Fehlerjagd, Erwartung: schadet durch Ausreißer |
| L | 60 % gleich, 40 % Curriculum | siehe unten |
Curriculum: Gewicht = Fehler des Schülers, den die Teacher nicht machen (behebbar), gedeckelt; Label beiseite, wenn Schüler und Teacher einig sind und das Label weit abweicht; jede Gruppe aus Figurenzahl und Bewertung behält ihren natürlichen Anteil; höchstens drei zusätzliche Ziehungen je Zeile. Schutz vor Vergessen: 60 % normale Stellungen und getrennte Prüffehler je Datenquelle.
Grenze: Die Referenz-Teacher haben einen Teil der Zeilen selbst gesehen und sind schwächer als der Schüler; das Gewicht ist deshalb nur eine grobe Schätzung.
Entscheidung: je 800 Partien direkt gegen G4-D (+-13, drei Vergleiche). Nur ein Arm über 0 bekommt 2.000 frische Partien. Verschlechtert sich der Prüffehler gewöhnlicher Quellen um mehr als 1 %, gilt der Arm als Vergessen, auch bei positivem Match wird das berichtet. **Dynamisch** (Gewichte während des Trainings neu berechnen) erst, wenn L die feste Kontrolle schlägt.

## 8. Selfplay Turbo 60 (31.12. 14:00)
**Ausgangslage:** Der Generator läuft seit dem 30.12. mit weichem Limit 3.000 (die Iteration wird beendet), das sind im Mittel rund 5.700 Knoten je Suche. 10.000 Knoten benutzte Ram für die vollständigen Partien, nicht unsere Nachtproduktion.
**Stufe 1, Pilot** (eff/turbo.py; Netz G4-D, Nachtmischung, ein Faden auf Kern 0 neben laufenden Zeitpartien, 66-88 s CPU je Variante; Label-Fehler gegen eigene 40.000-Knoten-Suche, quadratisch x 1000, 600 Zeilen)
| Variante | Knoten je Suche | Zeilen je CPU-Stunde | gegen heute | Label-Fehler [95 %] | Remis* |
|---|---|---|---|---|---|
| hart 10.000 | 11.150 | 167 Tsd. | 0,54 | 0,90 [0,72; 1,13] | 59 % |
| hart 7.500 | 8.431 | 215 Tsd. | 0,69 | 0,89 [0,68; 1,12] | 44 % |
| hart 6.250 | 6.997 | 267 Tsd. | 0,86 | 1,35 [0,83; 1,98] | 37 % |
| hart 5.000 | 5.626 | 330 Tsd. | 1,07 | 1,17 [0,90; 1,52] | 29 % |
| **weich 3.000 (heute)** | 5.716 | 309 Tsd. | 1,00 | 1,16 [0,83; 1,59] | 49 % |
| weich 2.000 | 3.880 | 467 Tsd. | 1,51 | 1,67 [1,04; 2,52] | 36 % |
| adaptiv 1.500 x 3, Schwelle 0,10 | 4.047 | 467 Tsd. | 1,51 | 1,40 [1,15; 1,67] | 40 % |
| **adaptiv 1.000 x 4, Schwelle 0,08** | 3.286 | 586 Tsd. | **1,89** | 1,59 [1,25; 1,97] | 35 % |
| **weich 1.500** | 2.894 | 632 Tsd. | **2,04** | 1,65 [1,25; 2,15] | 37 % |
| weich 1.000 | 1.908 | 981 Tsd. | 3,17 | 2,39 [1,72; 3,17] | 35 % |
*Nur 28 bis 145 gewertete Partien je Variante: Remisquote und Partielänge sind zu ungenau für einen Schluss. Zeilen je Partie 41-51, Figuren im Mittel 18,3-20,1.
- Die Knotenzahlen enthalten auch die Suchen für Stellungen aus dem Suchbaum.
- +60 % Menge ist erreichbar. Der Preis ist mehr Label-Rauschen (+0,4 bis +0,5 bei einem Netzfehler von rund 4,0). Ob das Elo kostet oder bringt, sagt dieser Pilot nicht.
- **Adaptiv ist im Pilot nicht klar besser als schlicht weich 1.500** (gleiche Menge, gleicher Fehler innerhalb der Messgenauigkeit).
**Stufe 2, heute Nacht** (night_turbo.py, Auftrag 910): weich 3.000 / weich 1.500 / adaptiv 1.000 x 4 wechseln sich alle 30 Minuten ab, gleiche Fäden, also gleiche CPU-Zeit. Getrennte Ordner data5/<Name>, alle Zeilen bleiben nach den üblichen Prüfungen für G5 nutzbar. Lehrer G4-D (Bedingung 5+0,05 und 20+0,2 erfüllt), Generator bt_gen15 (ohne Schalter bitgleich zu bt_gen14).
**Stufe 3, 01.01.:** Netze mit gleichem Start und gleichen Schritten: Kontrolle, jede schnelle Variante mit gleicher Zeilenzahl und mit gleicher CPU-Zeit. **Hauptvergleich vorab festgelegt: gleiche CPU-Zeit, direkt gegen die Kontrolle, 800 Partien (+-13)**; nur ein Netz über 0 bekommt 2.000 frische Partien. Kleine Unterschiede unter rund 10 Elo kann das nicht auflösen. Partieverlauf (Länge, Remis, Ergebnisse, Verteilung der Figuren und Bewertungen) aus allen Nachtpartien.
**Umstellung erst**, wenn eine schnelle Variante bei gleicher CPU-Zeit bestätigt nicht schwächer ist.

## 9. Warum das weiche Limit 3.000 rund 5.200 Knoten kostet, und das Hybridlimit (31.12. 14:30)
**Messung** (eff/iters.py, Messversion bt_genstat, 17.292 Suchen aus Partien, G4-D): Mittel 5.205, Median 4.409, 90 % unter 8.061, Maximum 24.000 Knoten. Die früher genannten 5.700 enthielten die Suchen für Stellungen aus dem Suchbaum.
| Ursache | Befund |
|---|---|
| Iterative Tiefensuche | Das weiche Limit wird nur zwischen Tiefen geprüft. Vor der letzten Tiefe 1.942 Knoten, die letzte Tiefe kostet 3.263; Wachstum je Tiefe Median 1,84, bei 10 % über 3,6 |
| Verfehlte Suchfenster | 47,6 % aller Knoten in solchen Fenstern; 63 % der letzten Tiefen betroffen. Nicht vollständig verloren, sie füllen die Suchtabelle |
| Zugwechsel / Bewertungssprung | Wechsel in der letzten Tiefe: 23,6 % der Überschreitung; Sprung über 0,03: 10 % der Suchen, 16,8 % der Überschreitung (überlappend) |
| Prüfung des Limits | hart bei jedem Knoten, greift bei 0,16 % der Suchen; ein Vergleich je Knoten, Kosten nicht einzeln gemessen |
| Wiederverwendung | gleiche Tiefe mit Tabellen der Partie 1.239 Knoten, mit leeren Tabellen 4.238 |

**Nachrechnung an denselben Suchen** (eff/iters-result.txt): alle Regeln bis hinab zu weich 1.000 haben denselben Label-Fehler. Das ist zu günstig, weil die Tabellen noch von den teuren Suchen gefüllt sind; echte Partien zeigen höheren Fehler. Entschieden wird deshalb nur nach echten Partien.

**Umsetzung** (bt_gen16, ohne Schalter bitgleich zu bt_gen15): GEN_CAP bricht eine laufende Tiefe ab, das letzte vollständige Ergebnis gilt. GEN_GUARD: ist die Bewertung eingebrochen oder ein neuer bester Zug unbestätigt, gilt CAP x GUARD. Dazu GEN_ASP (Fensterbreite) und GEN_HASH.

**Pilot 2, echte Partien** (eff/turbo2.py, je rund 100 s CPU, 1.500 geprüfte Zeilen)
| Variante | Zeilen je CPU-Stunde | gegen heute | Label-Fehler [95 %] |
|---|---|---|---|
| weich 3.000 (heute) | 314 Tsd. | 1,00 | 1,34 [1,14; 1,58] |
| **weich 2.000, hart 4.000, Schutz bis 8.000** | 504 Tsd. | **1,60** | **1,35 [1,10; 1,72]** |
| weich 1.500, Fenster 26 | 609 Tsd. | 1,94 | 1,65 [1,40; 1,91] |
| weich 1.500, Fenster 45 | 615 Tsd. | 1,96 | 1,84 [1,53; 2,22] |
| weich 1.500, Tabelle 2 MB | 623 Tsd. | 1,98 | 1,55 [1,32; 1,79] |
| weich 1.500 | 634 Tsd. | 2,02 | 1,89 [1,50; 2,33] |
| weich 1.500, hart 3.000, Schutz bis 6.000 | 675 Tsd. | 2,15 | 1,78 [1,53; 2,03] |
| weich 1.500, hart 3.000, kein Schutz | 717 Tsd. | 2,28 | 2,08 [1,72; 2,49], grobe Fehler am häufigsten |
- Breitere Fenster bringen kein Tempo: weniger Knoten je Suche, aber auch weniger Knoten je Sekunde. Verworfen.
- Tabelle 2 MB statt 8 MB: hier kein erkennbarer Verlust und kein Tempogewinn; wichtig für Server mit wenig Cache je Faden (SKALIERUNG-EPYC.md).

**Bestätigung mit neuen Partien** (eff/turbo3.py, neuer Startwert, rund 210 s CPU, 3.000 geprüfte Zeilen)
| Variante | Zeilen je CPU-Stunde | gegen heute | Label-Fehler [95 %] |
|---|---|---|---|
| weich 3.000 (heute) | 323 Tsd. | 1,00 | 1,16 [1,03; 1,31] |
| **weich 2.000, hart 4.000, Schutz** | 514 Tsd. | **1,59** | 1,38 [1,16; 1,63] |
| adaptiv 1.000 x 4 | 569 Tsd. | 1,76 | 1,57 [1,33; 1,88] |
| weich 1.500, hart 3.000, Schutz | 675 Tsd. | 2,09 | 1,77 [1,51; 2,08] |
- Der gleiche Fehler aus Pilot 2 (1,35 gegen 1,34) hat sich nicht wiederholt: wahrscheinlich etwas höher. Mehr Menge kostet in dieser Reihe durchgehend Genauigkeit; ein Gratisgewinn ist nicht zu sehen.
- check_gen und check_moves für beide Hybridvarianten ausgeführt (Ergebnis in MARATHON_STATE.md).
**Heute Nacht zwei Varianten:** weich 3.000 (regulär, data5) und weich 2.000/hart 4.000/Schutz (turbo60-gesperrt), je halbe Zeit. Gründe: Turbo-Daten sind bis zur Bestätigung durch Matches gesperrt, und die reguläre Produktion soll nicht auf ein Drittel fallen. Ersetzt den Drei-Varianten-Plan aus Abschnitt 8; +100 % (weich 1.500/hart 3.000) wird erst danach oder auf dem Server geprüft.
