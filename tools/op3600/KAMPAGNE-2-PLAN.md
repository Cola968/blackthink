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
