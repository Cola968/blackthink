# G4 und G5: parallele Generationen mit Ram (Auftrag des Besitzers, 30.12. nachmittags)
Abstimmung: Issue 57, Nachricht BT-CLAUDE-20261230T1515Z-G4G5. Stufe D hochgeladen 15:55 (4.412.156 Prüfsummen). Ram hat 16:03 geantwortet.

| | G4 | G5 |
|---|---|---|
| Lehrer | G3-E04 | G4, falls es G3 bei 5+0,05 und 20+0,2 schlägt; sonst G3-E04 |
| Lokale Daten | Nacht 30./31.12., 5 Worker, 3.000 weich / 24.000 hart | Nacht 31.12./01.01. |
| Rams Daten | alles Freigegebene bis 31.12. 08:30 | alles Freigegebene bis 01.01. 08:30 |
| Training | ab 31.12. 09:20 | ab 01.01. 09:20, Einfrieren rund 14:00 |

## Regeln
- Nur eigene Labels (Suchwert, lambda 0). Rams Zeilen kommen erst nach geschlossenem Holdout-Tor und eigener Prüfung ins Training; bis dahin 0 Zeilen.
- Beide Quellen werden mit derselben Vereinigung gefiltert: Stufen A, B, C, exclude-all.hex, Ergänzung 29.12., Stufe D, Rams zusätzliche Sätze.
- Doppelte Stellungen (kanonisch) werden beim Zusammenführen entfernt; bei Kollision gilt das Label mit mehr Knoten.
- Vergleich: gleiches Training mit und ohne Rams Daten, damit ihr Beitrag messbar ist.
- Fehlen Rams Daten am Stichtag, startet das Training trotzdem mit den lokalen.
## Holdout-Tor
- Testsatz vom 23.12.: nur geplant; Bericht vom 23.12. nennt 0 Datendateien und keine Auswahl; Ordner nicht vorhanden; keine Auswertung gefunden.
- Stufe D (handover-g4/build_d.py): weitergespielte Kalibrierung, Matches ab 29.12. 22:00, Diagnosestellungen, eigene Prüfdateien. Nur Prüfsummen.
- Rest: Partien früherer Matches, deren Dateien es nicht mehr gibt. Entscheidung des Besitzers nötig.

## Freigabe des Besitzers (30.12., rund 16:00, wörtlich)
> Ja, du darfst Rams Daten nach erfolgreicher Filterung und deiner unabhängigen Qualitätsprüfung für G4 und G5 freigeben. Dass einige historische Matchdateien nicht mehr vorhanden sind, akzeptiere ich als dokumentiertes Restrisiko.

Voraussetzungen und Stand:
| Voraussetzung | Umsetzung | Stand |
|---|---|---|
| Abgleich mit allen verfügbaren Listen | merge_g4.py: Stufen A-E, exclude-g4.hex, Rams Zusatzliste (exclude-extra/) | Werkzeug getestet, Daten fehlen |
| Deduplizierung lokal und Ram | kanonischer Schlüssel (vier Spiegelungen), gute Labels zuerst, auch gegen den alten Bestand | getestet |
| Labelqualität, Generatorversion, Partieenden | Stichprobe 1.000 Partien nachspielen, Suche wiederholen, Vergleich je Knotenzahl | angefragt |
| Neue Holdouts | je 1 % der Partien neuer Quellen versiegelt (OUT/sealed, erst nach der Netzwahl öffnen) und 1 % Validierung | im Werkzeug |
| Unbenutzte Teststellungen | sealed/openings-g4.epd, -g5.epd (je 3.000), -external.epd (600), Seed 2026123004, gegen Stufen A-D geprüft; Stufe E gesperrt bei uns und Ram | fertig |
| Herkunft und Restrisiko | manifest.json je Paket, diese Datei | laufend |

Rams Zahlen (Meldung 16:03, von mir noch nicht nachgeprüft): 4.789.270 Zeilen in Quarantäne (3.050.335 mit 10.000 Knoten, 1.738.935 mit 20.000), freigegeben 0; rund 197.000 + 113.000 Zeilen je Stunde mit sechs Workern; keine zugesicherte Laufzeit über die jetzige Zuteilung hinaus. LmrLearn und QsChk bleiben hier.
**Restrisiko:** Stellungen aus Matches, deren PGN nicht mehr existiert, können in Rams oder unseren Daten vorkommen. Diese Matches werden nicht mehr als Messung verwendet; künftige Messungen nutzen neue, gesperrte Eröffnungen. Der alte Bestand (pack-all, pack-new) ist gegen die Schlüsselliste und die neuen Holdouts gefiltert, nicht gegen alle Prüfsummenstufen (Stichprobe: 0,5 % Treffer, vor allem eigene Prüfdateien).
**Regel G4:** 5+0,05 und 20+0,2 gegen G3 aus openings-g4.epd, ohne Abbruch nach Zwischenstand, je Eröffnung beide Farben. Prüfsatz `sealed` wird einmal nach der Netzwahl ausgewertet.

