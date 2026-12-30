# Operation 3700: Audit und Versuchsprogramm (30.12.2026, nachts vorbereitet; Auftrag des Besitzers ~00:20)
Ziel 3650, danach 3700 im externen Vergleich. Nur gelesen, geschrieben und leicht ausgewertet; aktive Entwicklung ab 09:20.
Kennzeichen: **B** = im Code oder in Zahlen belegt (Elo-Wirkung trotzdem unbekannt), **V** = Vermutung. Elo-Werte in der Reihenfolge sind Schätzungen, keine Messungen.

## 1. Befunde der Nacht
| Nr | Bereich | Befund | Status | Vorbereitet |
|---|---|---|---|---|
| S1 | Suche | Schlägt ein neuer Zug nach oben aus dem Fenster und endet die Zeit in der Nachsuche, bevor ein Zug fertig ist, spielt die Engine den alten Zug (`run`, pv_len_[0] wird neu auf 0 gesetzt) | B, neu | Schalter `FhKeep` |
| S2 | Suche | Schachabwehr in der Ruhesuche liest die Verlaufstabelle im falschen Fach (`threats = 0`) | B, bekannt | Schalter `QsThr` |
| S3 | Suche | Keine Erkennung einer Wiederholung, die mit dem nächsten Zug erzwingbar ist | B, bekannt | offen |
| S4 | Suche | Keine stillen Schachgebote in der Ruhesuche; höchstens drei Schlagzüge je Knoten (`QsMoves` 3) | B | `QsMoves` einstellbar |
| S5 | Suche | Nullzug ist nur ohne Figuren gesperrt; Kontrollsuche erst ab Tiefe 15. Zugzwang mit Turm, Leichtfigur oder Dame ungeschützt | B, Wirkung V | Ram untersucht |
| S6 | Suche | Hash-Rückgabe: Hauptsuche nur unter 90 Halbzügen ohne Schlag/Bauernzug, Ruhesuche ohne diese Grenze | B, vermutlich klein | offen |
| S7 | Wechselwirkung | Kürzungen wirken gemeinsam: LmrAll, LmrCut, HistFut, HindDown, AlphaDec, IIR, SeNeg. Einzeln bei 5+0,05 oder kürzer angenommen, nie gemeinsam bei langer Bedenkzeit geprüft | B | diag.py, dann Gruppentest |
| Z1 | Zeit | Der Bewertungsabfall gegenüber dem VORIGEN Partiezug geht nicht ein, nur Abfälle innerhalb derselben Suche | B, neu | Schalter `TmPrev` |
| Z2 | Zeit | 102 Kalibrierpartien: Zug mit Abfall ab 0,30 bekommt im Median 0,93 des Grundbudgets (alle Züge 0,74); der Zug davor 0,69 | B, Folge V | Auswertung mit allen Partien |
| Z3 | Zeit | In Niederlagen bleiben am Ende 5 % der Grundzeit (Remis 20 %, Siege 31 %). Um den 24. Zug, wo die Niederlagen meist entschieden werden, sind noch etwa 60 % da: vorne wäre Zeit verfügbar | B, Folge V | `TmDiv`, `TmMax` |
| D1 | Daten | Label und Zug können aus verschiedenen Suchstufen stammen; Knotengrenze bricht fast immer mitten in einer Stufe ab | B | Zähler und `GEN_SKIP_STALE` |
| D2 | Daten | Partieergebnis geht mit Gewicht 0 ins Training ein: falsche Ergebnisse oder frühe Wertung schaden den Labels bisher nicht, sie beeinflussen nur, welche Stellungen vorkommen | B | keine Aktion |
| D3 | Daten | Partieende in data3 (840 Protokolle): 518 gewertete Siege, 205 gewertete Remis, 1 Längenabbruch (als Remis gezählt, obwohl Bewertung über 200), 3 Matt | B | nur wichtig, falls das Ergebnis je Gewicht bekommt |
| D4 | Daten | Rund 125 Mio. alte Stellungen in pack-all; Verdacht, dass sie bremsen | V | GPU-Vergleich |
| N1 | Netz | Keine Angriffs-, Bauernpaar- oder 50-Züge-Eingaben | B | Machbarkeitsversuch |
| N2 | Netz | Rechenkette Trainer/Engine beim Lesen schlüssig: Rundung 1/255, Abschneiden 1/127, Gewichtsgrenze 63/64 verhindert 16-Bit-Überlauf | gelesen | Paritätstest vorhanden, je neues Netz wiederholen |
| P1 | Tempo | Bedrohungen vor der Hash-Rückgabe, Pattprüfung bei jedem Stand-Pat, doppelte Schlagwertprüfung im ProbCut | B | siehe CODE-REVIEW-29-12.md |
Die drei neuen Schalter stehen auf 0. Bisher nur Syntaxprüfung. Vor jedem Test: Bau, gleiche Knotenzahl wie vorher bei Stellung „aus“, Selbsttests.
**S1 und Z1 sind auch mögliche Gründe für den Abstand intern/extern (V):** Beide wirken in kritischen Stellungen; gegen eine Referenz mit demselben Mangel fallen sie kaum auf.

## 2. Reihenfolge ab 09:20 (nach geschätztem Gewinn je Rechenstunde)
1. CPU: 000-diag (etwa 2 h, läuft von selbst an). GPU gleichzeitig: Funktionstests, dann alt/neu/gemischt mit gleichem `--steps` (bei 597 Tsd. Stellungen/s etwa 11 min je 24.000 Schritte).
2. Bau mit den Schaltern; Knotengleichheit; Generator-Stichprobe D1 (10 Minuten).
3. Kurztests: FhKeep, TmPrev, QsThr, stille Schachgebote, weniger Kürzung laut Diagnose.
4. Leela-Versuch: umwandeln, Skala, Pilotnetze A-D (GPU-Lücken).
5. Angriffsmerkmale: Trainer Tag 1, Match bei festen Knoten Tag 2.
6. Nachts Stellungen mit dem dann stärksten eigenen Netz (G4, danach G5 und G6, jeweils nur nach bestandener Abnahme).
7. Tempo bei gleichem Ergebnis, Zugreihenfolge-SPSA.

