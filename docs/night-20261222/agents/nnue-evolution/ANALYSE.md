# NNUE-Analyse: H512 gegen H768, Trainingsverläufe, Verbesserungen (Stand 23.12.2026)

Nur gelesen, nichts ausgeführt. `W` = Arbeitsverzeichnis, `N7` = `W\gen2-run\n7`. Verlustwerte sind **kein Stärkebeleg**; diese Analyse enthält keine Elo-Schätzungen für neue Maßnahmen.

## 0. Kurzfazit

1. H768 v2 ist technisch gesund (v1 war es nicht). Der Val-Vorsprung gegenüber H512 ist winzig und beruht auf je einem Seed. Ein Spielergebnis für v2 habe ich nicht gefunden (Dateisuche `h768v2-vs*`, `cmp-h*` in `W\gen2-run`: keine Treffer; Stand Morgenbericht: Matches eingereiht).
2. **Korrektur zur Auftragsannahme:** DataForge A–D und `pack-auto-16-train-p4` verwenden **dieselbe** Validierungsdatei (sha256 `3b7349199d3f…`, A/B: 1.259.059 Zeilen; Hash auch im p4-Manifest). Die Val-Verluste von H768, H512-Kontrolle, A und B sind also direkt vergleichbar.
3. Alle betrachteten Läufe haben ihr Val-Minimum früh (Epoche 5 bzw. 1) und verschlechtern sich danach.
4. Die Export-Quantisierung ist nach den Messungen ein kleiner Effekt. Offen sind Labelqualität, Testmenge und Messrauschen.

## 1. Messungen

### 1.1 Verläufe
Quellen: `N7\h768v2\h768\metrics.jsonl`, `N7\h768\h512-control\metrics.jsonl`, `N7\dataforge\train-{A,B}\metrics.jsonl`, jeweils `config.json`.
Gemeinsam: BT-A3, Batch 16.384, lr 2e-4 mit Cosinus auf 10 %, 20 Epochen, λ=0 (nur Suchbewertung als Ziel), weight_decay 0, Seed 6, QAT.

| Lauf | Schritte je Epoche | bestes Val (Epoche) | Val Ep. 20 | gegen Bestwert | Train Ep. 20* | Lücke Val/Train Ep. 20 |
|---|---:|---|---:|---:|---:|---:|
| H768 v2 (p4, ~51 Mio) | 3128 | 0,0030634 (5) | 0,0031071 | +1,4 % | 0,002157 | 44 % |
| H512-Kontrolle (p4) | 3128 | 0,0030676 (5) | 0,0030920 | +0,8 % | 0,002238 | 38 % |
| DataForge A (10 Mio, H512) | 610 | 0,0031265 (1) | 0,0033560 | +7,3 % | 0,001866 | 80 % |
| DataForge B (10 Mio, H512) | 610 | 0,0031179 (1) | 0,0032748 | +5,0 % | 0,002135 | 53 % |

\* Mittel der alle 50 Schritte protokollierten Batch-Verluste der Epoche. Die Lücke ist nur ein grobes Maß (Train und Val haben verschiedene Verteilungen).

- H512-Kontrolle, A und B haben denselben Startnetz-Hash (`6848393f…`). H768 v2 startet vom paarweise aufgeweiteten Netz (`c6beff45…`).
- H768 gegen H512: bestes Val −0,14 %, Val Ep. 20 +0,5 %. Das Projekt setzt selbst 0,1 % als Rauschband und nennt ~0,05 % als Standardfehler (`n7_overfit.py`, dort als eher zu klein bezeichnet).
- B gegen A: bestes Val −0,28 %, gleiche Val-Datei. Ein Seed; kein Spielnachweis.
- A und B liegen 1,6–1,9 % über der 51-Mio-Kontrolle. Mengen und Schrittzahlen unterscheiden sich, daher ist die Ursache nicht isoliert.
- Val/Train-Überschneidung 1,6 %, davon 97 % Endspiele (Median 4 Steine) (`MORGENBERICHT-lokal.md`, `N7\dataforge\quality.json`). Anteil fast gleicher Stellungen im Batch: A 9,0 %, B 5,2 %, C 5,2 %, D 8,0 %.
- Rückblick (`N7\data-audit\overfit-history.json`, Morgenbericht): 70 Läufe, 20 mit >0,5 % Verschlechterung nach der besten Epoche, 3 mit >2 %.

