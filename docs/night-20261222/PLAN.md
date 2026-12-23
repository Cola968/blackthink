## ERINNERUNG am Morgen

Nachtbetrieb diese Nacht verlängert: Partieende 09:15, Bericht 09:20.

1. In einer Administrator-Konsole die Taktbegrenzung aufheben: `nvidia-smi -i 0 -rgc`
2. Powerlimit prüfen (100 W): `nvidia-smi -i 0 --query-gpu=power.limit --format=csv`
3. GPU-Sperre: Jedes weitere GPU-Training braucht deine Freigabe. Danach gilt der Wächter wieder mit maximal 900 MHz, also vorher neu begrenzen (`nvidia-smi -i 0 -lgc 0,900`), sonst pausiert die Vorprüfung sofort.

## Tagesplan 2026-12-23 (Priorität)

1. Nachtergebnisse auswerten: MAX-A2 30+0.3, H768 v2 (fest/Zeit), Ablationen, beste gegen finale Netze, DataForge B gegen A.
2. Abnahme der Fünf-Tage-Autonomie (Warteschlange testen, dann von dir aktivieren lassen).
3. DataForge C und D (nur mit deiner GPU-Freigabe), danach Vergleiche gegen A.
4. Testsatz fertig erzeugen, auswählen, Überschneidungen prüfen, Manifest mit Prüfsummen.
5. Externe Kalibrierung MAX-A2 in eigenem exklusiven Fenster (ca. 10 h).

## Entwicklungsplan nächste Generationen (nach Evidenz, keine Elo-Zusagen)

| Prio | Maßnahme | Evidenz | Kosten | Prüfung |
|---|---|---|---|---|
| 1 | Beste Epoche auswählen und früh abbrechen | gemessen: A war nach Epoche 1 am besten, Ende rund 7 % schlechter; Rückblick 20 von 70 Läufen > 0,5 % | fast keine | bestes gegen finales Netz in Partien |
| 2 | Weniger Stellungen je Partie, mehr Partien | Audit: 97,8 % Nachbarn derselben Partie, ca. 45 je Partie | mehr Selfplay-CPU | DataForge A bis D |
| 3 | MAX-A2-Suchoptionen übernehmen | gemessen +69,7 Elo bei 10+0.1; 30+0.3 läuft | CPU-Partien | Langzeitbedingung, extern kalibrieren |
| 4 | Ablation der Pruning-Optionen bei Zeitkontrolle | fest: HistPrune und FutLmr tragen messbar bei, andere unklar | CPU-Partien | laufende Ablationen |
| 5 | Lernrate/Warmstart für kleine Datenmengen | Hypothese aus dem Overfitting von A | GPU, kurz | feste Matrix mit Val-Verlust und Partien |
| 6 | Teacher-Qualität (mehr Knoten beim Relabel) | 2500-Knoten-Labels 2,6-mal näher an der Referenz als statische Bewertung; Elo-Effekt mehrerer Knoten ungemessen | CPU hoch | kleiner A/B-Arm |
| 7 | H768, dann H1024 | H768 v2 Val-Verlust nur ca. 0,1 % besser; NPS-Verlust siehe oben | GPU und NPS | nur bei Vorteil unter Zeitkontrolle |
| 8 | CPU-Inferenz und Selfplay-Tempo (PGO, SIMD) | frühere PGO-Builds schneller als Pilotbuild; kein aktuelles Profil | Entwicklungszeit | NPS-Messung, Paritätstest, Partien |

## Subagent-Ergebnisse (nur gelesen und geschrieben, nichts ausgeführt)

Berichte unter gen2-run/n7/agents/: nnue-evolution, search-perf, dataforge-ultra, plans.

Vor Aktivierung der Fünf-Tage-Autonomie zu beheben (aus dem Code gelesen, ungetestet):
1. queue.pending.jsonl blockiert sich: df-match-B/C/D verlangen df-train-A/B, die nicht mehr in der Warteschlange sind.
2. Die CPU-Kalibrierung hängt an GPU-Trainings, die wegen der Sperre nicht starten.
3. Warten an der GPU-Sperre zählt als Laufzeit und endet beim Zeitlimit.
4. n7_max_calib.py meldet auch bei unvollständigem Ende "fertig".
5. Mit AWAY_24H könnte der Nachtmonitor den absichtlich wartenden Nachtläufer neu starten.