## 3. Vorab festgelegte Regeln
- **Suchtest intern:** 5+0,05, SPRT 0 bis +5; Abbruch als aussichtslos nach 400 Partien, wenn die obere 95-%-Grenze unter +3 liegt. Fehlerbehebungen (S1, S2): SPRT -3 bis +2 genügt.
- **Bestätigung bei langer Zeit:** jede angenommene Suchänderung mindestens als Gruppe bei 20+0,2; jede Zeitänderung zusätzlich 60+0,6, weil sie dort anders wirkt.
- **Extern:** jede Generation und jede Suchgruppe gegen mindestens vier fremde Engines, gleiche Eröffnungen für alt und neu. Annahme nur, wenn intern positiv und extern nicht klar schlechter (untere Grenze über -15).
- **Keine vorzeitige Wertung in externen Vergleichen und im Abschlussmatch** (Einwand des Besitzers, 30.12.): In der Kalibrierung wurden 343 von 512 Partien vorzeitig gewertet, darunter alle 181 entschiedenen und 162 Remis. Interne Kurztests dürfen weiter vorzeitig werten; Endspieländerungen nicht.
- **Netz:** Verlust entscheidet nur über Abbruch (mehr als 1 % schlechter auf der gemeinsamen Validierung bei halber Laufzeit), Annahme nur per Match.
- **Weitertrainieren** endet, wenn zwei aufeinanderfolgende Abnahmen unter +3 liegen; dann neue Daten oder neue Eingaben.
- **Tempo:** nur bei identischer Knotenzahl und Zugwahl auf allen Prüfstellungen und mindestens +1 % in der Messung im Wechsel.
- **Neuer Lehrer:** nur ein eigenes Netz, das den Vorgänger im Match schlägt. Nie ein mit fremden Daten trainiertes Netz.
- Mehrere Tests am selben Kandidaten erhöhen Zufallstreffer: Das Abschlussmatch hat eine feste Partienzahl und wird nicht wiederholt.

## 4. Untersuchungen im Einzelnen
**Suche:** diag.py trennt Kürzung, Wissen und Rechentiefe. Danach Gruppentest: alle Kürzungsschalter aus / Hälfte aus / an, bei 5+0,05 und 20+0,2. Kehrt sich die Reihenfolge um, liegt eine Abhängigkeit von der Bedenkzeit vor.
**Zeit:** Kalibrierpartien vollständig auswerten: Zeitanteil in den zwei Zügen vor einem Abfall, Zugwechsel in den letzten Stufen, erzwungene Züge. Stash bei 60+0,6 und 110+0,92 gegen 10+0,1 mit gleichen Eröffnungen; Vorteil +270,6 kurz gegen rund +102 [+25, +226] lang ist mit 14 Partien noch unsicher.
**Netz:** Bewertungsfehler je Phase, Material, Königslage, Bauernform (gegen tiefe eigene Suche; Stockfish 17 nur als Schiedsrichter in der Diagnose).
**Generator:** Knotenbudget nach Unruhe: erst 2.500 Knoten; Zugwechsel oder Bewertungssprung über 30 führen zu 20.000. Vergleich bei gleicher Rechenzeit. Quoten für verwickelte Mittelspiele und seltene Bauernformen erst, wenn die Diagnose zeigt, wo die Bewertung versagt.
**Entwicklungstestsuite:** 400 Stellungen aus NEUEN eigenen Partien ab 30.12. (Mittelspiel, Taktik, Endspiel, Gewinnverwertung), geprüft gegen exclude-all.hex, eigener Ordner, eigene Sperrliste fürs Training. Kalibrierpartien und Holdout bleiben draußen.
**Rechenauslastung:** tagsüber GPU-Training plus höchstens 14 Matchprozesse; Zeitmatches und Erzeugung nie gleichzeitig.

## 5. Verworfen oder schon beantwortet (nicht wiederholen)
Längeres Training (+3,8 / -1,5), H1024 mit alten Daten (-11,7), EvalMop, 10.000 statt 2.500 Knoten (+5,3 [-3,6, +14,3], unentschieden), HindDown aus (+9,0 ± 16,7, unentschieden).

## 6. Aufteilung mit Ram
Ram: Cloud-Datenerzeugung, Endspiele, Zugzwang (Nullzug, RFP im Endspiel). Hier: Diagnose, Suche, Zeit, Netzform, Matches, Leela-Versuch. Rams Daten kommen erst nach eigener Prüfung in ein Training.

