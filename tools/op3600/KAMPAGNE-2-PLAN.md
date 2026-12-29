# Folgekampagne (Freigabe des Eigentuemers 29.12.2026, abends)
Wortlaut: "die weiteren 72 Stunden am Morgen gebe ich dir du entscheidest eigenstaendig was gemacht wird"
- Beginn 30.12.2026 09:20, Ende 02.01.2027 09:20. Inhalt entscheidet Claude selbst.
- NICHT enthalten: Nachtbetrieb. 22:00-09:20 rechnet nichts ohne eigene ausdrueckliche Freigabe je Nacht; auch die Nacht 29./30.12. bleibt frei.
- Unveraendert: 100 W, Temperaturgrenzen, Holdout, eingefrorene Referenzen, kein main, kein Champion-Wechsel, keine Veroeffentlichung, 0 EUR, Roblox hat Vorrang.
- Neue Vergleichsbasis: final/candidate-g3-e04 (eingefroren); alte Referenz bleibt zusaetzlich erhalten.
## Plan
Tag 1 (30.12.): GPU Datenvergleich, gleiches Rezept und gleiche Schrittzahl: alle Daten / nur neue / Mischung mit wenig alten; dazu ein Teil alter Stellungen neu bewertet.
  CPU neue Stellungen (Lehrer g3-e04), dazwischen die Matches. Suche: falsches Fach in qsearch, Tempo, Wiederholungserkennung.
Tag 2 (31.12.): beste Mischung mit allen neuen Daten, H768 und H1024; Suchtests; SPSA der festen Zahlen.
Tag 3 (01.01.): letzte Netze bis mittags, nur Matches, Abschluss gegen g3-Kandidat (feste Partienzahl) und mehrere fremde Engines, Bericht. 02.01. 09:20 Ende.
Pruefungen an Meilensteinen, Zwischenabnahme je Abend. Supervisor: DEADLINE am 30.12. frueh auf 2027-01-02 09:20 setzen, Selbsttest, dann starten.
## Nachtfreigabe (Eigentuemer 29.12. abends: "Ja in der Nacht bis 5", klargestellt: "Nein 5 worker")
- Naechte 30./31.12., 31.12./01.01., 01./02.01., jeweils 22:00-09:20: hoechstens FUENF CPU-Worker, keine GPU. Ersetzt den Satz oben ueber fehlende Nachtfreigabe.
- Die Nacht 29./30.12. ist NICHT freigegeben: NIGHT_CONFIRMED erst am 30.12. tagsueber schreiben.
- Lautstaerke wurde nur mit vier Workern geprueft. Supervisor: Obergrenze in number() und Kopftext von 4 auf 5 (nur wegen dieser Freigabe), Selbsttest ergaenzen; Temperaturgrenzen unveraendert.
- Erwartung: knapp 2,9 Mio./h (aus 2,33 Mio./h mit vier Workern hochgerechnet), bis 33 Mio. je Nacht.

## Ergänzung 29.12. abends: externe Codeprüfung (Stand fabce4df), Name der Kampagne: Operation 3700
Im Code nachgeprüft:
1. `search.cpp`, Abbruch einer unvollständigen Iteration: `res.best` kann neu sein, `res.score` stammt aus der letzten vollständigen Iteration. Der Generator filtert nach `best` (kein Schlagzug) und speichert `score`. Bestätigt, Wirkung unbekannt. **Vor der großen Datenproduktion am Tag 1:** Stichprobe mit Häufigkeit und Abstand zur tiefen Suche (betroffene gegen nicht betroffene Stellungen); nur bei messbarem Nachteil solche Stellungen im Generator weglassen. data4 aus der Nacht hat dieselbe Eigenschaft wie data/data3.
2. `train_a4.py`: gleichnamige Validierungsdateien aus mehreren Paketen überschrieben sich. Bestätigt, behoben. Frühere Läufe über merge_train.py nutzten je ein zusammengeführtes Paket mit eindeutigen Namen.
3. `train_a4.py`: Lernratenverlauf hing an der Paketgröße. Bestätigt, neue Option `--steps` (Gesamtschritte samt Verlauf). **Der Vergleich alte/neue/gemischte Daten läuft mit gleichem `--steps` und gemeinsamer Validierung.** Kurzer GPU-Funktionstest am 30.12. vor dem ersten Lauf (nachts keine GPU).
4. Daten der dritten Nacht (01./02.01.) kommen für das letzte Netz der Kampagne zu spät, sie sind für die nächste Runde.
Übernommen als Reihenfolge: Datenvergleich, Zugreihenfolge-SPSA (Killer, Schach, Bedrohungen, Schlagwert), Tempo bei gleichem Suchergebnis. Angriffsmerkmale im Netz: nach der Kampagne.