### 1.2 Quantisierung (`N7\h768v2\*.json`, `N7\h768\h512-control.json`, `N7\dataforge\export-{A,B}.json`)

| Netz | Val-MSE float | Val-MSE int | Differenz | mittl. / p99 / max Abweichung float–quantisiert (cp) |
|---|---:|---:|---:|---|
| H768 v2 best | 0,0030442 | 0,0030479 | +0,12 % | 6,9 / 24,9 / 51 |
| H768 v2 final | 0,0030886 | 0,0030909 | +0,08 % | 7,9 / 28,9 / 60 |
| H512 best | 0,0030473 | 0,0030517 | +0,14 % | 6,6 / 23,3 / 43 |
| H512 final | 0,0030705 | 0,0030750 | +0,15 % | 7,3 / 26,9 / 89 |
| A | 0,0031051 | 0,0031134 | +0,27 % | 7,4 / 28,7 / 56 |
| B | 0,0030973 | 0,0031044 | +0,23 % | 6,9 / 24,4 / 59 |

- Export gegen QAT-Gitter: höchstens 1,0 cp, Mittel 0,50 cp; Engine-Gegenprobe 0 Abweichungen auf je 6 Stellungen (kleine Stichprobe).
- „float“ ist der Vorwärtslauf ohne Gitter, mit dem unter QAT nicht optimiert wurde. Die ~7 cp sind daher nicht einfach als Verlust zu lesen.
- Die Export-MSE weichen leicht von den Trainings-Val-Werten ab (anderer Auswertungsweg; laut JSON 100.000 Stellungen für die cp-Abweichung). Nur innerhalb derselben Spalte vergleichen.

### 1.3 Tote und redundante Neuronen (`N7\h768v2\check-epoch{01,05,10,20}.json`, `run.log`, `W\bt-nr\tools\n7_arch_check.py`)
- v1: Alle 256 neuen Neuronen waren tot (Ausgangsgewichte unter halber Gitterstufe, Eingangsgewichte nach 62.560 Schritten unverändert; MASTER-ROADMAP „H768-Ursachenanalyse“). v1 sagt nichts über die Breite.
- v2: tot, konstant, nie aktiv und Duplikate jeweils 0 % (Ep. 1/5/10/20); Paare zu 100 % auseinandergelaufen. Bei den alten 512 wurden nur Duplikate geprüft (0 %).
- Mittlere Aktivierung der neuen Neuronen: 0,077 (Ep. 1), 0,021 (Ep. 5), 0,020 (Ep. 20); alte: 0,035 → 0,033.
- Paar-Gradienten-Kosinus: −0,95 (Ep. 1), −0,45 (Ep. 20).
- Der erste Vorversuch fiel nach Epoche 1 durch (10,9 % Paare getrennt), nach Epoche 3 91,4 %; danach als bestanden gewertet (`run.log`, 21:05/21:07). Was am Gate dazwischen geändert wurde, habe ich nicht geprüft.
- Grenzen der Prüfung: 4.096 Stellungen aus den ersten 200.000 Val-Zeilen (bei ~45 Stellungen je Partie stark verwandt). „Lebendig“ heißt nur nicht konstant und Ausgangsgewicht ≠ 0; der **Beitrag** eines Neurons zur Bewertung wird nicht gemessen.

### 1.4 Tempo und frühere Befunde
- NPS H768 gegen H512: −5,9 % (ohne PGO), −10,3 % (MAX mit PGO), gemessen am v1-Stand (MASTER-ROADMAP). Für v2 nicht gefunden.
- `W\bt-nr\docs\V0.7\H512-SATURATION-STAGE1-2026-12-22.md`: Sättigung von H512 weder belegt noch ausgeschlossen; Val-Verlust sagte Elo nicht voraus (Mirror/AVG3 gegen a14c0); Checkpoint-Wahl wirkte stark (Seed 2: best ±0 [−19; 19], AVG3 +26,7 [8; 45], vorhandene Messung).