## Spezialisierte Datensätze (Auftrag vom 30.12., rund 17:00)
Anlass: thr11 (breiter Bestand) -11,7 ± 13,8 gegen G3; dasselbe Netz nach 9.700 Schritten auf der kleineren G3-Mischung (thr12) +17,8 ± 13,0 (je 800 Partien, 5+0,05). ft2 mit "entschiedenen" Stellungen gestern +21,2 ± 12,8 (früh beendet, nach oben verzerrt).
| Satz | Wer | Inhalt |
|---|---|---|
| L-normal | lokal | r/s/e-Partien, 3.000 Knoten weich, G3-E04 |
| L-schwach (w) | lokal, 62 % der Partien, etwa 40 % der Stellungen | Startstellungen aus eigenen Trainingszeilen: frühes Mittelspiel 35, Freibauern beiderseits 20, 2-3 verkeilte Paare 20, entgegengesetzte Könige 20, Zufall 5 %. Partie endet unter 15 Figuren, daher ist das Ergebnisbyte dieser Dateien ungültig (Training nutzt es nicht) |
| M10, M20 | Ram, 2 + 1 Worker | Mittelspiel-Selfplay mit 10.000 / 20.000 Knoten |
| H40 | Ram, 1 Worker | schwierige eigene Stellungen, neu bewertet mit 40.000 Knoten; 80 % nach größter Abweichung, 20 % zufällig als Kontrolle |
| Endspiele | vorhanden (V1, V2) | gedeckelter Anteil, keine neue Erzeugung; nur 6 % der verlorenen Punkte entstehen spät |
Mischungstest, vorab festgelegt: (A) L-normal, (B) A + L-schwach, (C) A + M10/M20/V2, (D) alles mit H40 und gedeckelten Endspielen. Gleicher Start, gleiche Schritte, je 800 Partien gegen G3; die besten zwei je 2.000 Partien aus den unbenutzten G4-Eröffnungen. Der erste Durchgang wählt aus und ist deshalb nach oben verzerrt; gewertet wird der zweite.
Erwartung (Schätzung, kein Messwert): +10 bis +30 intern, extern eher +5 bis +20.
Knotenzahl allein: 10.000 gegen 2.500 bei gleicher Menge früher +5,3 [-3,6, +14,3], nicht gesichert.
bt_gen9 geprüft: 28.039 und 27.846 Stellungen; Partieprüfung am ersten Lauf (3 Partien, 209 Zeilen, 0 Probleme, 1.420 Stichproben, 0 auf der Sperrliste).

## Suchstellungen als eigener Datensatz (30.12., 21:40, Hinweis aus der vom Besitzer geschickten ChatGPT-Analyse)
**L-Suche (t):** Bei 12 % der Partiezüge wird aus allen Stellungen, die das Netz in dieser Suche bewertet hat, eine gleichverteilt gezogen und mit demselben Budget (3.000 Knoten weich, Tabellen bleiben) eigens gesucht. Nur ruhige Stellungen ohne Schach. Kein Partieergebnis, das Ergebnisbyte ist ungültig. Probe: 8,9 % aller Zeilen, Median |Bewertung| 319 (w-Dateien 118), 33 % über 600; 150 Stellungen gegen 60.000 Knoten: Zusammenhang 0,985, 0 ungültige Stellungen. bt_gen10, Nachtauftrag 910 umgestellt.
**Test, vorab festgelegt:** Arm E = beste Mischung aus A-D, davon 10 % durch t-Zeilen ersetzt; gleicher Start, gleiche Schritte. Entscheidung nur durch Partien: 800 gegen den Arm ohne t-Zeilen, bei Vorteil 2.000 aus unbenutzten Eröffnungen. Der Prüffehler auf Partiestellungen darf dabei schlechter werden.

