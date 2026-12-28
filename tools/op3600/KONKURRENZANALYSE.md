# Operation 3600 - Konkurrenzanalyse (28.12.2026, abends)

Quellen: README, Entwicklungsprotokolle und Testlisten der oeffentlichen Repositories des 24-Stunden-Benchmarks (Fable 5.2, Astra 6.3, Gemini 4 Neon,
Opus 5.5, Sonnet 5.5; Haiku 5.5 nur Ergebnisse) und von Caipora. Fremder Quellcode wurde nicht gelesen; es wurde nichts uebernommen. Aeltere Engines
(Fable 5/5.1, Opus 5, Sonnet 5, Astra 6) wurden nur ueber ihre Wertung erfasst. Blackthink: Stand a9e841b7, Quellcode gelesen.
Elo-Angaben der anderen sind deren eigene Messungen, meist Selbstvergleiche.

## P0 Was die Staerke gebracht hat

| Engine (Wertung im Benchmark) | Groesste Gewinne | Gescheitert |
|---|---|---|
| Fable 5.2 (3545 +-13) | Trainingsziel nur Suchwert statt 50 % Partieergebnis: rund +245; Koenigs-Buckets +60 +-23; SPSA +52 +-24 und +56 +-21 (feste Knoten), davon +38 +-21 bei 10+0,1 | 512 statt 256 Neuronen dreimal ohne Gewinn (-64, -28, +3); 10 Buckets +10 +-20; Schlagzug-Stellungen im Training -49; dritte SPSA-Runde +18 bei festen Knoten, -1 +-16 mit Uhr; PGO ohne Wirkung |
| Astra 6.3 (3481 +-13) | Neue Netze aus eigenen Daten je +20 bis +157; Koenigs-Buckets +41; SPSA +62, bei 10+0,1 +33 +-16 | 512 Neuronen -25 +-13; Paket aus Suchideen -31 +-8 |
| Gemini 4 Neon (3472 +-13) | Neue Netze je +29 bis +76; Suchpaket +45 +-21 | 1024 statt 768 Neuronen zweimal schwaecher; aggressives Pruning -35 +-23; zweite SPSA-Runde -3,5 +-28 |
| Opus 5.5 (3458 +-14) | Mehr Gewicht auf dem Suchwert, neue Netze | 512 Neuronen zweimal ohne Gewinn; Koenigs-Buckets schwaecher; Einzelparameter ab Stunde 17 ausgereizt |
| Sonnet 5.5 (3412 +-14) | Ablation: Razoring war schaedlich, abgeschaltet +115 +-23; staerkerer Lehrer +96; Zeiteinteilung +30 +-18 | 512 Neuronen: +37 bei festen Knoten, aber -35 +-33 mit Uhr; vierte SPSA-Runde 0 |
| Caipora (Eigenschaetzung 3603 +-25) | Netze aus Lc0-Daten (fuer uns ausgeschlossen); Akkumulator-Cache +22; Suchpaket +49 | 1536 statt 1024 Neuronen -8 +-6; Materialskalierung, 50-Zuege-Daempfung |

Warum Fable vorn liegt (meine Deutung): fertige, pruefbare Engine nach 15 Minuten; falsches Trainingsziel nach 5 Stunden durch ein Turnier entdeckt;
kleines, schnelles Netz mit zusaetzlicher Kapazitaet nur dort, wo sie kaum Rechenzeit kostet (Koenigs-Buckets); 55 Parameter gemeinsam abgestimmt;
Datenproduktion beendet, sobald sie nichts mehr brachte; am Ende Bestaetigung unter echter Bedenkzeit.

Wiederkehrende Muster:
1. Validierungsverlust sagt zwischen verschieden grossen Netzen die Spielstaerke nicht voraus (Fable, Opus, Sonnet, teils Gemini).
2. Gewinne bei festen Knoten schrumpfen mit Uhr, zum Teil auf null.
3. Die erste SPSA-Runde bringt viel, spaetere meist wenig.
4. Neue Netzgenerationen saettigen (Sonnet: +96, +35, +15, +8).

## P1 Vergleich mit Blackthink

Bereits gleichwertig oder weiter, also keine Empfehlung: PVS mit Aspiration, RFP, Razoring, Null Move mit Pruefsuche, ProbCut, IIR, LMP, Futility, SEE- und
History-Pruning, Singular Extensions (bis dreifach, Multi-Cut, negativ), LMR in 1/1024 Halbzuegen, Hindsight-Korrektur; Main-, Capture-, Pawn-, Low-Ply- und
Continuation-History (1, 2, 3, 4, 6); Correction History (Bauern, Leichtfiguren, Nichtbauern, Fortsetzung); 4-fach-Hashtabelle mit gespeicherter Bewertung;
8 gespiegelte Koenigs-Buckets, 8 Ausgabe-Buckets, verzoegerte Akkumulatoren mit Cache je Koenigs-Bucket; Training nur auf Suchwerten;
SPSA mit echter Uhr statt festen Knoten; Zeitsteuerung nach Knotenanteil, Stabilitaet und Wertabfall.

