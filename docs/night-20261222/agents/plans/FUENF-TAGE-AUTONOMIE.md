# Fünf-Tage-Autonomie: Bestand, Lücken, Abnahme

Stand 23.12.2026. **Nicht aktiviert und durch dieses Dokument nicht aktivieren.** Grundlage: nur gelesener Code, nichts ausgeführt. Pfade relativ zu `W`.

## 1. Vorhanden

| Baustein | Leistet laut Code |
|---|---|
| `bt-nr\tools\n7_autopilot.py` | Warteschlange mit `needs`, max. 4 Jobs, 2 Versuche, Halt nach 3 Fehlern in Folge, Übernahme laufender Jobs nach Neustart des Supervisors, Stillstand/Zeitgrenze, GPU 80/72/83 C, Disk 20/10 GB, RAM/Commit, WHEA, STATUS.md |
| `n7_leased.py` + `n6_leases.py` | Ressourcen-Leases, Checkpoint-Prüfung mit Rückfall, Sicherung alle 10 min, Powerlimit-Prüfung |
| `n7_gpu_guard.py` | Vorprüfung; Pause bei Lüfter > 38 % (10 s), >= 70 C, > 900 MHz, > 100 W, Messausfall; Sperre bis der Besitzer sie löscht |
| `n6_gen2_scheduler.py` | startet den Autopiloten neu, solange `auto\AWAY_24H` gültig ist und `autopilot\EXIT` fehlt |
| Realtest `gen2-run\autopilot-realtest\test.log` | 22.12. 18:03 PASS: Supervisor-Abbruch, Job-Abbruch, Trainingswiederaufnahme (vor der GPU-Sperre von 22:51; Zusammenspiel mit dem heutigen Wächter daraus nicht belegt) |
| `gen2-run\autopilot\queue.pending.jsonl` | 8 Jobs (Training C/D, Matches B/C/D, Testsatz 2x, Kalibrierung) |

`n7_night_monitor.py` überwacht den **Nachtläufer** (`n7_pipeline.py`), nicht den Autopiloten.

## 2. Lücken

### Blocker (vor jeder Aktivierung)
1. **Warteschlange verklemmt.** `df-match-B/C/D` brauchen `df-train-A` (B auch `df-train-B`); beide Jobs stehen nicht mehr in der Queue. Ein unbekannter `needs`-Eintrag bleibt für immer `queued`, ohne Meldung. Damit starten auch die Matches und `calib-max-a2` nie.
2. **GPU ohne Freigabe blockiert CPU-Arbeit.** Die Sperre ist gesetzt. `calib-max-a2` (reine CPU) hängt an den GPU-Trainings C/D.
3. **Wartezeit an der GPU-Sperre zählt als Laufzeit.** Wird die Sperre nach dem Jobstart gesetzt oder das Powerlimit falsch, wartet `acquire()` ohne Ticket; `waiting_for_lease` erkennt nur Tickets. Nach `timeout_h` (6 h) wird der Job beendet, zweimal, dann `failed`.
4. **Kalibrierung meldet "done", obwohl unvollständig.** `n7_max_calib.py` endet nach 14 h Gesamtzeit (einschließlich Warten auf fremde Prozesse) mit Code 0.
5. **Queue deckt fünf Tage nicht ab.** Die Arbeit ist weit kürzer; für E2/E3/E5-E8/E11 fehlen laut Roadmap Skripte (E2 inzwischen über `n7_max_calib.py` angelegt, nicht geprüft).

### Robustheit
6. `jobs()` liest ohne Prüfung: eine kaputte Zeile lässt jeden Schritt scheitern, laufende Jobs werden dann weder beaufsichtigt noch abgeschlossen.
7. `alive()` ruft PowerShell ohne Zeitlimit; ein Hänger blockiert die ganze Schleife samt Temperaturschutz. `whea_since` meldet bei Fehler 0 (offen statt sicher) und sieht nur Ereignisse seit dem letzten Supervisor-Start.
8. Stirbt der Wrapper, aber nicht seine Kinder, gilt der Job als weg und kann **doppelt** laufen (Prozessbaum wird bei `recover` nicht geprüft). Hypothese, testen.
9. Heartbeat-Datei in `calib-max-a2` (alle 20 s) und `watch` verdecken einen hängenden `sprt.py`; nur `timeout_h` 24 greift.
10. "Gates" sind nur Exit-Codes: ein negatives Matchergebnis endet mit 0, abhängige Jobs laufen trotzdem. Keine vorab festgelegten Folgeentscheidungen.
11. Einfrieren des Prozessbaums (80 C oder Powerlimit) friert auch den Wächter ein; sein Totmann (> 10 s) kann nach dem Fortsetzen fälschlich sperren. Hypothese, testen.
12. `STOP` verhindert nur neue Starts; `EXIT` beendet den Supervisor, Jobs laufen ohne Aufsicht weiter; eine liegengebliebene `EXIT`-Datei beendet den nächsten Start nach einem Schritt (der noch Jobs starten kann).
13. `auto\PAUSE`, `SILENT`, `OWNER_QUIET` wertet der Autopilot nicht aus.
14. Bei knappem RAM werden nur neue Starts verhindert; das laut Roadmap vorgesehene Anhalten des jüngsten Jobs fehlt.