## 2. Deutungen und Hypothesen (nicht belegt)

- **H1 Adaptive Lernrate:** Das Minimum bei Epoche 5 liegt bei noch ~1,7e-4 (aus der Cosinusformel gerechnet). „Bei Epoche 5 abbrechen“ und „5 Epochen mit vollständigem Cosinus“ sind verschiedene Rezepte; ungetestet ist, ob kleinere lr oder kurzer Zyklus hilft.
- **H2 Early Stopping:** Von Hand nachgerechnet mit `OverfitMonitor`, min_delta 0,1 %, Geduld 3: H768 v2 und H512 stoppten in Epoche 8 mit erhaltenem Bestwert (Ep. 5), A und B in Epoche 4 (Bestwert Ep. 1). Spart Zeit; ändert bei gleichem Zeitplan das beste Netz nicht. Echter GPU-Lauf damit laut Roadmap noch ungeprüft.
- **H3 Epochenzahl:** Eine feste „optimale Epochenzahl“ gibt es vermutlich nicht; sie hängt an Datenmenge und Vielfalt. Bei A/B kann das Optimum **vor** Schritt 610 liegen; die Auflösung „einmal je Epoche“ sieht das nicht.
- **H4 Überanpassung:** Stark verwandte Nachbarstellungen (97,8 % Nachbarn derselben Partie) begünstigen Auswendiglernen. A gegen B passt dazu (A: kleinerer Train-, höherer Val-Verlust), ist aber ein Einzelversuch.
- **H5 Val-Set:** Eine einzige Datei aus einer Generation dient zur Epochenwahl und zum Vergleich. Sie bevorzugt womöglich Netze, die dieser Teacher-Verteilung ähneln.
- **H6 Neue Neuronen:** Die niedrigere Aktivierung (0,02 gegen 0,033) kann feine Spezialisierung oder geringer Nutzen sein. Nur eine Ablation entscheidet.
- **H7 Selbstverstärkung:** Ziel ist ausschließlich die eigene Suchbewertung (λ=0, laut Roadmap 2.500 Knoten). Systematische Fehler des Vorgängers können so vererbt werden, ohne dass Val-Verlust gegen dieselben Labels sie zeigt.

## 3. Experimente nach Priorität

GPU-Zeiten aus Protokoll/Plan: H768 auf 51 Mio ~58 min (100 W), H512 ~35 min, 10-Mio-Arm ~7 min. Matchzeiten (Plan): fixed 1.000 Paare ~25 min bei 12 parallel (~3 h im Silent-Modus), Zeitkontrolle 1–3 h je Vergleich. Nichts neben dem laufenden Benchmark starten.

