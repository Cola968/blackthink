# Fehleranalyse der jüngsten Niederlagen (Auftrag vom 30.12., 20:45)
Regeln festgelegt am 30.12. rund 20:55, vor den Ergebnissen. Nur eigene Suchen; Bewertungen fremder Engines werden nicht gelesen. Die frühere Diagnose (diag.py) nutzte Stockfish 17 als Schiedsrichter und zählt hier nicht als Beleg.

**Material:** 1.200 Partien thr12 gegen sechs fremde Engines (30.12.), 327 verloren; dazu gleich viele nicht verlorene als Vergleich. Eröffnungen fest geteilt: `dev` (Ursachensuche, 137 Niederlagen) und `test` (190 Niederlagen, ungelesen, bis eine Gegenmaßnahme feststeht). Diese Stellungen gehen nie in ein Training.
**Stufe 1** (läuft, 2 Prozesse auf Kern 0, bis 21:56): jede Stellung, 100.000 Knoten, Verlauf der Bewertung.
**Stufe 2** (31.12. ab 09:20, 14 Prozesse, geschätzt 15-20 Minuten, parked/000-loss37-s2.json): je Niederlage die zwei Züge mit dem größten Abfall plus Kontrollzüge: 25.000 bis 3,2 Mio. Knoten, weniger Reduktion, weniger Aussortieren, wirkungslose Änderung (Placebo) und drei tiefe Vergleichssuchen (thr12 normal, thr12 mit weniger Reduktion, G3).

| Klasse | Zuordnung |
|---|---|
| unklar | die drei tiefen Suchen sind sich über den Zug nicht einig (gespielter Zug nicht in allen dreien um mindestens 0,05 Erwartungspunkte schlechter) |
| nicht wiederholbar | Fehler bestätigt, aber die normale Suche findet bei Partieknoten jetzt einen guten Zug |
| zu starke Reduktion | nur mit weniger Reduktion gefunden, nicht mit Placebo |
| Suchfehler (Aussortieren) | nur mit weniger Aussortieren gefunden, nicht mit Placebo |
| Horizont | erst mit 4- bis 32-facher Knotenzahl gefunden |
| Bewertungsfehler | alle Knotenzahlen spielen den Zug und die Bewertung fällt danach über mehrere Züge ohne einzelnen bestätigten Fehler; oder tiefe und flache Suche spielen gleich, liegen aber weit auseinander |
| Verwertung | mindestens vier eigene Züge in Folge deutlich im Vorteil und trotzdem nicht gewonnen (auch Remis) |

Die Quoten von Reduktion und Aussortieren zählen nur im Vergleich mit Placebo und mit den Kontrollzügen. Ein Grenzfall der Methode: Glaubt das Netz auch tief an eine falsche Bewertung, sehen es alle eigenen Suchen gleich falsch. Der spätere Partieverlauf ist dafür der einzige unabhängige Hinweis.
**Rangfolge:** Häufigkeit x verlorene Erwartungspunkte je Partie x Anteil, der sich in der Gegenprobe beheben lässt, geteilt durch Aufwand.
**Gegenmaßnahmen:** je Klasse höchstens eine auf einmal; erst feste Knotenzahl auf `test`, dann SPRT gegen die unveränderte Engine, dann 20+0,2. Annahme nur durch Partien.

## Unsicherheitskopf in den Reduktionen
**Fund (30.12. 20:48):** Kommt die Bewertung aus der Hashtabelle, setzte die Suche den Medianwert 49 ein. Nur 22,8 % der Knoten ab Tiefe 2 hatten einen eigenen Wert. Neuer Schalter `UncDepth` (Standard 0): ab dieser Tiefe wird der Kopf auch bei Tabellentreffern gefragt. Mit `UncDepth=4`: 57,3 %, mittlere Unsicherheit 59,6 statt 52,3. Ausgeschaltet gleiche Knotenzahl (229.695), alte Einstellung ebenfalls (211.174).
**Test:** 0106136, `UncLmr=6 UncDepth=4` gegen aus, G3-Netz, 5+0,05, SPRT 0..5, höchstens 2.000 Partien, heute Abend. Der alte Test 010616 ist durch ihn ersetzt.
**Falls positiv:** Gegenprobe mit gleich viel weniger Reduktion ohne Kopf (LmrBase 773 -> 709), damit nicht nur die mittlere Änderung wirkt; danach Kopf für thr12 (die Engine kann ihn bisher nur ohne Angriffseingaben) und 20+0,2.
**Falls negativ:** Kopf nur in den Aussortiergrenzen (UncMrg, 010615), sonst beenden.

**Ergebnis 0106136 (30.12. 21:14):** -17,2 ± 11,2, 1.052 Partien, SPRT abgelehnt. Regel "falls negativ" greift: nur noch UncMrg, danach ruht der Kopf, bis die Fehleranalyse zeigt, an welchen Stellen Reduktionen wirklich Punkte kosten.

## Ergebnis Stufe 2 (31.12. 09:46, nur dev-Hälfte, eigene Suchen, Programm vor den Ergebnissen geschrieben)
260 Schlüsselzüge aus 137 Niederlagen, 137 Kontrollzüge aus nicht verlorenen Partien. Protokoll: logs/000-loss37-s3.log.
| Klasse | Schlüsselzüge | Kontrollzüge | mittlerer Abfall |
|---|---|---|---|
| Bewertungsfehler | 107 (41 %) | 10 (7 %) | 0,159 |
| Zug war in Ordnung | 58 (22 %) | 117 (85 %) | 0,132 |
| unklar (tiefe Suchen uneinig) | 58 (22 %) | 9 (7 %) | 0,128 |
| nicht wiederholbar | 26 (10 %) | 0 | 0,203 |
| Horizont | 5 (2 %) | 1 | 0,194 |
| Zufall (Placebo findet es auch) | 3 | 0 | 0,179 |
| Reduktion, auch mit Aussortieren | 3 (1 %) | 0 | 0,16 |

- 37 bestätigte Zugfehler, 26 davon spielt die Engine beim zweiten Mal nicht. Bei den 11 wiederholten hilft weniger Reduktion nicht öfter als das Placebo (je 3 von 11), 8-fache Knoten in 9 von 11. Diese 11 sind zu wenige für mehr als einen Hinweis.
- **Grenzen:** Schlüsselzüge sind nach dem größten Abfall gewählt, Kontrollzüge zufällig. Der Abstand 41 zu 7 % ist deshalb nach oben verzerrt. Eigene Suchen teilen blinde Flecken.
- **Verwertung:** 25 von 61 Remispartien und 6 von 137 Niederlagen hatten vier eigene Züge in Folge einen klaren Vorteil nach eigener Bewertung. In den 25 Remispartien begann er im Mittel (Median) bei 24 Figuren und ohne Materialvorsprung, nur 4-mal im Endspiel. Es geht also um positionellen Vorteil im Mittelspiel: zu optimistisch bewertet oder nicht verwertet. Beides ist noch nicht getrennt.
**Rangfolge:** 1. Bewertung, 2. Verwertung/zu optimistische Vorteile, 3. nicht wiederholbare Fehler (Zeit und Zufall), 4. Horizont, 5. Reduktionen. An Reduktionen wird vorerst nicht gearbeitet.
