# Projekt +100: Spielstärke allein durch Trainingsdaten und Netze

Stand 23.12.2026. Planungsentwurf, nichts gestartet. **+100 Elo ist ein Ziel, keine Prognose.** Alle Schwellen unten sind Vorschläge und müssen vor dem ersten Lauf festgeschrieben werden.

## 1. Was zählt

- **Referenz R0 (einfrieren, mit SHA):** Netz Mirror AVG3 (extern 3341, Schnelltest, kein CCRL-Rating) und **eine** Engine-Binärdatei mit festen Suchoptionen.
- **Messung:** R0 gegen Kandidat mit derselben Binärdatei und denselben Optionen; nur das Netz unterscheidet sich. Breitere Netze zahlen ihr Tempo unter Zeitkontrolle selbst.
- **Zählt nicht:** Suchänderungen, Zeitmanagement, Build/PGO. Braucht eine neue Netzarchitektur neuen Inferenzcode, muss die Binärdatei R0 bitgleich rechnen wie vorher.
- **Nie addieren.** Nach jeder Stufe wird der Bestkandidat direkt gegen R0 gemessen.
- **Erfolg:** externe Differenz zu R0 (gleiche Gegner und Eröffnungen, Protokoll wie 3341) Punktwert >= +100 **und** 95-%-Untergrenze >= +80. Selbstspiel-Ergebnisse allein genügen nicht.

## 2. Kostenbasis (Messwerte bzw. Schätzungen aus MASTER-ROADMAP)

| Posten | Aufwand |
|---|---|
| Selfplay 2.500 Knoten, alle Halbzüge | ~3.260 Positionen/s; 25 Mio. ~2,2 h; 100 Mio. ~8,5 h |
| Gleiche Menge mit 10.000 Knoten | etwa 4-fach (abgeleitet, ungemessen) |
| Training H512 / H768 / H1024, ~51 Mio. | ~35 / ~58 / ~70 (geschätzt) min bei 100 W |
| Fixed 25k, 1.200 Partien | ~6 min |
| 10+0,1 | ~1.000 Partien/h |
| Externe Kalibrierung | ~10 h |
| Platte | ~3,5 GB je 25-Mio.-Generation |

- **GPU:** nur mit ausdrücklicher Freigabe des Besitzers; derzeit ist die Sperre `auto/GPU_SAFETY_PAUSE.json` gesetzt. Grenzen 900 MHz / 100 W. Die Trainingszeiten oben stammen aus Läufen/Schätzungen bei 100 W; **der Durchsatz bei 900 MHz ist hier nicht belegt** und wird in Stufe 0 gemessen.
- **Platte:** Laut Auftrag ~150 GB frei, die Roadmap nennt am 22.12. 60-62 GB. Vor Stufe 2 neu messen. Untergrenzen 20 GB (keine Datenerzeugung) und 10 GB (Halt). Nichts löschen ohne Freigabe.
- RAM 32 GB, CPU Ryzen 7 5700X. Zeitkontrolle läuft exklusiv.

## 3. Stufen

| Stufe | Inhalt | Kosten (grob) | Weiter, wenn |
|---|---|---|---|
| **0 Messbasis** | R0 einfrieren; unabhängiger Testsatz (neue Partien, 200k-Referenz, nie zur Epochenwahl); zweiter Seed als Rauschmaß; GPU-Durchsatz bei 900 MHz | 1 Tag CPU, ~1 h GPU | Testsatz ordnet vorhandene Netze mit bekanntem SPRT-Ergebnis plausibel; Seed-Streuung bekannt |
| **1 Vorhandenes** | H768 v2 gegen H512; DataForge B (dann C, D) gegen A; bestes gegen finales Netz, AVG3 | ~1 GPU-h, 1-2 Tage Partien | TC-SPRT [0,+5] bestanden: Rezept übernehmen |
| **2 Datenmenge und Vielfalt** | 25/50/100 Mio. (200 Mio. nur bei Gewinn von 50 auf 100), Stichproben nach Partien, gleiches Schrittbudget; weniger Stellungen je Partie; breitere Eröffnungen. Vorher klären, ob der Warmstart die kleinen Arme verfälscht | je 25 Mio. ~2,2 h CPU, ~3,5 GB; je Arm 35 min GPU + Match | 100 gegen 25 Mio. unter TC mit Untergrenze > 0 |
| **3 Labelqualität** | gleiche Stellungen 2.500 gegen 10.000 Knoten; selektives Relabeln schwieriger Stellungen; Ergebnisanteil lambda > 0; Score-Kalibrierung; Verlustexponent. **Eine Änderung je Arm** | Relabel 11 Mio.: mehrere CPU-Stunden (erst an 1 Mio. messen) | TC-Untergrenze > 0, auch beim Vergleich mit gleicher Rechenzeit |
| **4 Architektur** | H768, H1024 auf dem besten Datensatz; danach Buckets, Pawn-Pair, Threat, mehrschichtig | je Zelle 1-1,5 GPU-h + NPS + TC | Vorteil unter Zeitkontrolle; Gate je Erweiterung: neue Gewichte bewegen sich durch QAT (Lehre aus H768 v1) |
| **5 Generationen** | Bestnetz wird Teacher, erzeugt neue Daten; höchstens 3 Generationen; alte Daten anteilig behalten; Test auch gegen ein 2 Generationen älteres Netz | je Generation 1-3 Tage | Gewinn gegen R0 wächst, direkt gemessen |
| **6 Nachweis** | externe Kalibrierung R0 und Kandidat; einmaliger finaler Holdout | ~20 h exklusiv | Erfolgskriterium aus Abschnitt 1 |

Reihenfolge innerhalb einer Stufe: erst Fixed Nodes als billiger Filter, dann TC, extern nur für Stufensieger.

## 4. Entscheidungs- und Abbruchkriterien

- **Arm angenommen:** TC 10+0,1 SPRT [0,+5] bestanden und Gewinn größer als die Seed-Streuung. Verlustwerte entscheiden nicht.
- **Arm beendet:** Fixed 1.200 Paare Punkt <= 0, oder SPRT H0.
- **Hebel beendet:** zwei Arme desselben Hebels ohne Nachweis, oder 95-%-Obergrenze < +10.
- **H2048:** nur, wenn H1024 statisch den Fehler gegen die Referenz um mindestens 20 % senkt (Roadmap P7).
- **Zwischenprüfung nach Stufe 3:** Liegt der direkt gegen R0 gemessene Bestkandidat unter +40, gilt +100 mit diesen Mitteln als derzeit unwahrscheinlich; Besitzer entscheidet über Fortsetzung.
- **Projektstopp:** zwei Generationen nacheinander mit TC-Punktgewinn < +10; oder Platte < 20 GB ohne Löschfreigabe; oder WHEA-Fehler bzw. wiederholte GPU-Sperre.
- **Zeitrahmen (Vorschlag):** 6 Wochen Maschinenzeit, dann Bilanz unabhängig vom Stand.

## 5. Offene Entscheidungen des Besitzers
GPU-Fenster je Stufe; DFRC und 5-Steiner-Syzygy (Download); Löschregel für alte Datenpakete; Umfang externer Kalibrierungen.