| Prio | Experiment | Kosten | Entscheidungskriterium |
|---:|---|---|---|
| 1 | **H768 v2 gegen H512 spielen** (bereits eingereiht): best gegen best, fixed und Zeitkontrolle | Matchzeit | H768 nur weiterverfolgen als Hauptbreite, wenn Zeitkontrolle SPRT [0,+5] besteht. Fixed positiv, TC nicht: Tempoarbeit. Fixed ≤ 0: zuerst Labels/Daten. |
| 2 | **Unabhängiger Testsatz** (neue Partien, neuer Seed, alle Packs ausgeschlossen, 200k-Referenz; nie zur Epochenwahl) | CPU, ½ Tag plus Labeln | Als Auswahlhilfe nur zulassen, wenn er vorhandene Netze mit bekanntem SPRT-Ergebnis richtig ordnet (Rangkorrelation). |
| 3 | **Rauschmaß:** H512-Kontrolle mit Seed 7 | 35 min GPU + 1 Match | Unterschiede (Val oder Elo), die nicht größer als Seed 6 gegen 7 sind, gelten als offen. |
| 4 | **DataForge-Pilot A–D** nach bestehendem Plan, zusätzlich Val alle 100 Schritte in Epoche 1–2 | ~30 min GPU + 3 Matches | Wie vorab festgelegt: TC-Untergrenze > 0 gegen A und mit Seed 7 bei fixed bestätigt. Gleiche Rechenzeit (C/D ~4,5× teurer je Stellung) getrennt bewerten. |
| 5 | **Rezeptraster** H512: (a) lr 2e-4/20 Ep. mit Early Stop, (b) 1e-4, (c) Cosinus über 6 Epochen, (d) Halbierung auf Plateau (`--lr-plateau-patience 2`) | 4 × ≤35 min GPU; Matches nur für Val-Sieger und Basis | Val dient nur zur Vorauswahl (Abstand > Rauschmaß aus Prio 3); Übernahme nur mit TC-Untergrenze > 0. Gewinner unverändert auf H768 anwenden. |
| 6 | **Neuronen-Ablation** (CPU): Beitrag je Neuron (Summe der Gewicht×Aktivierungs-Varianz), Gruppen der schwächsten 64/128 nullen, alt und neu getrennt; dazu Dead/Duplikate auch für die alten 512, Stichprobe partieweise gestreut; Anteil Gewichte an der CLIP-Grenze und auf 0 | kleines Skript, CPU-Minuten | Ändert das Nullen von ≥128 neuen Neuronen die Bewertung im Mittel kaum (z. B. < 2 cp auf dem Testsatz), ist H768 schlecht genutzt: dann Daten vor Breite. Kein Pruning ohne Match. |
| 7 | **Label-Arm:** dieselben ~11 Mio Stellungen 2,5k gegen 10k Knoten, gleicher Start und gleiche Schritte | Relabel-CPU (4× Knoten je Stellung, Hauptaufwand; Dauer nicht gemessen) + 2 × ~10 min GPU + Match | Tiefere Labels nur bei TC-Untergrenze > 0 und besserem Fehler gegen die 200k-Referenz; Vergleich auch bei gleicher Rechenzeit. |
| 8 | **Quantisierung** | zurückstellen | Erst wieder prüfen, wenn int gegen float > 0,5 % Val-MSE, Export-Gitterabweichung > 1,5 cp oder Gate > 15 cp. |

## 4. Iterative Teacher-Verbesserung ohne Selbstverstärkung

Vorschläge, noch nicht geprüft:

1. **Teacher-Freigabe:** Ein neues Netz wird nur Teacher, wenn es (a) unter Zeitkontrolle gewinnt **und** (b) seine Labels auf dem unabhängigen Testsatz nicht schlechter gegen die tiefe Referenz liegen als die des alten Teachers. Die Referenz nutzt selbst ein eigenes Netz; deshalb zusätzlich Punkt 2.
2. **Externe Anker:** Je Generation die Bewertung gegen tatsächliche Partieausgänge kalibrieren (nach Phase/Material; WDL liegt laut Roadmap im Byte 26 vor) und gegen feste fremde Gegner spielen. Elo gegen Vorgänger nicht addieren.
3. **Vorfahren-Gegner:** Vor Beförderung zusätzlich gegen ein 2–3 Generationen altes Netz testen, um Kreisverbesserungen zu erkennen.
4. **Datenmischung:** Feste Anteile älterer Generationen und gezielt schwieriger Stellungen (großer Unterschied statisch gegen tiefe Suche) behalten; den Anteil als eigenen Arm testen.
5. **Ergebnisanteil λ>0** als getrennter Arm (eine Änderung je Versuch), nur nach WDL-Prüfung der Daten.
6. **Größeres Netz als Teacher** erst, wenn sein Fehler gegen die Referenz messbar kleiner ist als der der heutigen Labels; auf denselben Labels trainiert ist das nicht zu erwarten.

## 5. Nicht geprüft
`nnue_train.py` nur auszugsweise; `nnue_train_fast.py`, DataForge C/D (kein Trainingsverzeichnis gefunden), Gewichtsstatistik an der CLIP-Grenze und laufende Matchergebnisse nicht ausgewertet. Die Zahlen aus Roadmap/Morgenbericht (NPS, Duplikate, v1-Ursache) sind übernommen, nicht neu gemessen.