## 7. Getrennter Versuch mit externen Daten
**Herkunft (Widerspruch geklärt):** Kein Widerspruch. Die Partien und Bewertungen stammen von Leela Chess Zero (Selbstspiel, Lauf T80, August 2022); Stockfish-Mitwirkende haben sie umgewandelt, gefiltert und im Stockfish-Datensatz bereitgestellt.
- Lehrer: das jeweilige T80-Netz von Leela mit Suche. Label: Gewinnerwartung des Zuges aus der Leela-Suche, in Centipawn umgerechnet; Endspiele mit Tablebases berichtigt („16tb7p“). Stockfish wurde beim FILTERN benutzt (Entfernen von Stellungen mit nur einem guten Zug), nicht für die Labels.
- Nicht belegt: genaue Programmversion der Umwandlung und Umrechnungsformel dieser Datei, Knotenzahl je Zug, ob `best_q` oder `played_q`. Quellen: linrock/lc0-data-converter, linrock/nnue-data (csv_filter_v6_dd.py), nnue-pytorch-Wiki, Projekt ehrlich-b/ngn (Herkunftsnotiz).
- Der Filter entfernt außerdem die ersten 28 Halbzüge und Doppelte. Folge: wenig Eröffnung, taktisch scharfe Stellungen fehlen gerade.
- **Umfang berichtigt:** Ein anderes Projekt zählte in derselben Datei 700.592.168 Einträge. Meine erste Schätzung von über einer Milliarde war zu hoch. Nach unseren Filtern bleiben hochgerechnet etwa 410 Mio.
**Lizenz:** Datensatz ODbL 1.0, Inhalte bei Leela DbCL 1.0. Lesart, keine Rechtsberatung: Training und private Nutzung erlaubt. Bei Veröffentlichung eines Netzes Quellenhinweis (4.3) und wohl Offenlegung der Datenveränderung oder des Verfahrens (4.6); ob ein Netz selbst eine abgeleitete Datenbank ist, ist ungeklärt. Vor jeder Veröffentlichung erneut klären.
**Erste Qualitätsprobe (Dateianfang, 1.107.145 Stellungen, 653 Tsd. brauchbar):** 0 illegale Züge; Wiederholungen 0,19 %; Figurenzahl bis 8 / 9-16 / 17-24 / 25-32: 13,8 / 38,2 / 33,6 / 14,4 %. Mittleres Ergebnis bei +100 / +200 / +300 / +400 / +500: 0,538 / 0,616 / 0,710 / 0,813 / 0,889; unsere Kurve sigmoid(x/400) ergibt 0,562 / 0,622 / 0,679 / 0,731 / 0,777. Skala bis 300 ähnlich, darüber steiler: monotone Umrechnung nötig. Nur der Dateianfang, nicht repräsentativ.
**Umrechnung:** Auf denselben Stellungen monotone Kurve von Leela-Wert auf den Wert von G3-E04 (Median je Fach); Gegenprobe über das Partieergebnis. Dann Grenze 4.000, über 1.000 nur jede achte Stellung, wie im eigenen Generator. Holdout-Ausschluss mit exclude-all.hex.
**Pilot:** A 0 %, B 25 %, C 50 %, D 100 % extern; H768, gleicher Start (Zufall, Startwert 1), 24.000 Schritte, gleiche Lernrate, laufend von der Platte gemischt (`leela/train_stream.py`, 48 Mio. Zeilen auf der GPU). Validierung getrennt für eigene und externe Stellungen.
Match: je 400 Partien 5+0,05 gegen A; die besten zwei weiter gegen G3-E04 und vier fremde Engines, dazu 20+0,2. Abbruch, wenn obere Grenze gegen A unter 0. Erst danach alle Stellungen und Nachtraining auf eigenen Daten.
**Trennung:** alles unter `leela/` und D:\Blackthink-extern-leela; der Trainer verweigert andere Ausgabeordner. Kein solches Netz als Lehrer. Übernahme nur mit neuer Freigabe des Besitzers.

## 8. Ergebnisse (laufend ergänzen: bestätigt / verworfen / offen)
**30.12. morgens**
- Kalibrierung abgeschlossen: 3536,2 (siehe MORGENBERICHT-30-12.md).
- Neue Schalter gebaut (engines/n8); ausgeschaltet identische Knotenzahl (785.609 bei Tiefe 16) wie der Kandidat.
- D1 gemessen (716 Stellungen): 25,1 % der Suchen wurden abgebrochen, während sich das Ergebnis änderte; mittlerer Fehler 62,3 ± 9,9 gegen 46,5 ± 5,1.
- D1 Ursache (gepaart, 598 Stellungen): letzte Stufe zu Ende rechnen (weiche Grenze 3.000) ergibt Fehler 59,0 gegen 59,8, Differenz -0,82 ± 2,38, bei 4.261 statt 5.000 Knoten. **Der Abbruch schadet den Labels nicht nachweisbar**, die betroffenen Stellungen sind schwieriger. Übernommen für die Nacht wegen rund 15 % weniger Aufwand. GEN_SKIP_STALE wird nicht benutzt.
- Z2 mit allen 512 Partien bestätigt: Zug mit Abfall ab 0,30 im Median 0,97 des Budgets, alle Züge 0,73, Zug davor 0,69. Niederlagen: 5 % Restzeit.

- **Fortsetzung der Kalibrierung ohne vorzeitige Wertung** (playon.py, eingereiht als 001-playon): Alle 343 vorzeitig gewerteten Partien werden mit denselben Engines, ganzer Zugfolge und den Restzeiten aus dem PGN bis zum echten Ende gespielt. Ausgewertet wird mit allen Partien, gleich wie es ausgeht; danach gemeinsame Schätzung neu. Unterschiede zum Original: leere Hashtabellen beim Fortsetzen, sieben statt vier Partien gleichzeitig, Restzeiten aus gerundeten Zugzeiten.

## 9. Technische Leitung liegt bei Claude (Besitzer, 30.12. ~10:05), Plan darf jederzeit geändert werden
Neue Reihenfolge der CPU: 000-diag, 001-playon, 002-export, 003/004 Angriffsmerkmale, 010/011 Datenvergleich, 020 Fehlerbehebungen, 021 Zeit. GPU: 041/042 Angriffsmerkmale, 051-053 externe Piloten.
**BT-A5, eigenes Schema für Angriffsmerkmale:** Jeder Angriff auf ein besetztes Feld ist eine Eingabe (Gegner = Drohung, eigene Figur = Deckung): Angreifer x Angegriffener x Zielfeld (9.216 Zeilen, `THR=1`), dazu wahlweise Angreifer x Angegriffener x Feld des Angreifers (`THR=2`). Zeilen in int8, gleicher Akkumulator. Im Mittel 26 Angriffe je Stellung. Bewusst viel kleiner als die üblichen Schemata mit Zehntausenden Zeilen, damit es in den Cache des 5700X passt.
Geprüft: Angriffslisten gegen python-chess gleich (400 Stellungen); Engine gegen Trainer höchstens 1,0 Abweichung (400 Stellungen); altes Netz in der neuen Engine mit gleicher Knotenzahl (326.633).
Einfache Fassung etwa ein Drittel des Tempos (206 gegen 642 Tsd. Knoten/s, untrainiertes Netz, unter Last). Entscheidung vorab: Match bei 20.000 festen Knoten, 800 Partien gegen das gleich trainierte Netz ohne Angriffsmerkmale. Unter +15: verwerfen. Ab +15: inkrementelle Fassung bauen; sie muss mindestens 80 % des Tempos halten, sonst zählt nur das Zeitmatch.
**Datenvergleich, nur Validierung:** gemischt vor neu vor alt in den meisten Prüfgruppen; der Verdacht D4 (alte Daten bremsen) ist damit nicht gestützt. Matches entscheiden.
**Externe Daten, Skala:** Quantile auf 2.048.000 gleichen Stellungen: Leela 100/200/400/1.000 entspricht bei uns 105/164/263/446.

