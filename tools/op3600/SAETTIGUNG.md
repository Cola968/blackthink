# Bewertungssaettigung: Ursache, Loesungen, Pruefung (28.12.2026, 23:50)

## P0 Ursache (belegt)
- Kein Kappen, sondern Verwerfen: `selfplay_main.cpp` (alter Generator) speichert eine Stellung nur bei |Wert| <= 1000 (`r.score >= -1000 && r.score <= 1000`). Dieselbe Grenze
  steht in den alten Export- und Nachbewertungswerkzeugen (`nnue_data.py --max-cp 1000`, `n6_*`).
- Gegenprobe: in t00 und t10 (je 4 Mio. Saetze) stehen bei 990..1000 je Wert rund 1.100-1.300 Saetze, keine Haeufung bei 1000, darueber nichts.
- Speicherformat (int16), Zieltransformation (Sigmoid(Wert/400)) und Trainer begrenzen nichts.
- Der neue Nachtgenerator nimmt Werte bis 4000 an. Sein Netz liefert aber keine: Hoechstwerte je Datei 957-999. Mattwerte (>= 4000) verwirft er.
- Vorhandene Werte sind echt und bleiben gueltig. Verworfene Stellungen und ihre Werte sind weg: je Partie wurden nur Nummer, Ergebnis, Satzzahl und Endgrund gespeichert, keine Zuege.
  Neue Bewertung ist noetig, aber nur fuer den fehlenden Bereich.
- AVG3 wurde ebenfalls nur mit |Wert| <= 1000 trainiert. Sein Ausgang ist linear in den Merkmalen, zusaetzliches Material addiert sich weiter. Beim A4 sind alle Zwischenschichten auf 0..1
  begrenzt. Fehlender Datenbereich plus begrenzte Architektur ergibt die Saettigung; das ist aus Aufbau und Messung geschlossen, der Beweis ist das Training mit entschiedenen Stellungen.

## Korrektur
"KQ-K und KR-K ohne Matt" galt fuer eine einzelne Suche mit 200.000 Knoten. Im Spiel setzte das neue Netz beide schon mit 3.000 Knoten je Zug matt (je eine Stellung).
Funktionstest mit 17 Stellungen: A4 13, AVG3 14 gewonnen. Das ist kein Unterschied. Ein Nachteil des neuen Netzes in der Verwertung ist NICHT gezeigt.

## P1 Varianten
| Variante | Urteil | Stand |
|---|---|---|
| Wertebereich erweitern (Engine: Materialanteil oberhalb 600, `EvalMat`; Koenig an den Rand, `EvalMop`) | sofort pruefbar, kein Training | gebaut, Standard aus |
| Andere Zieltransformation | allein wirkungslos, weil ueber 1000 keine Daten liegen; Sigmoid/400 erreicht bei 1000 0,924, bei 2000 0,993: bis etwa 2000 noch Lernsignal, 3000 kaum. Flachere Skala kostet Neutraining und aendert die Gewichtung ausgeglichener Stellungen | nur falls Nachbewertung scheitert |
| Partieergebnis nur bei grossem Vorteil | hebt den Bereich nur auf etwa 1.450 (95 % Siege ab 800), unterscheidet aber nicht nach Material | zurueckgestellt |
| Gezielte Nachbewertung + Fine-Tuning | Stellungen aus dem Bestand, die unterlegene Seite verliert 1-2 weitere Figuren (jede achte: nur Koenig); 1.000 Knoten mit AVG3 als Lehrer, Werte 600-3000 | gebaut (`bt_gen decided`), Test 21.587 Stellungen in 27 s auf einem Thread; 3 Mio. fuer 29.12. eingeplant, danach Fine-Tuning ab a4s8-e07 |
Keine vollstaendige Neugenerierung.

## P2 Pruefung
- `endsuite.py`: 651 Stellungen, 17 Klassen (6 elementare Matts, 8 technische Gewinne mit Umwandlung, laut Syzygy gewonnen; 3 Klassen mit grossem Materialvorteil aus Buchstellungen,
  nicht bewiesen). Verteidigung ab 5 Figuren mit Syzygy, sonst feste Engine. Angreifer ohne Tabellen, feste Knotenzahl.
- `match.py --no-adj`: Partien bis zum echten Ende. `conversion.py`: gewonnene Partien nach +2/+4/+6 ueber drei Zuege.
- Bisher verdeckt durch die Aufgaberegel (beide Seiten 3 Zuege ab 600).

## P3 Suche
Schalter, Standard unveraendert (Bench 299.318 Knoten vorher und nachher): `QsMoves` (Drei-Schlagzug-Limit), `HindDown`, `HistFut`, `SeNeg`, `AlphaDec`.

## Reihenfolge 29.12. ab 09:20 und Regeln (vorab festgelegt)
CPU: H512 gegen H768 -> Endspielsuite (A4, AVG3, A4+Material, A4+Material+Koenig) -> 3 Mio. entschiedene Stellungen -> A4 gegen AVG3 ohne Aufgaberegel (800) ->
Drei-Schlagzug-Limit aus (bis 1.200, SPRT -3/3) -> A4 mit Materialanteil gegen A4 ohne Aufgaberegel (800) -> SPSA Runde 2 -> vier weitere Abschalttests (je 500).
GPU: Nachtdaten-Training -> Fine-Tuning mit entschiedenen Stellungen.
- "Neues Netz verwertet schlechter" gilt nur, wenn Suite (mindestens 5 Prozentpunkte weniger als AVG3) und Partien ohne Aufgaberegel (niedrigere Gewinnquote nach +4) es beide zeigen.
- Materialanteil wird uebernommen, wenn die Suite nicht schlechter ist und das Match ohne Aufgaberegel nicht unter 0 Elo liegt.
- Fine-Tuning-Netz: erst Suite und Bewertungstabelle, dann Match gegen a4s8-e07 mit Aufgaberegel; unter 0 Elo verworfen.
- Abschalttest: ab +15 nach 500 Partien auf 1.500 erweitern, sonst bleibt der Standard.
- Kein automatischer Champion-Wechsel.
