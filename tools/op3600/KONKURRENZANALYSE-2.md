# Operation 3600 - Vertiefung: Trainingsziel, Suche, Elo je Stunde (28.12.2026, 23:40)

Fuer diese Vertiefung wurden Trainer, Datengenerator und Suche von Fable 5.2 gelesen (nur Fakten und Zahlen, kein Code uebernommen). Eigene Messungen: vorhandene
PGNs und Daten, dazu wenige Sekunden Einzelkern-Laeufe neben der Nachtproduktion (Tempo der Produktion unveraendert 2,32 M/h).

## 0. Hauptfund: Das A4-Netz saettigt bei etwa 950 Centibauern
Statische Bewertung (Seite am Zug hat den Vorteil):
| Stellung | A4 a4s8-e07 (aktuell) | altes Netz AVG3 |
|---|---|---|
| Springer mehr | 628 | 692 |
| Turm mehr | 795 | 912 |
| Dame mehr | 928 | 1796 |
| Dame + Turm mehr | 897 | 2974 |
| Dame + zwei Tuerme mehr | 894 | 4353 |
| KQ-K / KR-K | 932 / 744 | 1431 / 817 |
- Mehr Material wird ab der Dame nicht mehr besser bewertet. KQ-K und KR-K: in einer einzelnen Suche (200.000 Knoten) kein Matt gefunden, im Spiel aber mattgesetzt (siehe SAETTIGUNG.md).
- Ursache: alle Trainingswerte liegen bei hoechstens 1000 (alte Daten gefiltert). Die begrenzten Schichten des A4-Netzes setzen das nicht fort, der lineare Ausgang von AVG3 schon.
- Es erhaelt sich selbst: neue Labels stammen aus der Suche mit diesem Netz. Studie (4.074 Stellungen, 200.000 Knoten): Hoechstwert 978, dazu 391 Mattwerte.
  Der Generator verwirft Mattwerte (>= 4000), die Partieentscheidung bei 1000 greift praktisch nur noch bei Mattwerten.
- Wirkung in unseren Matches: nahe null messbar. Ab +6 ueber drei Zuege wurden 3.834 von 3.844 Partien gewonnen, denn fastchess entscheidet Partien dort meist selbst.
  Ohne diese Regel ist der Schaden unbekannt; unsere Matches koennen ihn nicht zeigen.
- Das Nachttraining allein behebt das nicht. Die Nachtdaten bleiben im Bereich bis etwa 900 brauchbar.

## 1. Woher Fables +245 kommen
Turnier mit vier Netzen, 1.200 Partien, feste 100.000 Knoten, rund 31-35 Mio. Stellungen: Suchwert 100 % +117; Suchwert 80 % +92; Suchwert 50 % -128.
245 ist der Abstand zwischen dem ersten und dem letzten Wert. **Fable hat damit einen eigenen Fehler behoben, keinen Vorsprung gewonnen.** Mechanismus laut Protokoll: bei rund
350.000 Partien ist das Ergebnis je Partie ein auswendig lernbares Rauschen; die Validierung war zudem nicht nach Partien getrennt und verdeckte es.

| Punkt | Fable 5.2 | Blackthink A4 | Bewertung |
|---|---|---|---|
| Verlust | quadratischer Fehler nach Sigmoid | gleich | gleich |
| Skalierung | Sigmoid(Wert/400) | gleich | gleich |
| Ergebnisgewicht | 50 % -> 0 % | 0 % | bereits richtig; 20 % kostete uns 25 Elo, bei Fable kosteten 20 % ebenfalls 25 |
| Perspektive | Seite am Zug | gleich, am Generator geprueft | in Ordnung |
| Quantisierung | nach dem Training, Fehler 16,8 -> 1,9 cp | schon im Training beruecksichtigt, hoechstens 1 cp Abweichung | Blackthink besser |
| Schlagzuege, Schach | ausgeschlossen | gleich | gleich |
| **Wertebereich** | Partieende bei 2000, alle Werte darunter bleiben | nichts ueber 1000 | **unsere Schwaeche** |
| Lehrermischung | mehrere Generationen | Skala je Quelle gegen das Netz 0,93-1,05 | kein grober Fehler |