**Externe Daten umgewandelt (30.12. 10:27):** 60.673.882 Ketten, 3.395.922.155 Stellungen gelesen, 2.000.000.026 brauchbare geschrieben (Grenze erreicht, Datei nicht zu Ende gelesen), 7.570 geschützte Stellungen ausgeschlossen. 63,7 GB auf D:, getrennt.
- **Umfang erneut berichtigt:** Die Angabe von 700.592.168 Einträgen aus dem fremden Projekt ist die dort verwendete Teilmenge, nicht der Inhalt der Datei. Die Datei enthält mehr als 3,4 Milliarden Stellungen.
- 197 Ketten (3 von einer Million) nicht lesbar. Mehrere der gezeigten Fälle haben ein En-passant-Feld, bei dem der Schlagzug vermutlich verboten ist (Fesselung); dort zählt das Format anders als unser Leser. Einzelne falsch gelesene Züge vor dem Abbruch sind möglich, Größenordnung höchstens wenige je Million Stellungen. Für die Piloten hingenommen, vor einem großen Lauf zu beheben.

**Ursachensuche abgeschlossen (30.12. 10:33, diag.py, 6.498 eigene Züge, 81 bestätigte Fehlzüge, 56 gute Züge als Gegenprobe):**
- Niederlagen entstehen selten durch grobe Fehler: 2,8 % der Züge verlieren 50 oder mehr (andere Partien 0,8 %), Mittel 6,6 gegen 3,0.
- Guter Zug bei den Fehlzügen: normal 37,0 %, Placebo 27,2 %, weniger LMR 29,6 %, weniger Pruning 34,6 %, beides 39,5 %, **achtfache Knoten 39,5 %**. Gute Züge: alle Varianten 96 bis 98 %.
- Lesart nach der vorab festgelegten Regel: Weniger LMR oder Pruning allein ist NICHT klar besser als das Placebo; beides zusammen liegt darüber (39,5 gegen 27,2 %, 81 Stellungen, statistisch nicht gesichert), aber nicht über der normalen Suche. Übermäßige Kürzung ist damit nicht als Hauptursache belegt.
- Achtfache Rechenzeit hilft fast nicht (39,5 gegen 37,0 %): Hinweis, dass eher das Stellungswissen des Netzes begrenzt als die Suche. Knapp ein Drittel (25 von 81) bleibt auch mit achtfachen Knoten falsch.
- Folge: Netz (Angriffsmerkmale, Daten) hat Vorrang vor weiterem Suchumbau.
**BT-A5, Validierung nach gleichem Training (24.000 Schritte):** in allen acht Prüfgruppen 8 bis 15 % weniger Fehler als das Vergleichsnetz ohne Angriffsmerkmale. Spielstärke offen.
**BT-A5, schnelle Fassung (engines/n10):** identische Knotenzahlen wie die einfache Fassung. Im Mittel 7,7 neue und 10,6 entfernte Zeilen je Bewertung und Seite. Verworfen: Aufheben gleicher Zeilen (nur 0,7 weniger, Suche danach teurer), paarweises Aufaddieren (kein Gewinn). Engpass vermutlich Speicherzugriff. Versuch 043: Angriffe nur in der halben Netzbreite.

**Kalibrierung ohne vorzeitige Wertung (30.12., 001-playon):** Alle 343 vorzeitig gewerteten Partien zu Ende gespielt. 341 gleiche Ergebnisse, zwei Änderungen (SF11 Remis -> Sieg, SF17 Remis -> Niederlage), Summe 0 Punkte. Gemeinsame Schätzung unverändert **3536,2** [3519,6, 3552,5]; mit Streuung zwischen Gegnern 3538,6 [3513,4, 3563,8]. Neue Züge mit neuem Suchspeicher gespielt, also Fortsetzung und keine exakte Wiederholung. Regel bleibt: extern keine vorzeitige Wertung.
**BT-A5, Matches (gleiches Training, 24.000 Schritte, gegen cmp-mix):**
- 20.000 feste Knoten, je 800 Partien: thr1 **+74,1 ± 17,2**, thr2 **+86,9 ± 16,7**. Regel (ab +15 weiter) klar erfüllt.
- 5+0,05, 600 Partien, thr1 mit engines/n10 gegen cmp-mix mit engines/n7: **-16,2 ± 15,8**. In dieser Fassung verworfen: Das Tempo kostet mehr, als das Wissen bringt.
- thr3 (Angriffe nur in den ersten 384 von 768 Einheiten): Validierung fast wie thr1 (sieben von acht Gruppen besser als cmp-mix um 7 bis 15 %).
**engines/n11:** schmale Angriffszeilen (halber Speicher und halbe Rechenarbeit bei thr3); parallele Prozesse mit demselben Netz teilen sich den Speicher (benannter Bereich, Inhalt wird verglichen, sonst eigene Kopie; BT_PRIVATE_NET schaltet ab). Knotenzahl wie n10 (191.189, 229.695, 182.323, 210.416), thr3 gegen Trainer höchstens 1,0 Abweichung. Tempo unter Last nicht verlässlich messbar, deshalb 0101-speed: zwölf Prozesse zugleich, im Wechsel. In Matches laufen beide Seiten mit n11, damit der gemeinsame Speicher keiner Seite allein nützt.
**Warteschlange:** CPU 0101-speed, 0102 thr3 5+0,05 (800), 0103 thr3 20+0,2 (400), 011 Daten, 012 externe Piloten B/C/D gegen A, 020, 021, nachts 910. GPU 054 thr4 (Breite 192), 055 thr5 (H512, Breite 256), 056 thr6 (wie thr3, 90.000 Schritte).
**Regel vorab:** Weiter mit der Form, die bei 20+0,2 die höchste Schätzung hat; Kandidat wird sie nur, wenn ein ausgewachsenes Netz G3-E04 bei 5+0,05 UND 20+0,2 schlägt und extern nicht klar schlechter ist.

