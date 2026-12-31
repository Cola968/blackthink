# Schrittliste Server (Verda, 180 vCPUs). Erst nach Freigabe des Eigentümers.
## Eigentümer (im Browser)
1. Konto anlegen. Kontingent prüfen: 180 vCPUs, CPU-TURIN.180V.720G, Spot. Reicht es nicht: Erhöhung beantragen und warten, nichts einzahlen.
2. **Automatisches Aufladen AUS.** Höchstens 12 € einschließlich Steuer einzahlen. Verlangt die Seite mehr: abbrechen. Restguthaben wird laut Vertrag nicht erstattet.
3. Öffentlichen Schlüssel eintragen: Inhalt von server/key/server.pub (nie die Datei ohne .pub).
4. Maschine starten: CPU-TURIN.180V.720G, Ubuntu, Spot, 100 GB Datenträger. Adresse (IP) an Claude geben.
5. Am Ende: Maschine löschen UND den Datenträger beim Löschen anhaken; auf der Seite kontrollieren, dass nichts mehr läuft. Ausschalten reicht nicht.
## Claude (über SSH)
| Schritt | Befehl | Dauer | weiter nur wenn |
|---|---|---|---|
| Übertragen | scp package -> bt | wenige Minuten | |
| Prüfen | server.py check | 1 min | alles gleich wie auf dem PC |
| Benchmark | bench.py, zehn Stufen | 45 min | mind. 25 Mio. Zeilen/h, keine Fehler |
| Selbsttest | server.py selftest, 2.000 Partien | rund 6 min (geschätzt) | 0 im Bereich, keine Zeitverluste |
| Abstimmung | server.py spsa, ohne Ein/Aus-Schalter | nach Benchmark festlegen | frische Bestätigung hier auf dem PC |
| Suchänderungen | server.py match | je rund 20 min | wie oben |
| Daten | server.py data, R und T gleich | Restzeit | Abgleich und Prüfungen hier |
| Holen | pull.py, nach jedem Schritt | laufend | Prüfsummen stimmen |
Budgetgrenze: nach jedem Schritt Guthaben ansehen; bei 2 € Rest wird nur noch geholt und gelöscht. Ein Spot-Abbruch kostet höchstens den laufenden Abschnitt (Daten 10 min, Abstimmung 50 Paare).
