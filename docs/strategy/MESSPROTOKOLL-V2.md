# Messprotokoll v2 und Arbeitsplan (Konzept)

Stand 2026-12-26. **Konzept, nicht freigegeben.** Es läuft nichts, und die Entwicklungsreihenfolge bleibt unverändert.
Ergänzt `STRATEGY-3600-CCRL.md` (§15, §16). Kennzeichnung: **[B]** belegt, **[H]** Annahme oder Planungswert.

## 1. Ziel der Messung
1. Wie stark ist Blackthink auf einem CCRL-nahen Maßstab, mit ehrlicher Unsicherheit?
2. Ist die Differenz zwischen schwächeren und stärkeren Gegnern (61 Elo, nicht robust) eine Eigenschaft des Messaufbaus oder von Blackthink?

## 2. Vorprüfungen (vor der ersten Partie)
- Jede Gegner-Binary: Version, SHA-256, Bench/NPS, Optionen, kein eigenes Buch. Zangdar 2.30 zuerst prüfen; bis dahin ausgeschlossen.
- Netz- und Binary-Hash von Blackthink; Abbruch bei Ladefehler.
- Der Runner muss Uhrzeit, Tiefe und Bewertung je Zug ins PGN schreiben (eine spätere Werkzeugänderung, nicht Teil dieses Dokuments).
- Kurzer Probelauf nur auf Abstürze und Zeitverluste; seine Ergebnisse gehen nicht in die Auswertung.

## 3. Eröffnungen
- **250 verschiedene** Stellungen aus einem ausgewogenen, generischen Buch mit höchstens 12 Zügen; Lizenz und Herkunft dokumentieren.
- Nach Stellung dedupliziert, disjunkt zu Trainingseröffnungen und Holdouts, als Datei mit SHA-256 eingefroren.
- Jede Eröffnung immer als Paar mit Farbtausch.

## 4. Gegner und Design
Zehn Gegner, Werte aus der Blitz-Liste vom 25.12.2026 **[B]**:

| Band | Gegner |
|---|---|
| unter 3300 | Stash 33.0 (3273), Black Marlin 5.0 (3283), Cadie 2.1 (3284) |
| 3400–3465 | Alexandria 3.5 (3404), Stash 37.0 (3421), RubiChess 2.1 (3454), Berserk 6 (3461) |
| über 3550 | Stockfish 11 (3564), Obsidian 7.0 (3573), Koivisto 8.0 (3592) |

- Je Gegner 100 Eröffnungen × 2 Farben = 200 Partien, zusammen **2 000 je Prüfling**.
- Jede der 250 Eröffnungen wird von vier Gegnern benutzt, nach festem Zuteilungsplan.
- **Gekreuzt:** Blackthink und Kontrolle spielen exakt dieselben Zellen (Gegner, Eröffnung, Farbe).

## 5. Kontroll-Engines
- Erste Kontrolle: **Ethereal 12.75** (3425 ±11). Zweite, falls finanzierbar: **Reckless 0.6.0** (3378 ±14).
- Bedingungen: exakt die gelistete Version, nicht unter den Gegnern, stabil bei allen Zeitkontrollen, andere Familie.
- Die Kontrolle spielt denselben Plan auf demselben Rechner in verschachtelter Reihenfolge, damit Last und Temperatur beide gleich treffen.
- Ihr Listenwert ist bekannt: Weicht ihre gemessene Leistung davon ab, ist das der direkte Hinweis auf den Fehler des Aufbaus.

## 6. Statistische Auswertung (vorab festgelegt)
- **Einheit:** Partiepaar; Abhängigkeit über die **Eröffnung** als Cluster.
- **Stärke R:** gemeinsame Maximum-Likelihood-Schätzung gegen feste Listenwerte; Listenunsicherheit zusätzlich einrechnen.
- **Intervall:** Cluster-Bootstrap über Eröffnungen (alle Partien einer Eröffnung bleiben zusammen).
- **Empfindlichkeit:** zweifacher Bootstrap über Eröffnungen und Gegner; Weglassen je eines Gegners; Pentanomial je Gegner.
- **Zweiter Hauptwert:** Δ = Bandlücke(Blackthink) − Bandlücke(Kontrolle), gemeinsam über Eröffnungen resampelt. Bandgrenze: unter/über 3500.
- **Nebenwerte:** Skalenfaktor k je Prüfling, Remisquote, Farbe, Zeitverluste.
- Abstürze und Zeitverluste werden gezählt und berichtet, nicht gestrichen. Bei Ausfall der Infrastruktur wird das ganze Paar wiederholt.

### Erwartbare Schärfe **[H]**, aus den vorhandenen Daten hochgerechnet
| je Prüfling | R (95 %) | Δ (95 %) | Chance, eine echte Δ von 60 zu erkennen |
|---|---|---|---|
| 2 000 Partien | etwa ±13 bis ±18 | etwa ±37 | etwa 85–90 % |
| 4 000 Partien | etwa ±10 bis ±13 | etwa ±26 | über 95 % |

### Entscheidungsregeln
Zwei Auswertungen, bei 2 000 und gegebenenfalls 4 000 je Prüfling, jeweils mit 97,5-%-Intervallen (entsprechend breiter als oben).

| Ergebnis | Schluss |
|---|---|
| Δ-Intervall liegt über 0 | Blackthink-spezifische Schwäche: Ursachenanalyse (Strategie §15.2) |
| Δ-Intervall enthält 0, schließt 60 aus, und die Kontrolle zeigt selbst eine Lücke | spricht für einen Effekt des Messaufbaus |
| alles andere | **nicht entschieden**; einmalig auf 4 000 erweitern, danach so berichten |