**Auftrag des Besitzers (30.12. ~12:00):** Vorrang für die schmale Angriffsform; Ziel ist Spielstärke je Sekunde. Ablauf: Vorteil bei echter Zeit, dann gegen G3, dann gegen fremde Engines.
**Datenvergleich, Match:** cmp-new gegen cmp-mix 5+0,05, 800 Partien: -29,6 ± 15,1. Gemischte Daten sind klar besser, alte Daten bleiben im Training.
**Takte je Bewertung (thr3, Kern 0, unter Last, TSC):** vorher Zustand 452, Differenz 846, Vorladen 744, Figurenteil 1.529, Angriffszeilen 1.888, Summe 384, Rest des Netzes 1.348; Suche dazwischen 4.560.
- Nur berührte Angriffe neu berechnen, SIMD-Vergleich, Summe direkt im ersten Netzschritt, kein Vorladen: zusammen rund +7 % gegen n11, Knotenzahl gleich.
- Acht Zeilen in int8 aufaddieren (Gewichte in Vierteln, THRS=4): Zeilen 2.276 -> 2.150, also wenig. **Speicherzugriff begrenzt**, nicht das Rechnen. Vergröberung nachträglich kostet je Gruppe -0,2 bis +2,4 % Validierungsfehler; im Training berücksichtigen.
- Breite 192 (thr4): Validierung rund 1 % schlechter als 384, Zeilen 2.270 -> 1.500 Takte.
- Verworfen: Vorladen von 1, 2 oder 6 Zeilenstücken (Summe jeweils teurer), verzweigungsfreie Differenzlisten (1.425 statt 870 Takte).
- 25,9 Angriffe je Stellung (Mittelspielgruppe v02), über alle Gruppen 85 % Deckungen, 15 % Drohungen. Nur Drohungen 3,8; dazu Deckung eigener Figuren ohne Bauern und König 10,4. Training 0541 (nur Drohungen), 0542 (Drohungen und Figuren), 0543 (dasselbe mit Breite 192), 0540 (Breite 128). Die Engine überspringt Arten ohne Gewichte selbst.
**Tempo unter Matchlast (0101, zwölf gleiche Prozesse, 4 Runden):** cmp-mix n10 557, n11 578; thr1 295 / 311; thr2 n11 239; thr3 n11 378 Tsd. Knoten/s. Speicherteilung genauer in 01021-share (einzeln, zwölffach, Matchgemisch).
**Zeitmatches gegen cmp-mix, 5+0,05, je 800 Partien:** thr3 (384, engines/n11 auf beiden Seiten) +11,7 ± 13,8; **thr4 (192, engines/n13 auf beiden Seiten) +23,1 ± 13,9** (LOS 99,95 %).
**Gemeinsamer Netzspeicher (01021):** kein messbarer Gewinn. Einzelprozess -2,7 ± 8,6 % / -5,0 ± 5,6 %, zwölf Prozesse -1,3 ± 4,7 % / -2,0 ± 5,3 %, Matchgemisch -1,3 ± 3,6 %. Die 4 bis 5 % aus 0101 sind damit nicht bestätigt (n10 und n11 unterschieden sich auch in anderem). Wird standardmäßig ausgeschaltet.
**Tempo (Tsd. Knoten/s, ein Prozess / zwölf):** ohne Angriffe 940 / 619, thr3 653 / 409, thr4 686 / 448.
**Validierung:** thr5 (H512, Breite 256) und thr9 (Breite 128) etwas schwächer als thr4; vollständige Liste in den Protokollen.
**Neue Offensive:** siehe OP3700-EXPERIMENTE.md.
**Stand 13:03:** thr9 (Breite 128, Gewichte in Vierteln) nach vollem Kurztraining nur rund 1 % schlechter als thr4 (192): Zeitmatch 01051 eingereiht. thr3 bei 20+0,2 nach 204 von 400 Partien +10,2 ± 27,5 (vorläufig). thr4 bei 20+0,2 eingereiht (01052). Langes Training 056 vorläufig auf Breite 192 gestellt; endgültig nach thr4/thr9 gegen G3 und den Varianten mit weniger Angriffsarten.

**thr3 bei 20+0,2 (0103, n13 auf beiden Seiten, 400 Partien):** +18,3 ± 20,3 gegen cmp-mix. Vorläufig positiv, für sich allein nicht gesichert; kein Hinweis, dass der Vorteil bei mehr Zeit verschwindet.
**BT-P, Bauern-König-Teilnetz (Zweig claude/op3700-pawnnet, engines/p1):**
- Erste Form (256 -> 128 -> 768, Bauern und Könige): **in dieser Form verworfen**. Trefferrate des Speichers nur 72 bis 81 % (bench), Turmendspiel 49 bis 62 %; Tempo etwa 263 gegen 534 bis 771 Tsd. Knoten/s (Kern 0, unter Last).
- Gemessene Trefferraten bei 2.048 Plätzen, Schlüssel nur Bauern: Eröffnung 84,0 %, Mittelspiel 91,3 %, Turmendspiel 93,0 %; mit beiden Königen 77,2 / 90,0 / 55,0 %.
- Neue kompakte Form: nur Bauern, 64 -> 64 -> 192, Ausgang auf die zweite Netzhälfte, die mit den Angriffseinheiten multipliziert wird. Übereinstimmung mit dem Trainer höchstens 1,0 (Zufallsgewichte, mit und ohne Angriffe). Tempo grob 15 bis 20 % unter dem gleichen Netz ohne Teilnetz, unter Last gemessen und noch ungenau; saubere Messung in der Warteschlange nach dem Training.
- Training 05431 pk2 = Angriffe 192 + kompaktes Bauernnetz (Vergleich: thr4), 05432 pk3 = Bauernnetz allein (Vergleich: cmp-mix), 05433 weak_eval.
**Vorab festgelegt, Ergänzung ja/nein:** Gewinn von pk2 gegen thr4 im Verhältnis zum Gewinn von pk3 gegen cmp-mix (Validierung, gleiche Schritte). Mindestens gleich groß = ergänzen sich; unter der Hälfte = überschneiden sich weitgehend. Entscheidung über die Übernahme nur per Match bei echter Zeit: pk2 gegen thr4, 5+0,05, 800 Partien, danach 20+0,2.
**weak_eval.py:** Bewertungsfehler nach Stellungsart auf eigenen Prüfdaten. Probelauf (17.794 Stellungen): thr4 gegen cmp-mix insgesamt -8,6 % [-10,9, -6,6]; Eröffnung/frühes Mittelspiel -6,2 [-10,0, -2,3]; Freibauern auf beiden Seiten -5,7 [-11,4, -0,4]; zwei bis drei verkeilte Paare -12,3 [-17,7, -6,1]; entgegengesetzte Flügel -8,0 [-11,4, -4,4].