### Betrieb
15. **Nachtlücke:** Mit `AWAY_24H` pausiert der Nachtläufer. Der Nachtmonitor kennt `AWAY_24H` nicht; bei offener Nachtqueue kann er den schlafenden Läufer als untätig beenden und bis zu dreimal neu starten. Vor Aktivierung `n7\night-monitor\STOP` und Nachtqueue klären.
16. Niemand wird benachrichtigt (Halt, `failed`, GPU-Sperre stehen nur in lokalen Dateien). Siehe REMOTE-MONITORING.md.
17. Neustart (Windows Update): nichts läuft bis zur Anmeldung; 900-MHz- und 100-W-Grenzen können verloren sein und brauchen den Besitzer als Administrator. GPU-Arbeit ist dann bis zu seiner Rückkehr aus.
18. Zwei alte N4-Anmeldeaufgaben könnten nach Neustart eigene Jobs ohne diese Prüfungen starten (Roadmap, offen). Dass die Scheduler-Aufgabe selbst nach Neustart startet, ist nicht geprüft.

## 3. Empfohlene Reparaturen (kein Code geändert)
Queue beim Laden validieren (JSON, eindeutige ids, alle `needs` vorhanden, Skripte existieren), sonst Start verweigern; bereits Erledigtes als `done` mit Nachweisdatei führen; CPU-Jobs von GPU-Jobs entkoppeln; Wartezustand vom Job ausdrücklich melden lassen; Rückgabecode 4 für "unvollständig"; Zeitlimits für alle Unterprozesse; `gate`-Feld (Bedingung auf Ergebnisdatei) je Job; CPU-Ersatzaufgaben am Queue-Ende.

## 4. Abnahmeliste (alles erfüllt, dann entscheidet der Besitzer)

- [ ] Blocker 1-5 behoben; Trockenlauf mit Attrappenjobs: jeder Job erreicht `done` oder ein benanntes Ende
- [ ] Unbekanntes `needs` und kaputte Queue-Zeile werden abgelehnt
- [ ] Geschätzte Queue-Dauer >= 120 h oder Ende bewusst früher akzeptiert
- [ ] GPU: schriftliche Freigabe (Umfang, Dauer) **oder** Queue ohne GPU-Jobs
- [ ] Falls GPU: Wächter-Selbsttest, Wiederaufnahme **unter dem Wächter**, Einfrieren/Fortsetzen ohne Fehlsperre
- [ ] Sperre während laufendem Job: kein Zeitablauf, CPU-Jobs laufen weiter
- [ ] Supervisor-Abbruch, Wrapper-Abbruch (kein Doppellauf), Jobabbruch erneut im Realtest
- [ ] Echter Neustart des PCs: was startet, was nicht (inklusive N4-Aufgaben)
- [ ] `STOP`/Not-Aus dokumentiert und erprobt; alte `EXIT`, `STOP`, `state.json` geprüft
- [ ] Freie Platte gemessen und Bedarf gedeckt; nichts wird gelöscht
- [ ] `AWAY_24H` (from/until, höchstens 7 Tage) vom Besitzer bestätigt; Nachtmonitor/Nachtqueue abgestimmt
- [ ] Keine Netzwerkaktion, Veröffentlichung, Beförderung oder Adminaktion in irgendeinem Job
- [ ] Probelauf 12 h mit anwesendem Besitzer ohne Eingriff
- [ ] Aktivierung ausdrücklich durch den Besitzer (`queue.pending.jsonl` -> `queue.jsonl`, `AWAY_24H`, Start)
