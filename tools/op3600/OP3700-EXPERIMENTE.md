# Operation 3700: Versuchsliste (30.12.2026, 12:55)
Rang nach erwartetem Gewinn je Rechenstunde. Erwartungen sind Schätzungen, keine Messwerte. **E** = eigener Ansatz, **B** = bekanntes Prinzip, eigene Umsetzung.
Zustand: L läuft, W wartet in der Liste, G gebaut, O offen.

| Nr | Versuch | Bereich | Art | Annahme / Abbruch | Zustand |
|---|---|---|---|---|---|
| 1 | Angriffsnetz mit Breite 192 gegen G3, dann langes Training | Netz | B, eigenes Schema | Match 5+0,05 und 20+0,2, dann extern | L |
| 2 | **Bauern-König-Teilnetz mit Zwischenspeicher** (`train_pk.py`): eigenes kleines Netz, Ergebnis wird je Bauern-/Königsstellung gespeichert | Netz | E | Validierung mindestens 2 % besser als cmp-mix, sonst Ende; dann Engine | pk1 zu langsam; pk2/pk3 ohne nachweisbares Zusatzwissen, letztes Match 010614 |
| 3 | **Unsicherheits-Ausgang** (`unc_head.py`): Netz schätzt seinen eigenen Fehler; Suchgrenzen passen sich an | Netz + Suche | E | Rangkorrelation klar über der von \|Bewertung\|; dann Suchschalter mit Match | in engines/s2, SPRT 010615/010616 |
| 4 | Angriffsnetz H512 (kleinerer Unterbau, mehr Tempo) | Netz | B | Zeitmatch gegen cmp-mix und thr4 | +17,0 ± 14,2 gegen cmp-mix, nicht besser als thr4 |
| 5 | Weniger Angriffsarten (nur Drohungen / Drohungen und Figuren) | Netz | B | Zeitmatch | kein Gewinn (thr7 -8,7 ± 14,0 gegen thr4) |
| 6 | **Selbstlernende Zugkürzung** (`LmrLearn`): Tabelle merkt sich, ob gekürzte Züge der vollen Suche standhielten | Suche | E | SPRT 0..5 | W (01062) |
| 7 | Bevorstehende Wiederholung erkennen (`RepUp`) | Suche, Endspiel | B | SPRT 0..5; dazu 20+0,2 | W (01061) |
| 8 | Stille Schachgebote am Anfang der Ruhesuche (`QsChk`) | Taktik | B | SPRT 0..5 | W (01063) |
| 9 | Zugverlust nach Fensterfehler (`FhKeep`) und Tabellenfach (`QsThr`) | Suche | B | SPRT -3..2 | W (020) |
| 10 | Bedenkzeit bei Abfall gegenüber dem vorigen Zug (`TmPrev`) | Zeit | B | SPRT, dazu 60+0,6 | W (021) |
| 11 | **Schwierige Stellungen:** eigene Stellungen mit großem Abstand zwischen Netz und Suche per GPU finden, mit 20.000 Knoten neu bewerten | Daten | E | gleiche Rechenzeit gegen normale Erzeugung; Zufallsanteil bleibt, sonst Verzerrung | O, Nacht 2 |
| 12 | Gezielte Startstellungen: Freibauern auf beiden Seiten, verkeilte Bauern, Vorteil verwerten | Daten | E | Validierung je Stellungsart, dann Match | O |
| 13 | Verlustexponent 2,6 statt 2 | Training | B | nur Match (Validierung bevorzugt 2) | -9,1 ± 13,2, beendet |
| 14 | **Lehrergruppe:** Label = Suchwert gemischt mit dem Mittel mehrerer eigener Netze (Rauschen senken) | Training | E | Match | O |
| 15 | Zugreihenfolge und Suchgrenzen für das neue Netz neu abstimmen (SPSA) | Suche | B | eigenständige Bestätigung nach der Abstimmung | O, nach Netzwahl |
| 16 | Gruppentest der Kürzungen bei 20+0,2 | Suche | B | nur wenn die Reihenfolge kippt | O |
| 17 | Zwei Netze: kleines schnelles Netz bei klaren Stellungen, großes sonst | Netz + Tempo | B, eigene Auswahlregel über Nr. 3 | Zeitmatch | O |
| 18 | Gegenseitige Angriffe gleicher Figuren nur einmal zählen | Netz | B | gleiche Validierung, weniger Zeilen | O |
| 19 | Ausgangsfächer nach Bauernform statt nur Material | Netz | E | Validierung, dann Match | O |
| 20 | Endspiel: 50-Züge-Zähler und Fortschritt in der Bewertung, Zugzwang (mit Ram) | Endspiel | B | eigene Endspielstellungen ohne vorzeitige Wertung | O, Ram |
| 21 | Optimierer für die dichten Schichten (Muon) gegen AdamW | Training | B | gleiche Schritte, Validierung, dann Match | O |
| 22 | **Suchgedächtnis über die Partie:** Verlaufstabellen altern statt fest zu bleiben, getrennt nach Stellungsart | Suche | E | SPRT | O |
| 23 | Entwicklungstestsuite: Taktik, Endspiel, Gewinnverwertung aus neuen eigenen Partien | Prüfung | B | dient der Diagnose, nicht der Annahme | O |
| 26 | Angriffe nur, wo sie helfen: keine Angriffszeilen im späten Endspiel (weniger Zeit, gleiche Güte) | Netz + Tempo | E | gleiche Validierung, mehr Tempo, Match | O |
| 25 | **Angriffsnetz von G3 aus starten** (thr11, thr12; Kontrolle g3cont) | Training | B | Match gegen G3 bei 5+0,05, dann 20+0,2 | thr11 -11,7 ± 13,8 gegen G3; thr12 im Match |
| 24 | Kürzungsformel als winziges Netz statt fester Formel, gelernt aus eigenen Suchprotokollen | Suche | E | nur wenn Nr. 6 etwas bringt | O |

