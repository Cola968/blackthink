# CPU-Server mit 180 vCPUs: Vorbereitung (31.12.2026). Nichts gebucht.
Auftrag: erst nach positivem externen G4-Ergebnis; Höchstbudget **12 € einschließlich aller Nebenkosten**; Buchung nur nach endgültiger Freigabe des Eigentümers.

## Bedingungen vor der Freigabefrage
1. Extern G4-D gegen G3: untere Grenze des 95-%-Bereichs über 0. Ist nur der Mittelwert positiv, wird das so gesagt und keine Buchung empfohlen.
2. Linux-Version läuft hier: baut, besteht check_gen/check_moves, liefert bei gleichem Startwert dieselben Zeilen wie die Windows-Version (Abweichungen werden erklärt). Test in WSL erst NACH dem externen Match (WSL lässt sich nicht auf Kern 0 binden).
3. Anbieterbedingungen gelesen (gleicher Maßstab wie bei Kaggle), Live-Preis samt Steuer und Kontingent geprüft.

## Angebote (geprüft 31.12. 14:50; Umrechnung 1 $ = 0,918 € wie in Verdas eigenen Preisen; 19 % Steuer angenommen; vor Buchung neu prüfen)
| | Verda 180 Spot | Verda 180 regulär | Verda 360 Spot | Google c3d-180 Spot (Belgien) | Digital Frontier Edge regulär |
|---|---|---|---|---|---|
| CPU | **EPYC Turin 9655** | Turin 9655 | Turin 9655 | EPYC 9B14 Genoa | nicht genannt |
| Netto je Stunde | **0,7931 €** | 1,983 € | 1,586 € | 2,28 $ | rund 4,76 $ (90 Kerne + 64 GB) |
| Mit Steuer | 0,94 € | 2,36 € | 1,89 € | 2,49 € | 5,20 € |
| Stunden bei 10 € | **rund 10** | rund 4 | rund 5 | rund 4 | rund 1,9 |
| Speicher | 0,20 $ je GiB und Monat (100 GiB: 0,03 $/h) | gleich | gleich | nicht geprüft | 0,13-0,33 $ je GiB und Monat |
| Mindestaufladung | Karte: **nicht veröffentlicht**; Vertrag erlaubt ein Mindestguthaben | gleich | gleich | keine Aufladung, aber Kontingent | keine genannt, Ausweisprüfung nötig |
| Unterbrechung | **jederzeit ohne Warnung** | nein | jederzeit | jederzeit, 30 s laut Digital Frontier | nein |
| Verfügbarkeit | nur mit Konto sichtbar | gleich | gleich | nur mit Konto | 90 Kerne nicht bestätigt |
Digital Frontier Spot: Versteigerung, ab 0,004 $ je Kern und Stunde (90 Kerne ab 0,36 $/h, Speicher und Datenverkehr enthalten), echter Preis erst nach Gebot; Container, teils fremde Anbieter; CPU-Typ unbekannt. Nur zweite Wahl.
**Wahl: Verda 180 Spot, Rückfall Verda 180 regulär (keine Unterbrechung, bleibt im Budget).** 360 erst, wenn die Skalierung bei 180 stimmt.

## Verda: was vor einer Zahlung zu beachten ist
- Prepaid in 10-Minuten-Schritten. **Unbenutztes Guthaben wird laut Vertrag nicht erstattet** (nur gesetzliche Ausnahmen). Also höchstens 12 € einschließlich Steuer aufladen; verlangt die Seite mehr: abbrechen.
- **Automatisches Aufladen aus.** Bei Guthaben null werden Maschine und Datenträger gelöscht: das ist die harte Kostengrenze, aber auch Datenverlust. Ergebnisse deshalb laufend herunterladen.
- **Ausgeschaltete Maschinen kosten weiter**, und beim Löschen ist der Datenträger nicht automatisch angehakt. Beides ausdrücklich löschen.
- Kontingent für 180 vCPUs beim neuen Konto unbekannt; Erhöhung wird meist innerhalb eines Werktags geprüft (Feiertag beachten).
- Datenverkehr und öffentliche Adresse: kein Preis gefunden, offen.
- **Kundendaten (Klausel 9.1/9.2, im Original gelesen):** Eigentum bleibt beim Kunden. Lizenz nicht ausschließlich, nicht übertragbar, zum Erbringen des Dienstes, aber auch für "any requirements ancillary to the provision of the Service (including any data analytics and service modelling specified in the Service Description)", ohne erheblichen Nachteil für den Kunden. Der Satz "does not use Input, Output or Customer Models to train any AI Model" steht nur in Anhang 5 für die KI-Dienste. **Damit ist der Maßstab "nur für den Betrieb nötig" nicht vollständig erfüllt**; deutlich enger als bei Kaggle ist sie trotzdem. Entscheidung des Eigentümers.
- Gegenmaßnahme: Quelltext bleibt hier. Hochgeladen werden nur das fertige Programm, Netz G4-D, Ausschlussschlüssel und Startstellungen.