**Stand 14:17 (30.12.):**
**thr4 gegen G3 (0104), 5+0,05, 800 Partien: -18,7 ± 14,4.** Negativ: Das kurz trainierte Angriffsnetz schlägt G3 bei echter Zeit nicht. Damit kein externer Test.
**Weitere Zeitmatches gegen cmp-mix, 5+0,05, je 800 Partien:** thr5 (H512, 256) +17,0 ± 14,2; thr9 (Breite 128) +21,7 ± 15,3. Mit thr3 +11,7 und thr4 +23,1 liegen alle innerhalb der Streuung; eine beste Breite ist nicht belegt.
**Warum thr4 verliert (Messung):** Der Validierungsfehler von G3 liegt im Mittel 5,9 % über thr4, Tempo aber nur rund 70 % von G3 (Kern 0, unter Last, 7 Runden, Median: G3 700, cmp-mix 663, thr9 542, thr7 530, thr4 466 Tsd. Knoten/s).
**Versäumnis im Versuchsaufbau:** G3 wurde mit --reg 0,0004 (Bremse für aktive Neuronen) trainiert, cmp-* und thr* ohne. Aktive Vierergruppen nach Sortierung 0,61 (G3-Reihe) gegen 0,75 bis 0,77. cmp-mix ist dadurch rund 5 % langsamer als G3 (unscharf). Vergleiche untereinander bleiben gültig, der Vergleich mit G3 benachteiligte die Angriffsnetze. Außerdem starteten sie bei null mit 24.000 Schritten, G3 ist das Ende einer langen Trainingsreihe.
**Neu: Start von G3 aus.** mk_thr_init.py hängt Angriffsgewichte null an G3 (gleiche Ausgabe, 3.148 Stellungen, Abweichung 0). thr11 = Breite 192, alle Angriffe, 24.000 Schritte, lr 7e-4, reg 0,0004, eigene Daten. Match gegen G3 folgt selbsttätig (01055). thr12 = Nachtraining von thr11 auf pack-g3 (9.700 Schritte, lr 2e-4). Kontrolle g3cont = gleicher Ablauf ohne Angriffe: trennt den Beitrag der Angriffe vom zusätzlichen Training.
**Weniger Angriffsarten (0541, 0542), Breite 384:** nur Drohungen 2,2 % und Drohungen + Figuren 1,5 % schlechter als thr4 (Mittel über acht Gruppen), Tempo +5 % / -1,5 % (unscharf). Kein klarer Vorteil. thr7 wird noch gegen thr4 gespielt, thr8 nicht.
**Festlegung für 056:** Breite 192, alle Angriffsarten, reg 0,0004. Ob es bei null oder von G3 aus startet, entscheidet thr11.
**pk1:** 2,55 % besser als cmp-mix, Grenze knapp erreicht, Form wegen Tempo verworfen (siehe oben).
**pow26 (Verlustexponent 2,6):** exportiert, Übereinstimmung max. 1,0. Validierung 5 % schlechter als cmp-mix, erwartbar, weil die Validierung quadratisch misst; Match entscheidet (01054).
**Unsicherheits-Ausgang (05402, thr4):** Rangkorrelation mit dem wirklichen Fehler 0,44 (422.802 Stellungen), |Bewertung| allein 0,23. Härtere Gegenprobe (unc_base.py, 19.462 Stellungen, Tabelle Materialphase x |Bewertung| auf der anderen Hälfte angepasst): Ausgang 0,45, Tabelle 0,30, innerhalb gleicher Tabellenfelder noch 0,34. Er weiß also mehr als einfache Regeln. Ob das Elo bringt, ist offen; Suchschalter erst auf dem ausgewählten Netz, weil der Ausgang zum Netz gehört.

**Stand 15:45 (30.12.):**
**thr11 gegen G3 (Start von G3, 24.000 Schritte), 5+0,05, 800 Partien: -11,7 ± 13,8.** Kein Gewinn. Validierung im Mittel 4,1 % besser als G3 (sieben von acht Gruppen, v00 4,9 % schlechter), Tempo 0,73 von G3 (Kern 0, unter Last). Der Gewinn an Genauigkeit reicht bei dieser Bedenkzeit nicht für das verlorene Tempo.
**thr4 bei 20+0,2 gegen cmp-mix, 400 Partien:** +16,5 ± 17,4. **thr7 (nur Drohungen) gegen thr4, 5+0,05, 800:** -8,7 ± 14,0. **pow26 (Verlustexponent 2,6) gegen cmp-mix, 5+0,05, 800:** -9,1 ± 13,2, kein Gewinn, nicht weiterverfolgt. **thr10 (Drohungen + Figuren, 192):** 2,1 % schlechter als thr4, kein Match.
**Bauernnetz, kompakte Form (pk2 mit Angriffen, pk3 allein):** Übereinstimmung höchstens 1,0. Trainer-Validierung (Mittel über acht Gruppen) pk2 gegen thr4 -0,96 %, pk3 gegen cmp-mix -1,01 %; Verhältnis 0,95, nach der festgelegten Regel zwischen "ergänzen sich" (ab 1) und "überschneiden sich" (unter 0,5). Der Gewinn stammt aber fast ganz aus v00. Größere Stichprobe (weak_eval, 242.794 Stellungen, jede Datei gleich gewichtet nach Umfang): pk3 +0,2 % [-0,2, +0,6], pk2 -8,9 % wie thr4 -8,9 %. **Also kein nachweisbares Zusatzwissen**, bei Tempo 0,61 statt 0,72 (mit Angriffen) und 0,82 statt 0,91 (ohne) von G3. Freibauern beiderseits: thr4 -7,1, pk2 -7,4 (kein Unterschied). Das Match pk2 gegen thr4 läuft wie beauftragt noch, danach endet der Zweig ohne klaren Gewinn.
**Schwächen je Stellungsart (gegen cmp-mix, 95 %):** Eröffnung/frühes Mittelspiel G3 -6,0, thr11 -13,3 [-14,4, -12,0]; Freibauern beiderseits G3 +0,7, thr11 -5,7; entgegengesetzte Flügel -2,0 / -6,4; Endspiel <=12 G3 -6,8, thr11 -5,0. Angriffe helfen also genau in der Eröffnung und im frühen Mittelspiel, im Endspiel nicht. Fehler im Werkzeug behoben (Grundklasse des Bauernnetzes stand beim Laden fest; 05433 war deshalb abgebrochen).
**thr12 (Nachtraining auf pack-g3):** Zwischenstand rund 8 % unter G3; Match folgt.
**Unsicherheit in der Suche (engines/s2, Zweig claude/op3700-search):** linearer Ausgang mit 32 Gewichten je Fach auf G3 (Rangkorrelation 0,432; 8 Einheiten 0,443; 32 Einheiten 0,451; |Bewertung| 0,235; 160.509 Stellungen). Engine gegen PyTorch: 352 Stellungen, Abweichung höchstens 1,0. Ausgeschaltet gleiche Knotenzahl wie s1 (229.695). UncMrg skaliert die Grenzen für umgekehrtes Futility, Futility und Schlagzug-Futility; UncLmr ändert die Kürzung. Kommt die Bewertung aus der Tabelle, gilt der Mittelwert (noch keine Speicherung). SPRT 0..5, höchstens 2.000 Partien: 010615, 010616.
**056:** startet von G3 (Breite 192, alle Angriffe, reg 0,0004, 90.000 Schritte), danach thr15 = Nachtraining auf pack-g3. Begründung: thr11 ist der bessere Startpunkt (Match und Eröffnung), Nachtraining bringt deutlich.
**0561 g3sparse:** G3 mit stärkerer Bremse (reg 0,0016) auf mehr Tempo. **0562 thr14:** Breite 96, reg 0,0008.
**Reihenfolge der Matches:** repup (läuft), thr12-G3 5+0,05, g3cont-G3, thr12-G3 20+0,2 (800), pk2-thr4, Unsicherheit, übrige Suchtests. Die Regel für einen Kandidaten bleibt: G3 bei 5+0,05 UND 20+0,2 schlagen, dann extern.

