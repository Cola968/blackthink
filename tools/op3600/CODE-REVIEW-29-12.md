# Codepruefung 29.12. (nur gelesen, nichts geaendert, Gewinne sind Schaetzungen)
Quelle: bt-m36/src. Jede Aenderung einzeln testen: Tempo = gleiche Knotenzahl, ab +3 % uebernehmen; Suche = Partien.
| # | Stelle | Befund | Vorschlag | Art |
|---|---|---|---|---|
| 1 | search.cpp qsearch, `ss->threats = 0` im Schach | Verlaufstabelle wird mit "nichts bedroht" gelesen, search() schreibt sie mit echten Bedrohungen -> falsches Fach beim Sortieren der Schachabwehren | Bedrohungen dort berechnen | Fehler |
| 2 | is_repetition | erkennt nur schon eingetretene Wiederholungen, keine, die mit dem naechsten Zug erzwingbar ist | eigene Erkennung ueber Zugschluessel | fehlt |
| 3 | search(): threats_by vor der Hash-Rueckgabe | wird auch an Knoten berechnet, die sofort zurueckkehren | erst danach, oder nur wenn die Verlaufstabelle aktualisiert wird | Tempo |
| 4 | qsearch: has_legal_move bei jedem Stand-Pat | Pattpruefung fast immer ueberfluessig | nur ohne Figuren ausser Bauern (kleine Verhaltensaenderung) | Tempo |
| 5 | ProbCut: see_ge doppelt | MovePicker hat dieselbe Schwelle schon geprueft, nur der Hashzug nicht | nur fuer den Hashzug | Tempo |
| 6 | MovePicker::score_quiets, update_cont | Killer 16000, Schach 12000, Bedrohungen 18000/13000/9000, Gewichte W[] und Opfergewicht 32 fest, nie abgestimmt | als Parameter, eigene SPSA-Runde | Abstimmung |
| 7 | MovePicker see-Schwelle 0 | gute Schlagzuege unabhaengig von ihrer Verlaufswertung | Schwelle nach Verlaufswertung | Suche |
| 8 | cont_ | unterscheidet nicht, ob der vorige Zug ein Schlagzug war oder Schach gab | getrennte Tabellen | Suche |
| 9 | qsearch | keine stillen Schachgebote | auf der ersten Stufe pruefen | Suche |
| 10 | Evaluator::compute | Zwischenstaende werden Zug um Zug berechnet und gespeichert | zwei Zuege in einem Durchlauf, wenn der Zwischenstand nicht gebraucht wird | Tempo |
| 11 | HindDown aus | +9,0 +/- 16,7 nach 500 Partien, unter der Regelgrenze | mit groesserem Umfang neu ansetzen | Suche |
| 12 | SeNeg, AlphaDec | geplante Abschalttests nicht gespielt | nachholen | Suche |

## Vertiefung: groessere Hebel (Auswertung der 3.000 Partien des Abschlussmatches, ana_final.py)
Gemessen: Tiefe in den ersten zehn eigenen Zuegen 19,6 gegen 13,3 (Referenz) bei gleichem Tempo (1.001 gegen 1.015 Tausend Knoten/s). Ploetzliche Einbrueche der eigenen
Bewertung je 1.000 Zuege: 3,3 gegen 14,0. Restzeit am Partieende im Mittel (Median) 2,95 s von 10 s Grundzeit, viele Partien endeten durch Entscheidung vorzeitig.
Folgerung: Der Suchumbau brachte rund sechs Halbzuege mehr Tiefe; das ist einmalig und nicht noch einmal in dieser Groesse zu erwarten.

Hebel nach erwartetem Gewinn (Schaetzungen):
1. **Alte Daten ersetzen.** Laengeres Training (e30 +3,8; g3long -1,5) und groesseres Netz (H1024 -11,7, mit alten Daten) brachten nichts, frische Daten jedes Mal etwas. Indiz, kein
   Beweis: Die rund 125 Mio. alten Stellungen bremsen (ft2 und g3 enthielten davon nur noch einen kleinen Teil, zugleich aber weitere Aenderungen). Test: gleiches Rezept mit und
   ohne alte Daten, 20-40 min GPU und ein Match. Danach 100 Mio. und mehr neue Stellungen.
2. **Groesseres Netz mit neuen Daten** (H1024), erst nach 1.
3. **Drohungen als Netzeingabe** (welche Figur greift welche an): groesster Umbau, Risiko Tempo, mehrere Tage.
4. **Knotenzahl je Stellung**: 2.500 gegen 5.000 bei gleicher Rechenzeit (Label-Fehler 2.946 gegen 2.427, dafuer etwa doppelte Menge).
5. **Zeiteinteilung** neu abstimmen, Restzeit nutzen; Match ohne vorzeitige Partieentscheidung.