## Benchmarkstunde (server/bench.py)
Zehn Stufen zu 4 Minuten: ein Faden; ein Kern mit beiden Fäden; eine Cache-Gruppe ohne/mit Doppelfäden; alle Kerne ohne/mit Doppelfäden; kleine Suchtabelle; ein Prozess über alles (Kontrolle für Speicherwege); Turbo-Einstellung; Wiederholung (Streuung).
Ausgabe je Stufe: Zeilen je Stunde und Faden, Knoten je Sekunde, Anteil der Einzelleistung, Kosten je Million Zeilen einschließlich Steuer und Speicher, Anteil doppelter Zeilen zwischen den Prozessen, Datenmenge, Cache-Zähler (falls freigegeben). Die Zeilen sind Messmaterial und werden gelöscht.
Endkosten je Million = (Rechenzeit + Nebenkosten + Steuer) / Zeilen, die Ausschlusslisten, Filter und Doppelte überstehen.
**Weiter nur, wenn** mindestens 25 Mio. Zeilen je Stunde erreicht werden und keine Stufe Fehler zeigt. Sonst löschen.
Schätzung, nicht gemessen: 180 Fäden x 320 Tsd. x 0,5-0,8 = 29-46 Mio. Zeilen je Stunde (heutige Einstellung).

## Versuche danach (gleichzeitig, feste Kerngruppen, feste Knoten statt Zeit)
| Arm | Anteil | Zweck | Entscheidung |
|---|---|---|---|
| R: reguläre Produktion, weich 3.000 | 42 % | G5 braucht frische G4-Daten; einziger Arm, der direkt in G5 darf | übliche Prüfungen |
| T: Turbo-60-Kandidat | 42 %, gleiche CPU-Zeit wie R | Hauptfrage mit viel mehr Zeilen als in einer Nacht; Ordner getrennt und gesperrt | Netz gegen Netz, 800 Partien, dann 2.000 frische |
| E: Elite Data, klein | 16 % | zufällige eigene R-Zeilen mit rund 40.000 Knoten neu bewertet; dieselben Zeilen mit normalem Label sind die Kontrolle. Trennt "bessere Labels" von "andere Stellungen" | nur ausbauen, wenn das Netz auf gleichen Zeilen stärker ist |

"Elite Data" ist bisher nirgends definiert; die Zeile oben ist unsere Auslegung.
Keine Zeitpartien auf dem Server. Suchversuche mit festen Knoten nur, wenn bis dahin ein geprüftes Linux-Matchprogramm da ist. Mehr Arme könnten wir hier nicht auswerten (Training und Matches brauchen GPU und CPU).

## Zum Server gehen nur (berichtigt 31.12. 16:20)
Fertige Programme (kein Quelltext), Netz G4-D, eigene Startstellungen, ein Ausschnitt des öffentlichen Eröffnungsbuchs, Ablaufskripte. **Die Ausschlussliste geht NICHT mit:** sie enthält die geschützten Stellungen lesbar (25 Byte je Stellung = Figuren und Seite am Zug); die frühere Angabe "Schlüssel, keine lesbaren Stellungen" war falsch. Auf dem Server liegt nur eine Platzhalterzeile. Der Abgleich mit allen Ausschlusslisten findet ausschließlich hier beim Zusammenführen statt (Pflicht vor jeder Nutzung). Keine Zugangsdaten, keine Prüfsätze, keine PGNs.

## Anbieterunabhängig
bench.py nutzt nur erlaubte CPUs, erkennt versteckte Cache-Angaben (dann feste 8er-Gruppen je Speicherknoten), meldet Container-Grenzen und setzt nach einer Unterbrechung bei der nächsten Stufe fort. test_layout.py prüft sechs nachgestellte Maschinen (bestanden). Echter Linux-Lauf steht noch aus.

## Nachtrag 31.12. 15:55: Server auch für Matches und Suchabstimmung (Vorschlag, ersetzt "Keine Zeitpartien auf dem Server")
Zeitpartien sind dort gültig, wenn beide Seiten auf derselben Maschine spielen, ein Faden je echtem Kern, nichts anderes nebenher; sie werden nie mit Partien von hier zusammengezählt. Hier: 2.000 Partien 5+0,05 in 41 Minuten mit 12 gleichzeitigen Partien (+-8,6 Elo). Mit 90 Kernen rechnerisch rund 22.000 Partien je Stunde (+-2,6 Elo), nicht gemessen.
Reihenfolge nach der Benchmarkstunde: (1) SPSA der Suchwerte für das neue Netz, (2) Matches kleiner Suchänderungen wie PruneRed, (3) Daten R/T/E auf der restlichen Zeit. Bestätigung und externer Vergleich bleiben auf dem PC des Eigentümers.
Nötig: Linux-Bau der Engine (nur Programm, kein Quelltext), Linux-Matchprogramm, Probe hier in WSL nach dem externen Match. Gleichmäßigkeit der Kerne im Benchmark prüfen: Engine gegen sich selbst, erwartet 0, keine Zeitüberschreitungen.