**G4/G5 mit Ram (30.12., 15:55):** Plan in G4-G5-PLAN.md. Ausschlussstufe D: 4.412.156 kanonische Prüfsummen, 4.343.982 neu gegenüber Stufe C, 48 Quellen, 0 unlesbare Partien. Rund 0,5 % zufälliger eigener Trainingszeilen (t10, 28.468 geprüft) stehen auf der Liste. Der Testsatz vom 23.12. war laut Bericht nur geplant (0 Datendateien). Von Rams Stellungen ist keine freigegeben.

**Stand 17:05 (30.12.):**
**thr12 (Angriffsnetz, Start von G3, Nachtraining auf pack-g3) gegen G3, 5+0,05, 800 Partien: +17,8 ± 13,0.** Erstes Netz der Kampagne, das G3 bei echter Zeit schlägt. Regel: zusätzlich 20+0,2 (800 Partien, läuft seit 16:50), dann extern. Keine Beförderung.
**g3cont (Kontrolle ohne Angriffe, wie thr11) gegen G3: -23,9 ± 12,6.** Mehr Training auf dem breiten Bestand schadet dem G3-Netz. thr11 lag bei -11,7, der Vorsprung der Angriffe bei gleichem Training beträgt also indirekt etwa 12 (ungenau). g3cont2 (gleiches Nachtraining wie thr12, ohne Angriffe) folgt als Kontrolle (05605, 0106132).
**RepUp (01061), SPRT 0..5:** -2,6 ± 8,3 nach 2.000 Partien, nicht übernommen.
**Daten:** siehe G4-G5-PLAN.md, Abschnitt Spezialisierte Datensätze. Generator bt_gen9 mit gezielten Startstellungen, Nachtauftrag 910 umgestellt.

**Stand 17:55 (30.12.):**
**thr12 gegen G3, 20+0,2: +27,1 ± 13,7 nach 604 von 800 Partien** (vorläufig, Ende gegen 18:05).
**Trainings** (Summe der acht Prüffehler, kleiner ist besser): thr12 0,02691, thr15 (90.000 Schritte + Nachtraining) 0,02707, thr14 (Breite 96, noch ohne Nachtraining) 0,02884, g3cont2 (ohne Angriffe) 0,02895, g3sparse (reg 0,0016) 0,02967. Längeres Grundtraining bringt am Prüffehler nichts.
**Tempo gegen G3** (Kern 0, unter Last, grob): thr12 0,83, thr15 0,78, thr14 0,82, g3sparse 1,065. Die schmale Breite 96 ist hier nicht schneller. g3sparse: 6 % Tempo gegen 2,5 % mehr Fehler, kein Match.
**Externer Vergleich eingereiht (0106130, ext_match.py):** thr12 und G3 gleichzeitig gegen Stash 37, Stockfish 11, Obsidian 7.0, Koivisto 8.0, PlentyChess 0.3.0, Arasan 25.3; gleiche Eröffnungen, 10+0,1, je 1.200 Partien, ohne Remis- und Aufgaberegel, ohne gemeinsamen Netzspeicher. Eröffnungen aus dem öffentlichen UHO-Buch (Seed 9601); die versiegelten openings-external.epd bleiben für den Abschluss unbenutzt. Vorab festgelegt: thr12 wird Kandidat, wenn 20+0,2 über null liegt und die externe Differenz nicht negativ ist; liegt das Intervall über null, gilt der Vorsprung als extern bestätigt. Funktionsprobe (24 Partien) ohne Fehler.
**Ram:** V2 gefiltert, 879.463 verwendbare Zeilen in Quarantäne (565.451 mit 10.000, 314.012 mit 20.000 Knoten), noch nicht geliefert und von mir ungeprüft. Er bestätigt die Aufteilung M10, M20, H40. Zwei Suchideen (QSEvasionFloor, Rule50-Nullzug) und QSOrdinaryCap verworfen.