Δ um 0 beweist nicht, dass es keine kleine Schwäche gibt.

## 7. Zeitkontrollen und CCRL-Nähe

| Stufe | Bedingungen | Umfang | Aufwand bei 6 Slots **[H]** | Zweck |
|---|---|---|---|---|
| K1 | 10+0,1, Hash 64, ohne Tablebases | 2 000 je Prüfling | ~3 h je Prüfling | Anschluss an alte Messungen, Δ-Test |
| K2 | 40+0,4, Hash 256 | 2 000 | ~11 h | Zeitabhängigkeit von k |
| K3 | CCRL-nah: 2′+1″ umgerechnet, Hash 256, Ponder aus, Buch ≤12 Züge, Tablebases | 600 | ~10 h | Verankerung, Genauigkeit nur ~±25 |

- Umrechnung i7-4770K → 5700X über den Stockfish-10-Benchmark ist noch zu messen. Ohne sie heißt K3 „120+1 nominal“, nicht „CCRL-nah“.
- K3 mit Tablebases wäre eine **Ausnahme** von der Projektregel „SyzygyPath aus“ und braucht Zustimmung. Blackthink hat kein Syzygy; dieser Nachteil ist unter CCRL-Bedingungen real.
- Die Stufen werden nie zu einer Zahl zusammengelegt.
- Auch K3 ergibt **kein** offizielles CCRL-Rating.

## 8. Priorisierung nach Erkenntnisgewinn
Kern-Stunden: ein laufender Spiel-Slot für eine Stunde. Werte für den PC **[H]**.

| Rang | Arbeit | Kern-h | GPU-h | Welche Entscheidung sie freigibt |
|---|---|---:|---:|---|
| 1 | Label-Pfad, Binaries, Vorhandenes auswerten | <2 | 0 | ob Messungen und Daten überhaupt gültig sind |
| 2 | K1 Blackthink + eine Kontrolle | ~33 | 0 | Messfehler oder Engine-Schwäche |
| 3 | Fixed-Node-Vorfilter je Kandidat (4 000 Partien) | ~4 | 0 | welche Kandidaten verworfen werden |
| 4 | Zeittest je Überlebendem (SPRT, typisch bis ~4 000) | ~33 | 0 | Aufnahme in den Champion |
| 5 | K2 | ~67 | 0 | ob kurze Tests nach außen übertragbar sind |
| 6 | Label-Arm 2,5k gegen 10k bei gleicher Rechenzeit, inkl. Urteil | ~80 | ~1 | Richtung der Datenproduktion |
| 7 | K3 | ~60 | 0 | Vorbereitung einer Einreichung |
| 8 | Massendaten, Architekturläufe | Hunderte | mehrere | erst nach Rang 6 |

Die Liste ordnet Messarbeit; sie ändert die vereinbarte Entwicklungsreihenfolge nicht.

## 9. Kontinuierliche Arbeit bei ausgeschaltetem PC

### Voraussetzungen (heute **nicht** erfüllt)
Keine geplante Aufgabe ist aktiv. Ohne gestartete Sitzung oder ausdrücklich freigegebene Aufgabe passiert nichts.

### Aufbau nach Freigabe
1. **Warteschlange im Repository:** je Eintrag Frage, Binary-/Netz-Hash, Gate, Höchstaufwand, Abbruchregel, Freigabe.
2. **Ein Eintrag je Rechner**; Beanspruchung sichtbar vermerken, damit Codex, Ram und Claude nichts doppelt tun.
3. **Zwischenstände je Partiepaar** auf einen Zustandszweig; Wiederaufnahme nach Containerverlust.
4. **Abschluss:** ein Ledger-Eintrag mit Ergebnis und Artefakten.

### Was ohne PC geht
| Arbeit | Cloud-CPU (4 vCPU) |
|---|---|
| Audits, Paritätstests, Fehlerbehebung (nach Freigabe auf Forschungszweigen) | ja |
| Auswertung vorhandener Partien | ja |
| Fixed-Node-Vorfilter | ja, gut geeignet |
| Zeittests | ja, etwa 420 Partien/h; nur innerhalb eines Rechners vergleichbar; Gegner-Binaries für Linux nötig |
| GPU-Training | nein, erst mit neuem Server |
| K3 | nein, keine stabile Referenzhardware |

### Was als Tagesfortschritt zählt
Bestätigter Gewinn · verworfener Kandidat · behobener Fehler (mit Test) · belastbare Erkenntnis. „Test läuft noch“ ist ein Zwischenstand, kein Ergebnis.

Tagesbericht: Frage, Ergebnis mit Intervall, Entscheidung, nächster Schritt, Aufwand.

## 10. Beschleunigen ohne Qualitätsverlust
- SPRT darf nach der festen Regel früh stoppen; nie nach Augenmaß.
- Kontrollergebnisse und Eröffnungsdatei wiederverwenden, solange Bedingungen und Rechner gleich sind.
- Mehrere Rechner erledigen **verschiedene** Tests, statt einen Zeittest zu teilen.
- Wer aus vielen vorgefilterten Kandidaten wählt, bestätigt den Sieger auf neuen Eröffnungen.
- Keine Zwischenergebnisse als Befund, keine Addition von Gewinnen, Holdouts nie ins Training.

## 11. Freigaben, die der Besitzer erteilen müsste
1. Dieses Protokoll und das Eröffnungsbuch.
2. Rechenfenster für K1 (Blackthink + Kontrolle, ~6 h bei 6 Slots).
3. Werkzeugänderung für Uhr- und Bewertungskommentare.
4. Syzygy-Download und Ausnahme für K3.
5. Geplante Aufgabe für den Betrieb ohne PC.