**Verschärft nach Einwänden des Besitzers (30.12., 21:50):**
1. **Grobe Fehler statt Korrelation** (label_tail.py; Fehler in Erwartungspunkten gegen 40.000 Knoten, große Abweichungen zusätzlich gegen 320.000; eigene Suche als Vergleich, nicht als Wahrheit). Anteil über 0,25: t 5 von 700 (0,7 %), r 0 von 350, w 3 von 350 (0,9 %). Über 0,40: t 2, r 0, w 1. Mittlerer Fehler t 0,034, r 0,036, w 0,040. Suchstellungen haben also vereinzelt grobe Fehler, ein Unterschied zu normalen Zeilen ist bei dieser Stichprobe nicht gesichert. Morgen mit mehreren tausend Zeilen der Nacht wiederholen. **Regel:** Ist der Anteil über 0,25 bei t mehr als doppelt so hoch wie bei r+s und der Unterschied gesichert, werden die t-Zeilen vor dem Training mit 20.000 Knoten neu bewertet oder nicht verwendet.
2. **Gleiche Bedingungen für Arm E:** exakt gleiche Zeilenzahl (10 % zufällig entfernt und durch gleich viele t-Zeilen ersetzt, nicht hinzugefügt), gleiches Startnetz, gleiche Schritte, Losgröße, Lernrate und Validierung. Je Variante zwei Zufallsstarts, damit ein glücklicher Lauf nicht entscheidet.
3. **Geschützte Stellungen:** Der Generator kennt nur die 368.972 genauen Schlüssel. Gegen die vollständigen Listen A-F (22,0 Mio. Prüfsummen, alle Spiegelungen) treffen im Probelauf t 1,3 %, r 2,5 %, s 2,1 %, w 0 % der Zeilen; Gegenprobe 2.000 von 2.000 erkannt. Diese Zeilen müssen vor dem Training raus: alle neuen Quellen laufen in merge_g4.py als `full`, und nach dem Zusammenführen folgt eine zweite, getrennte Prüfung des fertigen Pakets mit Pflicht zu 0 Treffern. Ohne dieses Ergebnis kein Training.
4. **Fehler gefunden und behoben (21:51):** Zwei der gröbsten t-Ausreißer hatten das Label 0 bei klar gewonnener Stellung. Wahrscheinliche Ursache: 50-Züge-Zähler und Remiswerte aus der umgebenden Suche, die das Netz nicht sehen kann. bt_gen11 zählt ab null und sucht mit eigenen, geleerten Tabellen. Labels um 0 trotz Materialunterschied ab 3: 0,27 % (7 von 2.579) -> 0,04 % (1 von 2.392). Übrige grobe Fehler unverändert (4 von 700 über 0,25), das sind taktisch schwere Stellungen für 3.000 Knoten. Nachtauftrag 910 nutzt bt_gen11.

## Teacher-Versuch (Vorschlag des Besitzers, 30.12., 21:55; Regeln vorab)
Vorwissen: 10.000 gegen 2.500 Knoten bei gleicher Menge +5,3 [-3,6, +14,3]; Labelfehler gegen 200.000 Knoten (1e-6, quadratisch) 5.000: 2.427, 10.000: 2.021, 40.000: 1.227; ein Drittel auf 10.000 vertieft nur 2.349. H40 mit leeren Tabellen nicht besser als alte Labels. Der große Gewinn vom 29.12. (+63,7 ± 17,8, früh beendet) kam aus 27 Mio. neuen Stellungen mit 5.000 Knoten, nicht aus tieferen Labels.
**Arme, gleiche Stellungen:** A G3 mit 10.000; B thr12 mit 10.000; C adaptiv 10.000 bis 200.000 (tiefer bei Zugwechsel oder Sprung über 0,05 Erwartungspunkte); D G3 und thr12 mit je 10.000, bei Abweichung über 0,05 beide mit 100.000, sonst Mittelwert.
**Stufe 1 (31.12., nach der Fehleranalyse, rund 10-15 Minuten):** 1.000 frische Stellungen, Vergleich mit zwei tiefen Suchen (G3 und thr12, je 2 Mio. Knoten). Gewertet nur, wo beide sich einig sind; Rest getrennt ausgewiesen. Messgrößen: mittlerer Fehler, Anteil über 0,25, Knoten je Label. Weitergeführt wird ein Arm nur, wenn er bei gleichen Kosten besser ist als A mit entsprechend mehr Knoten.
**Stufe 2:** A gegen den besten Arm, gleiche Stellungen (Ziel 5 Mio.), gleiches Startnetz, gleiche Schritte, je zwei Zufallsstarts, dann Partien. Frühestens Nacht 31.12./01.01., Ergebnis für G5.
**Grenze:** Mehr Knoten beheben Suchfehler, nicht das, was alle eigenen Netze gleich falsch sehen. Dafür ist nur das wirkliche Partieergebnis unabhängig: Zusatzarm mit 10-20 % Ergebnisanteil (lam) auf den Zeilen mit gültigem Ergebnis.
**SPSA:** erst nach Festlegung des Netzes. Zwei frühere Runden auf neuen Netzen brachten zusammen +4,5 ± 8,2.