**Stand 19:55 (30.12.):**
**thr12 gegen G3, 20+0,2, fertig: +26,5 ± 12,1** (800 Partien, 0 Zeitüberschreitungen).
**Externer Vergleich, 10+0,1, je 1.200 Partien gegen sechs fremde Engines, ohne Remis- und Aufgaberegel:** thr12 +33,7 [+17,7, +51,3], G3 +24,7 [+10,1, +40,4], **Differenz +9,0 [-8,4, +26,1]**. Nach der vorab festgelegten Regel wird thr12 Kandidat (20+0,2 über null, extern nicht negativ), der Vorsprung ist extern **nicht bestätigt**. Je Gegner (Differenz): Stash -5, Stockfish 11 +4, Obsidian +44, Koivisto -5, PlentyChess +19, Arasan -4.
**Fehler in meiner Auswertung, behoben:** Die erste Fassung behielt nur eine von zwei Partien mit gleichem Gegner, gleicher Eröffnung und Farbe und meldete +13,4 [-9,9, +37,2] aus 600 Partien je Seite. Ursache: fastchess nutzt bei 100 Runden nur 100 verschiedene Eröffnungen und wiederholt sie. Jetzt zählt jede Partie, gezogen wird über ganze Eröffnungen. Die geringe Zahl von 100 Eröffnungen begrenzt die Aussage; der Abschlussvergleich braucht je Gegner eigene Eröffnungen.
**Kandidat eingefroren:** final/candidate-thr12 (Netz, Engine n13, Prüfsummen, Aufträge). Keine Beförderung.

**Durchsatz des Generators (30.12. 19:54, G3-E04, bt_gen9, feste Knotenzahl, GPU-Training nebenbei, je 70-80 s):** 14 Threads: 2,76 Mio./h bei 10.000 und 1,45 Mio./h bei 20.000 Knoten; 5 Threads: 1,30 und 0,66 Mio./h (behaltene Zeilen, rund 61 % der Suchen). Angefragter Mietserver (Ryzen PRO 3600, 65 h, rund 10 €): geschätzt 108-124 Mio. Zeilen bei 10.000 Knoten; empfohlen erst nach dem Mischungstest, Budget bleibt 0 €.

**Stand 20:08 (30.12.):**
**Trainings (Summe der acht Prüffehler, thr12 = 0,02691):** thr16 (Breite 96 + Nachtraining) 0,02779, thr17 (thr12 länger) 0,02752, thr18 (sparsamer) 0,02733. Keines ist genauer als thr12. thr16 und thr17 sind nicht schneller zu erwarten, ihre Matches sind gestrichen (parked/); thr18 bleibt, weil weniger Eingänge aktiv sind. thr19 (von Grund auf) läuft.
**Rams Daten geliefert (privat, Quarantäne):** 22 Dateien, alle Prüfsummen stimmen; 4.546.536 Zeilen, Zahl von mir bestätigt (nach Rams späteren Sperren 4.540.867). Erste Statistik unauffällig: Farben ausgeglichen, Bewertung und Ergebnis passen zusammen (0,84-0,93). **Auffällig:** rund 30 % der Mittelspielzeilen haben eine Bewertung über 600 (bei unserem Generator 14-17 %) und etwa 37 % aller Zeilen sind Endspiele. In der Mischung begrenzen. Noch offen: Partien nachspielen, Labels stichprobenweise neu suchen, vollständiger Ausschlussabgleich. Keine Trainingsfreigabe.
**H40 (Rams Messung):** 40.000 Knoten mit leeren Tabellen sind nicht genauer als die alten Labels (Unterschied -0,4 [-7,4, +6,3] Hundertstelbauern gegen 200.000 Knoten). Die alten Labels profitieren vom Partiekontext. Keine weiteren H40-Sätze, Kapazität geht an M10/M20.
**Stufe F** (alle Matches seit Stufe D, auch extern): build_f.py, Probelauf 1.578.938 Prüfsummen, 809.194 neu; Auftrag 909 baut und sendet die endgültige Liste um 22:00.

**Stand 21:00 (30.12.):** **thr15 gegen G3** +6,1 ± 13,5 und **g3cont2 (G3 ohne Angriffe, gleiches Nachtraining wie thr12) gegen G3** +10,9 ± 13,1 (je 800, 5+0,05), beide nicht gesichert. Das Nachtraining erklärt also möglicherweise einen großen Teil des Vorsprungs von thr12 bei kurzer Zeit; der Beitrag der Angriffe ist indirekt nur etwa +7 und unsicher. thr19 (von Grund auf) 0,02891, thr20 (mit Nachtraining) 0,02755: schlechter als thr12, kein Match. **Fehleranalyse und Unsicherheitskopf:** OP3700-FEHLERANALYSE.md.

**Abendstand 21:30 (30.12.):**
**Unsicherheitskopf in den Reduktionen (UncLmr=6, UncDepth=4, G3-Netz): -17,2 ± 11,2 nach 1.052 Partien, SPRT 0..5 abgelehnt.** Verworfen in dieser Form. Die vollständigere Anwendung macht es nicht besser. Weniger Reduktion bei unsicherer Bewertung kostet offenbar Tiefe. UncMrg (010615) läuft noch aus, ist aber von demselben Tabellenfehler betroffen.
**thr18 (thr12, reg 0,0016) gegen G3, 5+0,05, 800:** +14,8 ± 13,7. Gleichauf mit thr12 (+17,8), kein Beleg für einen Unterschied. **pk2-thr4** (Bauernnetz + Angriffe) vorläufig -12,2 ± 15,5 (598 von 800).
**Rams Stichprobe (V2), von mir geprüft (ram_replay.py):** 1.000 Partien, 146.268 Züge regelkonform, Partieende und Ergebnis überall richtig, 40.574 Zeilen stimmen mit Brett, Bewertung und Ergebnis der nachgespielten Partie überein, 0 Fehler. 16 Partien mit unserer eingefrorenen G3-Engine nachgesucht: 2.588 von 2.588 Zügen und 2.463 von 2.463 Bewertungen exakt gleich. Generatorversion, Netz und Knotenzahl sind damit für V2 belegt; für V1 gibt es keine vollständigen Partien. Offen: vollständiger Ausschlussabgleich, Deduplizierung. Noch keine Trainingsfreigabe.
**Mischung:** Rams neue M-Daten haben 12,6 % Mittelspielstellungen über 600 (V1/V2 30,3 %). Obergrenze rund 16 % je Knotenzahl und Phase, Rest zurücklegen, nichts löschen.

**Stand 21:55 (30.12.):** pk2-thr4 (Bauernnetz zusätzlich zu Angriffen) -8,3 ± 13,3, 800 Partien: kein Gewinn, das getrennte Bauernnetz ruht. UncMrg vorläufig -10,5 ± 11,9 (998 Partien).