## Schwächen in verlorenen Partien (loss_types.py, 6.498 eigene Züge, Verlust je Zug in Hundertstelbauern nach Stockfish 17, nur Diagnose)
- Alle Züge: 6,6 in verlorenen Partien gegen 3,0 in den übrigen.
- Freibauern auf beiden Seiten 10,4 [7,8, 13,5] gegen 4,4; zwei bis drei verkeilte Bauernpaare 7,9 gegen 4,0; Könige auf verschiedenen Flügeln 8,2 gegen 3,5; eigener Materialvorteil 8,4 gegen 4,1.
- 69 % der verlorenen Punkte entstehen in Eröffnung und frühem Mittelspiel, 25 % im Mittelspiel, 6 % danach. Damen auf beiden Seiten: 87 %.
- Vergleich innerhalb verlorener Partien ist vorsichtig zu lesen (viele Gruppen, Auswahl nach Ergebnis). Die Stellungen selbst werden nicht zum Training benutzt.
## Recherche
- Bauernpaare auf gleicher oder benachbarter Linie sind in führenden Engines eine eigene Eingabegruppe; Bandbreite des Speichers gilt dort als Engpass von Angriffseingaben (deckt sich mit unserer Messung); Verlustexponent 2,6 wird als gut beschrieben. Quelle: Dokumentation nnue-pytorch. Ohne Elo-Zahlen. Kein fremder Quelltext übernommen.
## Zweige
- claude/operation-3600-campaign: Hauptlinie der Kampagne, Netz, Werkzeuge. claude/op3700-search: Suchversuche (engines/s1), alles standardmäßig aus. Weitere Zweige (Bauernnetz-Engine) erst, wenn der erste Test sie rechtfertigt.
## Absicherung
- s1 mit ausgeschalteten Schaltern: gleiche Knotenzahl wie n13 (210.416). RepUp gegen vollständiges Durchprobieren aller Züge: 3,14 Mio. Knoten, 123.578 Treffer, 0 Abweichungen.
- Eigene Übersetzungen laufen ab jetzt nur auf Kern 0, damit Zeitmatches möglichst ungestört bleiben; bis 12:52 liefen einige ungebunden (beide Seiten gleich betroffen).
## Rechenplan 30.12.
CPU: thr3 20+0,2 -> thr4 gegen G3 -> thr5 -> Suchtests 6-8 -> Daten und externe Piloten -> 9, 10; nachts Erzeugung. GPU: thr9 -> Nr. 2, 3, 13 -> Nr. 5 -> langes Training. Reihenfolge der G3-Vergleiche unverändert.

