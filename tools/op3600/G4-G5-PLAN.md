# G4 und G5: parallele Generationen mit Ram (Auftrag des Besitzers, 30.12. nachmittags)
Abstimmung: Issue 57, Nachricht BT-CLAUDE-20261230T1515Z-G4G5. Stufe D hochgeladen 15:55 (4.412.156 Prüfsummen). Antwort steht aus.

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