## Vorrang am 30.12. (Wunsch des Besitzers, 00:02): zuerst klären, warum interne Gewinne extern kleiner ausfallen
Zwischenstand 86 von 512 Partien: 3539 (nur Partien 3511-3569), vorläufig. Hinweise aus calib_loss.py, 22 Niederlagen, keine Beweise: Entscheidung meist um Halbzug 48 (Mittelspiel); unsere Bewertung kippt im Median 6 Halbzüge nach der des Gegners (Skalen verschieden, Auswahl nur verlorener Partien); Suchtiefe 28-33 gegen 21-28 bei teils 40 % weniger Knoten als Stash, SF 11, Koivisto.
1. Mit allen Partien wiederholen, zum Vergleich auch Remis und Siege.
2. Stellungen 4-10 Halbzüge vor dem Kippen mit viel mehr Knoten nachrechnen: Bewertungsfehler (Netz) oder übersehener Zug (Suche)?
3. Gleiche Gegner, gleiche Eröffnungen, kurze gegen lange Bedenkzeit, gleiche Kernzuordnung: verliert Blackthink mit mehr Zeit an Boden? Dagegen spricht bisher 60+0,6 gegen die Referenz (+281,7 ± 45,3 gegen +300,7 ± 11,7).
4. Suchwerte wurden mit sehr kurzer Bedenkzeit abgestimmt: Kürzungen (LMR, Pruning) bei langer Bedenkzeit prüfen.
Große Datenproduktion und Netzvergleiche erst nach 1 und 2, soweit die CPU gebraucht wird; die GPU darf parallel arbeiten.

### Ablauf der Ursachensuche (Auftrag des Besitzers, 30.12. nachts)
Fragen: Erzeugen die Suchkürzungen nur nominelle Tiefe ohne taktische Zuverlässigkeit? Bewertungsfehler oder Suchfehler? Kosten einzelne interne Gewinne extern Spielstärke?
1. **000-diag (Start 09:20, 8 Prozesse, etwa 2 Stunden):** diag.py. Schiedsrichter Stockfish 17, nur Analyse, nie Daten oder Abstimmungsziel. Varianten: normal, Placebo, weniger LMR, weniger Pruning, beides, achtfache Knoten; dazu gute Züge als Gegenprobe.
   Lesart vorab festgelegt: Eine Kürzungsvariante zählt nur als Hinweis, wenn sie bei den Fehlzügen klar öfter einen guten Zug findet als das Placebo UND bei den guten Zügen nicht mehr Fehler macht. „Auch mit achtfachen Knoten falsch“ = Bewertung. Mit zufällig ziehenden Ersatz-Engines meldet der Bericht 45 % „Kürzung“: ohne Placebo-Vergleich ist diese Klasse wertlos.
   Einschränkung: Ausgewählt werden schlechte Züge, deshalb findet jede Änderung zum Teil zufällig Besseres. Diagnose ist kein Elo-Nachweis.
2. **Extern gegen intern:** gleiche Eröffnungen, getrennte Kerne, Kandidat und je eine Abwandlung gegen SF 11, SF 12, Koivisto, PlentyChess, Obsidian; dieselbe Abwandlung auch direkt gegen den Kandidaten. Zuerst: (a) weniger LMR/Pruning laut 1, (b) SPSA-Werte gegen die Werte davor, (c) Netz g3 gegen a4-night. Partienzahl vorab fest; Unterschiede unter etwa 15 Elo sind so nicht nachweisbar.
3. Kurze gegen lange Bedenkzeit gegen dieselben Gegner.
4. Danach entscheiden: Suche ändern, oder Daten gezielt für die Stellungstypen erzeugen, in denen die Bewertung versagt (keine Partien oder Stellungen aus der Kalibrierung ins Training).
GPU parallel ab 09:20: Datenvergleich alt/neu/gemischt mit gleichem `--steps`. Ram: Cloud-Datenproduktion läuft weiter.

### Änderung nach dem GitHub-Vergleich (KONKURRENZANALYSE-3.md)
Angriffsmerkmale im Netz: Machbarkeitsversuch schon in dieser Kampagne (Trainer an Tag 1, GPU parallel zur Diagnose; Match bei festen Knoten an Tag 2). Ersetzt den Satz „nach der Kampagne“ und hat Vorrang vor H1024. Schnelle Fassung nur bei klarem Gewinn.

### Getrennter Versuch mit öffentlichen Leela-Daten (Freigabe des Besitzers 30.12., 00:13)
1. Eigener Leser für das veröffentlichte Dateiformat (nach der Formatbeschreibung, kein fremder Quellcode); Prüfung: jede Partie legal nachgespielt, Endstellungen plausibel.
2. Umwandeln in unser 32-Byte-Format: ruhige Stellungen, Holdout-Ausschluss wie bei eigenen Daten, Bewertungsskala gegen unser Netz abgleichen (Vorzeichen, Seite am Zug, Faktor).
3. Vergleich mit gleichem Aufbau, gleichen Schritten: nur eigene Daten / nur Leela-Daten / Leela-Daten, danach Nachtraining auf eigenen. Entscheidung per Match, nicht per Verlust.
4. Übernahme in den Kandidaten nur nach neuer Entscheidung des Besitzers. Eigene Linie läuft unverändert weiter.

### Erweiterung (Auftrag des Besitzers, 30.12. ~00:20): OP3700-AUDIT.md ist ab jetzt das maßgebliche Arbeitsprogramm
Audit, Hypothesenliste, vorab festgelegte Abbruchregeln, Reihenfolge ab 09:20 und Versuch A-D mit externen Daten stehen dort. Am Morgen zuerst lesen. Ergebnisse in Abschnitt 8 eintragen, auch negative.
