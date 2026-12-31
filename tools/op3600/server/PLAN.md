# CPU-Server mit 180 vCPUs: Vorbereitung (31.12.2026). Nichts gebucht.
Auftrag: erst nach positivem externen G4-Ergebnis; Höchstbudget **12 € einschließlich aller Nebenkosten**; Buchung nur nach endgültiger Freigabe des Eigentümers.

## Bedingungen vor der Freigabefrage
1. Extern G4-D gegen G3: untere Grenze des 95-%-Bereichs über 0. Ist nur der Mittelwert positiv, wird das so gesagt und keine Buchung empfohlen.
2. Linux-Version läuft hier: baut, besteht check_gen/check_moves, liefert bei gleichem Startwert dieselben Zeilen wie die Windows-Version (Abweichungen werden erklärt). Test in WSL erst NACH dem externen Match (WSL lässt sich nicht auf Kern 0 binden).
3. Anbieterbedingungen gelesen (gleicher Maßstab wie bei Kaggle), Live-Preis samt Steuer und Kontingent geprüft.

## Angebote (Drittanbieter-Übersicht sparecores.com, 31.12.; vor Buchung neu prüfen)
| Maschine | CPU | Spot je Stunde, ohne Steuer | regulär |
|---|---|---|---|
| Google c3d-highcpu-180 Belgien | EPYC 9B14 (Genoa, **nicht Turin**) | 2,28 $ | 7,40 $ |
| dieselbe, Niederlande | " | 4,23 $ | 7,06 $ |
| dieselbe, Frankfurt | " | 4,72 $ | 7,93 $ |
| Google c4d-highcpu-192 | Turin | rund 3,3-4,5 $ (Übersichten, teils älter) | nicht geprüft |

180 vCPUs sind 90 echte Kerne. Spot kann jederzeit abgeschaltet werden.
**Hürde:** Ein Konto mit Testguthaben darf laut Google keine Kontingenterhöhung beantragen; auch ein bezahltes Konto braucht ein ausreichendes CPU-Kontingent.

## Budgetrechnung (vorsichtig 1 $ = 1 €, 19 % Steuer angenommen)
Reserve 2,00 € für Datenträger, Netzadresse, ausgehende Daten (0,12 $ je GiB) und Rundung. Es bleiben 10 € Rechenzeit: Belgien 2,71 €/h = 3,6 h, Niederlande 5,04 €/h = 1,9 h. Regulärer Preis (rund 8,8 €/h): nicht sinnvoll.
**Sicherung:** Höchstlaufzeit beim Anlegen setzen, danach Maschine und Datenträger automatisch löschen; zusätzlich fährt die Maschine selbst herunter. Budgetwarnungen allein stoppen nichts.

## Benchmarkstunde (server/bench.py)
Zehn Stufen zu 4 Minuten: ein Faden; ein Kern mit beiden Fäden; eine Cache-Gruppe ohne/mit Doppelfäden; alle Kerne ohne/mit Doppelfäden; kleine Suchtabelle; ein Prozess über alles (Kontrolle für Speicherwege); Turbo-Einstellung; Wiederholung (Streuung).
Ausgabe je Stufe: Zeilen je Stunde und Faden, Knoten je Sekunde, Anteil der Einzelleistung, Dollar je Million Zeilen, Datenmenge, Cache-Zähler (falls freigegeben). Die Zeilen sind Messmaterial und werden gelöscht.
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

## Zum Server gehen nur
Generatorquelltext, Netz G4-D, Ausschlussschlüssel (keine lesbaren Stellungen), Startstellungen. Keine Zugangsdaten, keine Prüfsätze, keine PGNs.