Echte Unterschiede:
| Punkt | Blackthink | Andere |
|---|---|---|
| Netzgroesse | 768 mit drei weiteren Schichten; in unseren Matches rund 740-800 Tsd. Knoten/s (12-14 Partien parallel) | Fable 256, rund 2,5-2,9 Mio. Knoten/s allein auf anderer Hardware (nicht direkt vergleichbar) |
| **H512 nie gespielt** | nur wegen des schlechteren Verlusts geparkt | genau dieser Schluss war bei anderen mehrfach falsch |
| Netz im Speicher | jeder Prozess laedt eine eigene Kopie von 9,6 MB | Fable, Opus, Sonnet und Caipora betten es ein; mehrere Prozesse derselben Datei teilen sich die Seiten |
| Ablationen | im neuen Suchkern noch keine | Sonnet fand so den groessten Einzelfehler |

## P2 Hypothesen, sortiert nach erwartetem Gewinn je Rechenstunde
Die Elo-Werte sind Schaetzungen, keine Messungen.

| # | Hypothese | Erwartung | Aufwand / Rechenzeit | Risiko | Test und Abbruch |
|---|---|---|---|---|---|
| 1 | Netz einbetten, damit parallele Prozesse sich den L3-Cache teilen | 0 bis +8, nur bei parallelen Partien | 30 min / 5 min | wirkt bei einer einzelnen Partie kaum | Knoten/s mit 8 Prozessen, gleiche Knotenzahl Pflicht; unter +2 % kein Elo-Anspruch |
| 2 | H512 statt H768 | -15 bis +15 | vorbereitet / rund 30 min | PGO-Profil und Suchwerte stammen von H768, leichter Nachteil fuer H512 | 5+0,05, SPRT -3/3, hoechstens 1.600 Partien. Punktwert ab 0: H512 auch mit den Nachtdaten trainieren; sonst bleibt 768 |
| 3 | Nachtraining vom besten Netz mit kleiner Lernrate auf den neuen Daten | 0 bis +15 | gering / GPU 20-30 min, Match 30 min | Fable und Opus fanden mit reinem Nachtraining nichts | Match gegen a4s8-e07, hoechstens 2.000 Partien |
| 4 | SPSA-Runde 2 (laeuft) | +5 bis +20 | keiner / rund 2,5 h | Ueberanpassung an 3+0,03 | Match gegen n7; bei weniger als 0 verwerfen |
| 5 | Ablationen: Razoring aus, LmrAll 0, NmpCut 0, TtCutNode 1 | meist 0, selten ueber +15 | gering / rund 35 min | kleine Stichprobe, vier Vergleiche | je 500 Partien; nur ab +15 auf 1.500 erweitern, sonst Ende |

Nicht verfolgt: noch groessere Netze, mehr Koenigs-Buckets, Partieergebnis im Trainingsziel (bei uns -25), Materialskalierung.

## P3 Plan fuer den 29.12.
Die einzige Aenderung: Das H512-Match laeuft vor der SPSA-Runde. Begruendung: Sein Ergebnis bestimmt, welche Netzgroesse das zweite GPU-Training bekommt.

| Zeit (ungefaehr) | CPU | GPU |
|---|---|---|
| 09:20 | H512 gegen H768 | Nachtdaten zusammenfuehren, H768 trainieren |
| 09:55 | SPSA-Runde 2 bis rund 12:30 | Nachtraining, danach bei Erfolg H512 mit Nachtdaten |
| 12:30 | Matches: SPSA-Werte, neue Netze, danach Ablationen | frei |
| 15:15 | direkter Test der Kombination gegen n7 | frei |
| 16:00 | keine neuen Hypothesen | aus |
| 16:30 | Abschlussmatch 10+0,1 gegen die eingefrorene Referenz, dann 60-Sekunden-Test | aus |
| bei Restzeit | 500 Partien gegen Stash 37 bei 10+0,1 | aus |

## Prognose
- Selbstvergleich schrumpft nach aussen. Astra 6.3 gewann zwischen zwei Messungen gegen Stash 37 im Selbstvergleich rund +380, gegen Stash 37 rund +230 (60 %;
  Teilabschnitte 37 bis 79 %).
- Blackthink: +70 und +217 im Selbstvergleich, mit 60 % rund +170. Ausgang AVG3: 3341 (eigener Test) und -91 gegen Stash 37.
- Weg A: 3341 + 170 = rund 3510. Weg B: gegen Stash 37 rechnerisch rund +80; Gemini erreichte dort +87 und bekam 3472. Das ergibt rund 3465.
- **Schaetzung heute: rund 3450 bis 3510, grosse Unsicherheit (3420 bis 3550).** Das deckt sich mit der Prognose 3450-3500.
- Mit den Massnahmen erwarte ich +10 bis +40 im Selbstvergleich, nach aussen weniger. 3600 bleibt bis zum Abend unwahrscheinlich.