## Teacher experiment, additions (30.12. late evening, before any result)
- Arm M: mean of the G3 and thr12 scores (same position, same total nodes as arm A, half each). Errors the two nets do not share are averaged out; shared ones remain.
- The judge of stage 1 (deep searches of our own nets) cannot see blind spots shared by all our nets. Stage 1 therefore also reports, on validation games with a valid result only, how well each arm predicts the game result (log loss, by game, not by row).
- G5 or later, not before 02.01.: a larger, slower teacher net that never has to play (no speed limit), trained on own data plus 10-20 % game results; the small playing net learns from it. Only if stage 1 or the lam arm shows that label quality is worth it.

## Teacher XL (owner's proposal 31.12., first planned after the campaign; owner's order of 31.12., 00:05: starts NOW, G4 keeps priority -> xl/TEACHER-XL.md)
Idea: H1536-H2048 teacher with costlier features (pawn, attack), knowledge transferred to a compact playing net; its games feed the next teacher.
Gates, cheapest first, stop at the first failure:
1. Same data, same steps: XL vs playing-size net on sealed validation, incl. log loss against game results. A bigger net that only copies G3's labels better is no progress.
2. Memory (12 GB), training time at 100 W, positions/h when labelling.
3. Labels at EQUAL COMPUTE: XL with fewer nodes vs current net with more nodes.
4. Two equal playing nets, same positions/steps/seeds, labels XL vs current -> games against G3, then external.
Pawn and attack features one at a time. Own data only.

## G4 build, fixed 31.12. 08:44 before any G4 result
- Ram's final delivery (31.12. 01:03): all SHA-256 ok. Final union 30,402,930 digests (contains tier F) and 4,237 held game ids are in exclude-extra/. Small test with 533,774 rows: 0 protected rows left, result byte unknown in every w and t row.
- One merge for all arms (g4_build.py -> pack-g4, arms = linked files), so duplicates are decided once. The old training rows (pack-g3) now pass the full check too; about 1.5 % of the sampled rows go out.
- **Arms:** A = pack-g3 + night r/s/e; B = A + w; C = A + Ram middlegames (V1, V2, M; cap 16 % over 600) x3; D = B + Ram middlegames x3 + H40 x3 + at most 800,000 endgame rows.
- **Two changes to the earlier plan:** (1) Ram's middlegames are about 2.4 M rows, 3 % of the pack. Counted once, no match could show an effect, so they count three times. (2) No separate match OLD against H40: 72,913 rows are 0.1 % of the pack; Ram's own measurement found no better labels. H40 is only part of D.
- Same start (thr11/ema-02, as thr12), 9,700 steps, lr 2e-4, reg 0.0004, seed 1. thr12 (same recipe on pack-g3 alone) is therefore a fifth comparison. Same steps on larger packs = fewer repeats per row (thr12 3.0, A about 2.0).
- Gate before training: g4_build.py passes, label_all.py shows no kind with clearly worse labels, then pack-g4/RELEASED.txt by hand.
- Ram's review of the result lock: five points, all accepted; the lock stays closed (WDL-AUDIT.md).

## G4 training release (31.12. 09:37)
| Condition | Result |
|---|---|
| All exclusion lists (A-F, Ram's union, 4,237 held games) | 101,790,272 training rows, 0 protected (second, separate check) |
| Duplicates local / Ram / old | removed in one merge |
| Label quality, share of errors > 0.25 (reference 40,000 / 320,000 nodes, own engine) | r 0.5 %, s 0.7 %, w 0.9 %, **t 1.4 %**; Ram middlegames 0.4 %, endgames 0.1 %, H40 0.3 % (4,000 rows each, Ram 2,000) |
| Generator, games | night: 5,543 games replayed, 0 real problems; Ram V2: 1,000 games, 16 reproduced exactly (30.12.); V1 and M: only label samples by me, game check is his report |
| New holdouts | 500,355 rows sealed, 1,038,381 validation |
| Unused openings | sealed/openings-g4.epd |
| Remaining risk | games of old matches whose files no longer exist (accepted by the owner) |
**Decision: A-D released, search scores only.** Manifest sha256 7dfa89b4e44b209f5d6e0940f5d28a900c6e885fc50750870a21ebe51aa2c6a1.
**t rows not released:** 55 of 4,000 against 48 of 8,000 for r+s, 2.3 times as often and significant (z about 4.3), so the rule of 30.12. applies: search them again with 20,000 nodes (about 2 h of the whole CPU) or leave them out. Not today, G4 matches come first; arm E waits.