## Nachtrag 30.12. 17:55
| Nr. | Versuch | Zweck |
|---|---|---|
| thr16 | thr14 (Breite 96) + Nachtraining auf pack-g3, Match 0106133 | schmaleres Netz mit demselben Rezept wie thr12 |
| thr17 | thr12, 19.400 weitere Schritte auf pack-g3 (lr 0,00015), Match 0106134 | bringt längeres Nachtraining noch etwas |
| thr18 | thr12 mit reg 0,0016, Match 0106135 | schneller bei gleichem Fehler? |
| thr19 / thr20 | Angriffsnetz von Grund auf, 140.000 Schritte, danach Nachtraining | hängt thr12 an der G3-Anlage fest? |
Alle Folge-Matches gegen G3 mit 800 Partien sind Auswahlspiele: Wer hier vorn liegt, ist nach oben verzerrt und braucht eine frische Bestätigung.

## Abgleich mit der ChatGPT-Analyse fremder Engines (30.12., 21:40; Elo-Zahlen dort nicht von mir nachgeprüft)
| Vorschlag | Stand bei uns | Entscheidung |
|---|---|---|
| Stellungen aus der Suche | fehlte (Roadmap D2) | heute Nacht als eigener Satz, Test Arm E |
| Bauernpaare als Eingaben des Hauptnetzes | getrenntes Bauernnetz gemessen, zu langsam | für G5 vorgesehen: Tempo vor Training messen |
| Zugbasierte Aktualisierung der Angriffe | schon schrittweise, aber über Maskenvergleich | Tempotest, Knotenzahl muss gleich bleiben |
| Quantisierung und Export prüfen | jedes Netz gegen PyTorch, 400 Stellungen, höchstens 1,0 Abweichung | erledigt, bleibt Pflicht |
| Streaming beim Training | 167 Mio. Zeilen passen in den Grafikspeicher | erst ab rund 300 Mio. nötig |
| Abstand zur letzten kritischen Stellung in der Reduktion | fehlt | nach der Fehleranalyse, falls Reduktionen Punkte kosten |
| Leela-Labels | getrennter Versuch, Matches 012 eingereiht | bleibt getrennt |
| Analyse-App | - | nach der Kampagne |

