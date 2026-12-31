# Datenerzeugung auf vielen Kernen (Entwurf, 31.12.2026; nichts gemietet, nichts auf EPYC gemessen)
Ziel: 180-360 vCPUs, z. B. AMD EPYC Turin. Angaben zur Hardware sind Allgemeinwissen und vor jeder Miete am konkreten Angebot zu prüfen: Zen 5 hat meist 8 Kerne je 32 MB L3, Zen 5c 16 Kerne je 32 MB L3; ein vCPU ist oft nur ein halber Kern (SMT).

## Was der Generator heute macht (Quelltext geprüft)
| Teil | Zustand | Folge bei vielen Kernen |
|---|---|---|
| Suchfäden | unabhängig, keine gemeinsame Suchtabelle, eigene Tabelle 8 MB je Faden | skaliert gut, aber 16 x 8 MB passen nicht in 32 MB L3 |
| Netz | ein gemeinsamer Lesespeicher je Prozess (rund 11 MB) | über Sockelgrenzen langsam; eine Kopie je NUMA-Knoten nötig |
| Doppelte Stellungen | gemeinsame Bitliste 512 MB, ein zufälliger Zugriff je gespeicherter Zeile | selten genug, aber je Prozess 512 MB; bei vielen Prozessen Größe einstellbar machen |
| Schreiben | eine Sperre je fertiger Partie | bei einigen Partien je Sekunde und Faden ohne Bedeutung |
| Knotenprüfung | ein Vergleich je Knoten | nicht unter den teuren Stellen des Profils |

## Bauplan
1. **Ein Prozess je L3-Gruppe** (8 oder 16 vCPUs), fest an diese Kerne und den nächsten Speicher gebunden (Linux: numactl/taskset). Dadurch eigene Netzkopie, kurze Wege, kein Sockelverkehr. Kein Prozess wartet auf einen anderen.
2. **Eigener Startwert und eigene Dateien** je Prozess, 30-Minuten-Abschnitte mit sauberem Dateiende (GEN_MINUTES vorhanden). Abbruch kostet höchstens den laufenden Abschnitt.
3. **Doppelte erst beim Zusammenführen** entfernen, dort laufen auch Ausschlusslisten und Prüfsummen. Geschützte Stellungen bleiben schon im Generator gesperrt.
4. **Kleinere Suchtabelle** je Faden, falls der Test hier keinen Qualitätsverlust zeigt (GEN_HASH).
5. **Übersetzung für Zen 5** mit eigenem Laufzeitprofil; AVX-512/VNNI erst nach Messung. Auf dem 5700X war eine Spezialversion nicht schneller.

## Messplan vor jeder größeren Miete (nur nach Freigabe)
- 10 Minuten je Stufe: 1, 8, 16, 32, 64 Fäden, dann volle Maschine; Zeilen je vCPU-Stunde und Knoten je Sekunde. Abbruch, wenn die volle Maschine unter 80 % der Einzelleistung je Faden bleibt.
- Identitätsprobe: gleicher Startwert ergibt dieselben Zeilen wie hier.
- Kosten je Million **verwendbarer** Zeilen statt je vCPU-Stunde vergleichen, auch gegen die eigene CPU (Strom).
- Nur nötige Dateien hochladen: Generator, ein eigenes Netz, Ausschlussliste als Schlüssel, Startstellungen. Bedingungen des Anbieters vorher lesen wie bei Kaggle.
- Zeitmatches nie über verschiedene Maschinen mischen.
