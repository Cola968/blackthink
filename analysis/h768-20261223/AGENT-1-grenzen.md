# H768: Grenzen durch Daten, Teacher oder Rezept? (Stand 23.12.2026, ca. 09:40+)

Nur gelesen, nichts ausgeführt. Pfade relativ zu `W`. **[M]** gemessen (Datei), **[H]** Hypothese, **[S]** Schätzung.

## 0. Kurzantwort
- Mit den vorhandenen Dateien ist die Frage **nicht entscheidbar**: Datenmenge, Labeltiefe, Teacher-Netz und Rezept wurden für H768 nie einzeln variiert.
- Belegt ist nur: Bei gleichen Daten, Labels und Rezept zeigt H768 v2 keinen Vorteil gegen H512, weder im Val-Verlust noch (letzte Epochen, feste Knoten) im Spiel. Das beweist nicht, dass Breite nichts bringt.
- Neu gegenüber `gen2-run\n7\agents\nnue-evolution`: Der Fixed-Node-Match von H768 v2 liegt jetzt vor.

## 1. Messungen [M]

### 1.1 Spiel
| Vergleich | Bedingungen | Ergebnis | Quelle |
|---|---|---|---|
| H768 v2 gegen H512, beide **letzte** Epoche | 25k Knoten, 1.000 Paare, ohne Suchoptionen, 1.794 s | −6,8 [−17,0; +3,4], nicht entschieden | `gen2-run\pipeline\h768v2-vs-h512-fixed\tc.log` |
| Zeitkontrolle dazu | Eintrittsbedingung (Untergrenze > −10) verfehlt | nicht gespielt | `gen2-run\pipeline\pipeline.log` |
| H768 v2 gegen H512, beide **bestes Val** | 25k, 1.000 Paare, mit Suchoptionen | **läuft**, Zwischenstände nicht werten | `gen2-run\n7\h768-priority\` |

H768 v1 (256 neue Neuronen tot) sagt nichts über die Breite. Für das NPS von v2 gibt es keine gültige Messung (`n7\agents\audit`); v1: −6 bis −10 %.

### 1.2 Training (`gen2-run\n7\h768v2\`, `n7\h768\h512-control\`)
| | bestes Val (Epoche) | Val Ep. 20 | Export int, best / letzte | Train-Mittel Ep. 20 |
|---|---:|---:|---|---:|
| H768 v2 | 0,003063 (5) | 0,003107 | 0,003048 / 0,003091 | 0,002157 |
| H512-Kontrolle | 0,003068 (5) | 0,003092 | 0,003052 / 0,003075 | 0,002238 |

- H768 passt die Trainingsdaten stärker an (Train 3,6 % kleiner), ohne Val-Gewinn. Beide verschlechtern sich nach Epoche 5.
- Neurone v2: tot/konstant/Duplikate 0 %. Mittlere Aktivierung neu 0,020, alt 0,033 (Ep. 20). Der Beitrag zur Bewertung wurde nicht gemessen.
- Quantisierung: int gegen float ≤ 0,15 % Val-MSE. Als Grenze derzeit unauffällig.
- Ein Seed je Breite; Seed-Rauschen unbekannt.

### 1.3 Daten (`gen2-run\pack-auto-16-train-p4`, `n7\data-audit`, Run-Dateien `sp-auto-1x\run.json`)
- 51,25 Mio. Trainingszeilen, ~1,13 Mio. Partien, ~45 Stellungen je Partie; 97,8 % Nachbarn aus derselben Partie; Duplikate 0,66 %.
- Der Pool mischt Generationen: p0 = Gen16 (Teacher a14c0, 2.500 Knoten), p1 = 6,0 Mio. Gen15 (a13c0, **5.000** Knoten), p2–p4 ältere Generationen (2.500, frühere Champions).
- Die Validierung stammt **nur aus Gen16** (1,26 Mio.). 1,63 % davon stehen auch im Training, überwiegend Endspiele.
- Teacher der neuesten Daten ist a14c0. Der heutige Mirror AVG3 war gegen a14c0 bei festen Knoten +27,1 [7; 47] (`bt-nr\docs\V0.7\H512-SATURATION-STAGE1-2026-12-22.md`).

### 1.4 Labels (`gen2-run\n7\label-quality\REPORT.md`; 20.000 Stellungen, Referenz 200k Knoten)
| Vorhersage (MSE von sigmoid(cp/400)) | alle | Endspiel | taktisch | ruhig |
|---|---:|---:|---:|---:|
| Suchlabel 2.500 Knoten | 0,00277 | 0,00278 | 0,00584 | 0,00265 |
| statisches Netz a16c0 (H512) | 0,00709 | 0,00676 | 0,01280 | 0,00686 |

- Die Referenz nutzt dieselbe Engine-Familie; Stellungen mit König auf dem Grundfeld sind ausgeschlossen.
- Der Labelfehler (0,0028) hat dieselbe Größenordnung wie der Val-Verlust (0,0031, Netz gegen Label). Verschiedene Stellungsmengen, nur grob vergleichbar.
- H768 wurde auf diese Weise **nicht** gemessen.

### 1.5 Frühere Befunde, nur eingeschränkt übertragbar (A2/H512, `bt-nr\docs\research\GENERATION-LEDGER.md`)
- Rezept wirkte stark: a8f (λ=0) gegen a8 (λ=0,25) +78,0 [46,7; 110,5] bei 111 Paaren (Frühstopp, Punktwert eher zu hoch).
- Gen9 (50k Partien, 10.000 Knoten) war schwächer, hatte aber nur 3,1 Mio. statt ~11 Mio. Zeilen: **kein** Beleg gegen tiefere Labels.
- Val-Verlust sagte die Spielstärke nicht verlässlich voraus (Mirror/AVG3 gegen a14c0).

## 2. Hypothesen und entscheidende Experimente
Kosten: GPU bei 100 W. „Match“ = 25k Knoten, 1.000 Paare, ~30 min bei 2 parallel [M]; Auflösung nur etwa ±10 Elo.

### H-Daten: Menge/Vielfalt begrenzt, besonders H768 [H]
- Dafür: Überanpassung ab Epoche 5; H768 senkt nur den Trainingsverlust; hohe Verwandtschaft.
- Dagegen/offen: Die Val/Train-Lücke mischt Verteilungsunterschiede (Gen16 gegen Gesamtpool) mit Auswendiglernen.
- **D1 (vorbereitet):** DataForge B gegen A (gleiche Zeilen, weniger je Partie). Netze liegen vor, Auftrag `df-b-vs-a-fixed` eingereiht. Kosten: 1 Match. Prüft nur Verwandtschaft, nur H512.
- **D2 (entscheidend):** {H512, H768} × {~11 Mio. nur p0, ~51 Mio.}, gleiche Schrittzahl (62.560) und gleiches Startverfahren; vorhandene 51-Mio.-Netze wiederverwenden. Kosten: 2 Läufe (~40 + ~60 min GPU) + 3 Matches. Besser wäre ein neuer ~100-Mio.-Arm, der erst erzeugt werden muss.
- Entscheidung: Wächst der Abstand H768 minus H512 mit der Datenmenge über das Seed-Rauschen, begrenzen Daten.
- Einschränkung: p0 und Pool unterscheiden sich auch im Teacher; das Ergebnis misst „mehr, ältere Daten“.

### H-Teacher: Labels (Tiefe oder Teacher-Netz) begrenzen beide Breiten [H]
- Dafür: älterer, schwächerer Teacher; taktischer Labelfehler gut doppelt so groß wie ruhig.
- Dagegen/offen: Das statische Netz ist von der Referenz 2,6-mal weiter entfernt als die Labels. Ein Teil davon ist für jede statische Bewertung vermutlich unerreichbar, der Rest wäre noch aus den heutigen Labels zu holen.
- **T0 (billig, zuerst):** neues Entwicklungsset (20k, andere Validierungs-Shards); Fehler gegen 200k für Eltern-AVG3, H512, H768 (best und letzte). Kosten: Referenzlabels ~5,5 min CPU bei 12 Threads [M: 22.12.], Auswertung Minuten. Zeigt, ob H768 die tiefe Suche besser trifft. Ersetzt keinen Match.
- **T1 (entscheidend):** dieselben p0-Stellungen in drei Armen, H512, gleicher Start und gleiche Schritte: (a) vorhandene Labels a14c0/2.500, (b) AVG3/2.500, (c) AVG3/10.000. (a)→(b) misst das Teacher-Netz, (b)→(c) die Tiefe.
- Kosten [S]: Relabel ~40 min (b) und ~2,5–4 h (c) CPU; 3 Läufe zu ~10 min GPU; 2–3 Matches. Relabel-Werkzeug nicht geprüft; BTD enthält keine Rochaderechte, betrifft (b) und (c) gleich.
- Danach nur den Gewinner-Labeltyp für H768 wiederholen (1 Lauf + 1 Match).
- Entscheidung: (b) oder (c) gewinnt im Match und bei Zeitkontrolle → Labels begrenzen. Bei gleicher Rechenzeit (mehr 2,5k gegen weniger 10k) separat prüfen.

### H-Rezept: Lernrate, Dauer, Warmstart oder Epochenwahl verschenken die Breite [H]
- Dafür: Val-Minimum bei noch hoher lr (~1,7e-4, aus der Cosinusformel); H768 startet aus einem H512-Optimum; frühere Rezeptwechsel wirkten stark; beste und letzte Epoche können verschieden spielen.
- Dagegen: H512 und H768 verlaufen fast gleich; nichts zeigt ein H768-spezifisches Rezeptproblem.
- **R1 (läuft):** best gegen best. Keine Zusatzkosten. Deutlich besser als −6,8 bei „letzte“ hieße: Epochenwahl relevant (beide Läufe haben andere Optionen, daher nur Hinweis).
- **R2:** H768 und H512 je mit lr 1e-4 und kurzem Cosinus (6 Epochen) auf 51 Mio. Kosten [S]: 4 Läufe, ~1,5–2,5 h GPU (kurzer Zyklus billiger), 2–4 Matches.
- **R3:** H768 von Null oder mit längerer Plateauphase gegen Warmstart. Erst nach R2; Kosten nicht belastbar schätzbar.
- Entscheidung: Ein Rezept hebt H768 gegen H512 über das Seed-Rauschen → Rezept begrenzt.

### H-Messung: Der Unterschied ist kleiner als Rauschen oder Messauflösung [H]
- **M1:** H512 mit Seed 7 (~40 min GPU + 1 Match). Ohne diesen Wert ist keine der Entscheidungen oben belastbar.
- **M2:** Val je Generation für vorhandene Netze (Eltern, H512, H768, H768 `epoch-01..20.pt`), ~2–4 min je Netz und Satz [S aus Exportdauer]. Zeigt, ob der Anstieg nach Epoche 5 nur auf Gen16 auftritt. Zeilen des versiegelten Sets vorher ausschließen.
- **M3:** Neuronen-Ablation (CPU-Minuten, kleines Skript): neue 256 nullen und Bewertungsänderung messen. Trennt „ungenutzt“ von „genutzt ohne Gewinn“.

## 3. Vorgeschlagene Reihenfolge
1. R1 abwarten (läuft), D1 (eingereiht).
2. M2, M3, T0: zusammen unter 1 h, kaum GPU; nicht neben laufenden Messungen starten.
3. M1.
4. T1 (beantwortet Teacher-Netz gegen Tiefe).
5. D2, danach R2.

## 4. Regeln für alle Arme
- Eine Änderung je Arm; gleiche Schritte; beste **und** letzte Epoche exportieren.
- Val-Verlust nur zur Diagnose; Übernahme nur mit Zeitkontrolle und zweitem Seed.
- Das versiegelte Set vom 22.12. und andere Holdouts weder für Training noch für die Rezeptwahl verwenden. Es stammt zudem aus Validierungsteilen und ist nicht unabhängig von der Epochenwahl.

## 5. Nicht geprüft
Trainercode nur auszugsweise; Val des Elternnetzes auf der Gen16-Validierung existiert nicht (die vorhandene Zahl 0,002984 gehört zur Gen14-Validierung und ist nicht vergleichbar). Laufende Matches nicht ausgewertet.