## Neue Reihenfolge nach der Fehleranalyse (31.12. 09:56, Auftrag des Besitzers; ersetzt den Rang oben)
Keine neuen Themen. Erwartungen sind Schätzungen.
| Rang | Versuch (alte Nr.) | Grund | Vorversuch, billig | Zustand |
|---|---|---|---|---|
| 1 | G4-Datenmischungen A-D (11, 12) | Bewertungsfehler 41 % | 800 Partien je Netz | läuft |
| 2 | Teacher XL, acht Bauarten | Bewertung | Prüffehler auf frischen Zeilen | läuft, zwei auf Kaggle |
| 3 | Lehrergruppe: Mittel mehrerer Netze (14) | Bewertung, fast kostenlos | Prüffehler des Mittels | mit Rang 2 |
| 4 | **Vorteilsstellungen** (12): eigene Selfplay-Stellungen, klarer Vorteil bei 20+ Figuren ohne Materialvorsprung, voll ausgespielt | 25 von 61 Remis | erst messen: erreicht die Bewertung dort den wirklichen Punkteschnitt? | als Nächstes |
| 5 | Schwierige Stellungen tiefer bewerten (11), dazu Suchstellungen mit 20.000 Knoten | Bewertung, Labelqualität | grobe Fehler je Rechenstunde | wartet auf CPU |
| 6 | Partieergebnisse im Training | blinde Flecken | - | gesperrt bis zur Prüfung |
| 7 | Bauernpaare als Eingaben des Hauptnetzes (2, neue Form) | Bewertung | zuerst Tempo | G5 |
| 8 | Schnellere Angriffsberechnung (26, 18, zugbasiert) | thr12 hat nur 0,83 des Tempos | Tempo bei gleicher Knotenzahl | G5 |
| 9 | Ausgangsfächer nach Bauernform (19) | Bewertung | Prüffehler | nach 7 |
| 10 | Optimierer Muon (21) | Training | gleiche Schritte, Prüffehler | freie GPU |
| 11 | Endspiel, 50-Züge-Zähler (20) | nur 4 der 25 Vorteilspartien im Endspiel | - | Ram, klein |
| 12 | Bedenkzeit bei Abfall (10) | nicht wiederholbare Fehler 10 % | SPRT | wartet |
| 13 | Feinabstimmung SPSA (15) | erst mit festem Netz | - | nach Netzwahl |
| 14 | Testsuite (23) | Diagnose | - | wartet |
| 15 | Stille Schachgebote (8), Zugverlust (9), Zwei Netze (17) | kein Hinweis aus der Analyse | SPRT | hinten |
| 16 | LmrLearn (6), Kürzungen 20+0,2 (16), Suchgedächtnis (22), Kürzungsnetz (24), UncMrg (3) | Reduktion rund 1 % | - | ruht |
Erledigt oder verworfen: 1/25 (thr12 ist Kandidat), 4, 5, 7, 13, UncLmr, getrenntes Bauernnetz.
**Annahmeregel für alle:** Vorversuch sortiert nur aus. Danach Auswahlmatch, dann eine frische Bestätigung mit neuem Seed und unbenutzten Eröffnungen (nur sie zählt), dann 20+0,2, dann extern. Alle geprüften Versuche werden gezählt und genannt, auch die Verlierer. Feste Knotenzahl entscheidet nie über Änderungen, die Tempo kosten oder bringen.

## Abgleich mit der Recherche des Eigentümers (31.12. 15:45; Zahlen fremder Projekte ungeprüft übernommen, nur als Anregung)
**Netzprüfung G4-D (eff/netcheck.py, 24.000 Stellungen):** Hauptgewichte an der Grenze 0,005 %, erste dichte Schicht 0 %, Angriffsgewichte 0,7 % (benutzte Zeilen). Grenzen und Rundung gelten schon im Training, der Export schneidet nichts zusätzlich ab. Akkumulator real -2.446 bis 1.438, vorsichtige Obergrenze 24.271 von 32.767: kein Überlauf. Keine toten oder konstanten Neuronen (22 von 384 in unter 5 % der Stellungen aktiv). In den kleinen Schichten 11 von 256 fast immer aus. Warmstart: thr11 praktisch gleich, kein Verlust.
| Vorschlag | Stand | Entscheidung |
|---|---|---|
| Quantisierung, Überlauf, tote Neuronen | geprüft | erledigt, kein Fehler |
| Einheitliche Tiefe beim Weglassen von Zügen | neu: `PruneRed` (n14, aus = gleiche Knotenfolge wie n13) | Match 0006, SPRT 0..5, höchstens 2.000 Partien, heute Abend |
| Suche auf das neue Netz abstimmen (SPSA) | lag auf Rang 13 | **hoch auf Rang 2**: Suchwerte stammen aus der Zeit vor den Angriffsnetzen; nach der G4-Entscheidung |
| Bauernpaare im Hauptnetz | für G5 geplant | bleibt, zuerst Tempo messen |
| 16 statt 8 Königsfächer | neu | nach Bauernpaaren, Start aus G4 durch Kopieren der Fächer |
| Ausgabefächer nach Damen | verwandt mit Nr. 9 | zusammen mit Nr. 9 |
| Policy nur an der Wurzel | POLICY-PLAN | bleibt Folgeversuch, wegen des kleinen Aufwands bevorzugte Form |
| Suchbaumstellungen beimischen | schon in der Produktion (GEN_TREE 12) | läuft |
| Kritische Zugfolgen, verschiedene Netze gegeneinander | geplant | G5-Daten |
| Partieergebnisse gewichten | gesperrt | bis zur Prüfung |
| SEE als Netzeingabe | neu, Angriffe enthalten einen Teil davon | hinten |