## 2. Suche: Kandidaten fuer schaedliches Zusammenspiel
Beleg aus vorhandenen Partien: ploetzliche Einbrueche der eigenen Bewertung (mindestens 1 Bauer von einem Zug zum naechsten, vorher unter 2) je 1.000 Zuege:
unabgestimmt 17,2, abgestimmt 6,9 (gleiches Netz, 458 Partien, +83 Elo). Die Abstimmung hat dabei vor allem Kuerzungen gelockert: QsFut 130 -> 213, HistPruneMul 3600 -> 5076,
LmrHist 9000 -> 14319. Runde 2 zieht bei den ersten beiden weiter in dieselbe Richtung (224, 5454). Das spricht dafuer, dass dort noch zu stark gekuerzt wird.

| Kandidat | Warum | Test |
|---|---|---|
| Ruhesuche: nur drei Schlagzuege | fest eingebaut, nicht abstimmbar, wirkt zusaetzlich zu Futility und SEE | Grenze aufheben |
| History mehrfach gezaehlt | derselbe Wert steuert History-Pruning, LMR, Futility-Tiefe und Futility-Rand | Anteil in der Futility aus |
| Gestapelte Tiefenabzuege | Hindsight -1, fehlender Hashzug -1, nach Alpha-Anhebung -1, negative Extension -2/-3, dazu LMR | Hindsight-Abzug aus; Extension -3 auf -2 |
| Schalter NmpCut, LmrAll | SPSA endete bei 0,68 und 0,61, also unentschieden, und wurde auf 1 gerundet | einzeln auf 0 |
| Razoring | Einzelfall Sonnet 5.5 | aus |

Fest eingebaute, nie abgestimmte Zahlen: Gewicht des Opfers beim Schlagzug (32), Killer 16000, Schachgebot 12000, Bedrohungen 18000/13000/9000, Gewichte der Continuation-History,
SEE-Schwelle 0 fuer gute Schlagzuege. Fable stimmt mehrere davon ab.

## 3. Warum andere mehr Elo je Stunde schaffen
- **Tempo.** Einzelkern, Bench Tiefe 17, Median aus drei Laeufen: klassische Bewertung 1,70 Mio., H1024 0,93, H768 0,97, H512 1,08 Mio. Knoten/s (Streuung bis 10 %).
  Das Netz macht uns um rund 43 % langsamer. Fable berichtet 3,2 -> 2,55-2,9 Mio., also 10-20 %, auf anderer, schnellerer Hardware.
- H512 waere nur rund 12 % schneller als H768. Die Kosten liegen also nicht allein in der Netzbreite, sondern auch in den Schichten dahinter und im uebrigen Code.
- **Kleines Netz bei Fable:** nicht das bessere Netz, sondern mehr Suche je Sekunde bei brauchbarer Bewertung. Koenigs-Buckets gaben Kapazitaet fast ohne Rechenzeit.
- **Arbeitsweise:** frueh spielbar, jede Entscheidung per Match, bei Saettigung sofort Wechsel zur naechsten Baustelle. Ein Teil der hohen Gewinne sind behobene eigene Fehler.

## 4. Hypothesen nach erwartetem Gewinn je Rechenstunde (Schaetzungen)
| # | Massnahme | Elo | Rechenzeit | Test und Abbruch |
|---|---|---|---|---|
| 1 | Netztempo: Profil, gemeinsamer Netzspeicher, Vorwaertsrechnung | +5 bis +15 | unter 10 min | gleiche Knotenzahl Pflicht; unter +3 % verwerfen |
| 2 | Saettigung beheben: oberhalb von rund 600 Materialanteil in der Engine | 0 bis +5 in unseren Matches, ohne Partieabbruch unklar | rund 30 min | erst Matt in KQ-K/KR-K und steigende Bewertung, dann Match **ohne** Aufgaberegel; bei Verlust verwerfen |
| 3 | Trends der Abstimmung verlaengern (QsFut, HistPruneMul, LmrHist) | -5 bis +15 | rund 20 min | ein Match gegen die Werte aus Runde 2 |
| 4 | Fuenf Abschalttests aus Abschnitt 2 | je meist 0, selten ueber +15 | je rund 9 min | 500 Partien, nur ab +15 erweitern |
| 5 | Feste Zahlen abstimmbar machen, eigene SPSA-Runde | +3 bis +15 | 1,5-2 h | morgen nur bei freier CPU, sonst nach der Kampagne |
| 6 | Netz mit vollem Wertebereich (Mattwerte und Partieergebnis nur bei grossem Vorteil) | 0 bis +10 | GPU 40 min + Match | nach Nr. 2 |
