# DataForge Ultra: Fundament (Entwurf)

Stand 23.12. **Nichts wurde ausgeführt**: kein Skript, kein Test, keine Messung. Code und Tests sind ungeprüft. Keine Elo-Zusagen.
Kennzeichnung: **M** gemessen (vorhandene Berichte) · **C** aus Quellcode gelesen · **A** abgeleitet/geschätzt · **H** Hypothese.

## 1. Befunde, die den Entwurf bestimmen

1. **Das Record hat eine Partienummer (C).** Bytes 28..31 = `u32 game_index` (`gen2-native/src/btdata_native.hpp`, `bt-nr/tools/nnue_pack.py`); `n6_native_qc.py` kopiert die Records unverändert. Das widerspricht `dataforge/PLAN.md` ("der Generator speichert keine") und der Auftragsannahme. Eindeutig nur **je Kampagne (Seed)**; global = (Kampagne, game_index). **Vor Nutzung an echten Daten prüfen (E0)**, auch ob die Pool-Dateien p0..p4 das Feld behalten. Rückfall: Brettsprung-Heuristik (> 6 Felder); die Methode steht im Manifest.
2. **Kein Ply, keine Rochade-, EP- oder Uhrfelder (C).** "Nachbarzeile" kann mehrere Halbzüge entfernt sein, weil Schach-, Schlag-, Umwandlungs- und |cp|>1000-Stellungen nicht gespeichert werden.
3. Verwandtschaft (M): 97,8 % der Nachbarn gehören zur selben Partie; Duplikate im Pool 0,66 %; 1,6 % der Validierung steht im Training, 97 % davon Endspiele.
4. Weniger Stellungen je Partie senkt den Fast-Zwilling-Anteil (M: A 9,0 %, B/C 5,2 %, D 8,0 %). Ob das Elo bringt, ist offen (Pilot A-D).

## 2. Datenfluss

Quarantäne-Packs → QC → Fast-Duplikate/Kappe je Partie (nur Train) → kanonischer Dedup mit Vorrang **Ausschluss > Validierung > Train** → optional Stichprobe → BTDATA1-Pack + Manifest. Records bleiben byte-gleich; der Trainer braucht keine Änderung.

| Modul (`dfu/`) | Inhalt |
|---|---|
| `records` | Dekodieren, QC, Partiesegmentierung, Ergebnis-Konsistenz, Split-Funktion des Generators |
| `keys` | Kanonische 64-Bit-Schlüssel |
| `scores` | Signale, R, LV, Kalibrierungs-Fit, reproduzierbare Stichprobe |
| `adaptive` | Relabel-Planung, Eskalation, Label-Overlay |
| `diversity`, `dedup`, `manifest`, `pipeline` | Filter, externer Dedup, Prüfsummen, CLI |

Noch nicht vorhanden: der Aufruf der Engine zum Relabeln (Muster: `n7_label_quality.label`, mit Lease) und Deep-Label-Speicherung je Stellung.

## 3. Entscheidungen und Formeln

### Identität, Symmetrien
- Farbsymmetrie: Schwarz am Zug → Reihen spiegeln, Farben tauschen. Score/WDL sind aus Zugsicht und bleiben. Netzeingabe identisch (A); der bisherige 25-Byte-Dedup übersieht diese Paare. Häufigkeit unbekannt.
- Linienspiegelung a↔h nur, wenn in **keiner** Orientierung Rochade möglich sein kann. Netzidentisch nur bei Königsspiegelung (arch 3), sonst näherungsweise; abschaltbar (`mirror_files`).
- Kollisionswahrscheinlichkeit 64 Bit bei n = 1e8: ≈ n²/2^65 ≈ 3·10⁻⁴ (A, gute Durchmischung vorausgesetzt).
- Fast-Duplikat (gleiche Partie, gleiche Zugseite): < 5 geänderte Felder gegenüber einer der letzten 8 behaltenen Zeilen (H, Schwelle frei).

### Leckschutz
- Split bleibt `sha256("seed:split:game") mod 100 < p`; mit `campaign_seed` wird er je Datei nachgeprüft (Abbruch bei Verstoß).
- Holdouts (versiegeltes 20k-Set, `n7/testset`, Kalibrierungsstellungen) als `exclude` (.btd oder Hex-Schlüssel); ohne Ausschlussliste baut die Pipeline nicht. Ausschluss wirkt auch auf Symmetriebilder. `.npy`-Sets vorher als .btd ablegen.
- Zusätzlich nötig (nicht im Code): verschiedene Seeds je Kampagne; gleiche Seeds mit gleichem Netz erzeugen gleiche Partien.

### Label-QC
Figurenzahl 2..32, je ein König, Nibbles/Füllbits, keine Bauern auf Reihe 1/8, |cp| ≤ 1000, wdl ∈ {0,1,2,255}, stm ∈ {0,1}, ein Ergebnis je Partie (aus Weiß-Sicht). Nicht geprüft: illegales Schach der nicht ziehenden Seite (bräuchte Zuggenerator).

### Reliability R und Learning Value LV (Gewichte unkalibriert, H)
p(cp) = 1/(1+e^(−cp/400)).
- u_search = |p(Label) − p(tief)| · u_static = |p(Label) − p(Netz)| · u_temporal = Abweichung zur Nachbarzeile derselben Partie (zugseitenkorrigiert) · u_outcome = |p(Label) − wdl/2|
- R = exp(−W · Σ w_i u_i / Σ w_i), Summen nur über vorhandene Signale, W = Σ aller w_i; w = (6; 2; 2; 0,5). Ohne Signal R = 0,5.
- Kalibriert ersetzt durch Ridge-Regression |p(Label) − p(Ref200k)| ≈ b0 + Σ b_i u_i.
- LV = R · (0,25 + min(Überraschung/0,25; 1)) · Seltenheit; Überraschung = |p(bestes Label) − p(Netz)|; Seltenheit = √(Median-Gruppengröße / eigene) nach Material, begrenzt auf [1/4; 4].
- Hard-Example-Konflikt: Uneinigkeit kann schweres Beispiel **oder** falsches Label sein. Regel: erst tiefer suchen, dann hoch gewichten.
- Stichprobe: 70 % uniform, 30 % nach LV (Efraimidis-Spirakis, Zufall aus (Seed, Schlüssel)). Ohne Netz-/Tiefenwerte nutzt die Pipeline nur temporal, outcome, Seltenheit. Standard: `value_share = 0` (aus).

### Adaptive Teacher-Suche
Stufen 2.500 (vorhanden) → 10.000 → 40.000; 200.000 nur für Kalibrierung/Holdout. Priorität = Unsicherheit · (0,25 + LV); **10 % des Budgets zufällig** (unverzerrte Fehlerschätzung, Kontrollarm). Eskalation, wenn |Δp| > 0,08 zwischen Stufen (H). Zeilen mit möglichem Rochaderecht werden offline nicht relabelt (bleiben erhalten). Tiefer Score außerhalb ±1000 → Zeile entfällt, wie im Generator.
Risiko: Selektives Relabeln mischt Label-Skalen und entfernt selektiv große Werte; Score-Verteilung je Arm berichten. Sauberer wäre Adaptivität **im Generator** (voller Zustand, Signal: Bestzugwechsel/Score-Schwankung je Iteration); das braucht eine Engine-Änderung.

## 4. Skalierung auf 100 Mio. (A, nichts gemessen außer markiert)

| Posten | Größe |
|---|---|
| Records 32 B | 3,2 GB; Ausgabe nochmals ≤ 3,2 GB |
| Dedup-Scratch 19 B/Zeile | 1,9 GB; 64 Partitionen à ~1,6 Mio. ≈ 30 MB (+ Sortierpuffer ~3×) |
| Masken | 0,1 GB |
| Sidecar (Schlüssel, R, LV, tiefes Label) | ~14 B → 1,4 GB (noch nicht implementiert) |
| Platte gesamt | ~10 GB plus Quarantäne-Blöcke |
| RAM | Blöcke à 1 Mio. ≈ 1 GB temporär; Stichprobenschritt (`train_rows`) ≈ 3-4 GB |
| Python-Verarbeitung | **H**: Fast-Duplikat-Schleife ~5-20 µs/Zeile → 10-35 min einkernig; Rest im Minutenbereich. Messen (E0) |

| Rechenzeit | Schätzung |
|---|---|
| Erzeugung, jede Stellung (M 3.258/s) | ~8,5 h |
| Erzeugung, ~10 je Partie (Schätzung PLAN ~720/s) | ~39 h |
| Relabel 5 % mit 10k (angenommen ~8 Mio. Nodes/s gesamt) | ~1,7 h |
| Relabel 1 % mit 40k | ~1,4 h |
| Relabel 100 % mit 10k | ~35 h |

Engpass ist die Erzeugung unabhängiger Partien, nicht Verwaltung oder selektives Relabeln (A). Für > 500 Mio. Zeilen `partition_bits` erhöhen und die Stichprobe partitionsweise statt im RAM bilden.

## 5. Reproduzierbarkeit
Manifest: Konfiguration inkl. Seed, SHA-256 aller Eingaben, Ausschlüsse, Ausgaben und des `dfu`-Codes, NumPy-Version, Ablehnungszähler; keine Zeitstempel. Gleiche Eingaben → gleiche Bytes (Test vorhanden, nicht gelaufen). Blockgrenzen teilen vereinzelt Partien; `chunk_rows` ist Teil der Konfiguration.

## 6. Versuchsplan (Kriterien vorab festgelegt)

Allgemein für Trainingsarme: gleiche Zeilenzahl, gleiches Startnetz, gleiche Schritte, gemeinsame Validierung, Seed 6. "Besser" nur, wenn gegen die Kontrolle unter **Zeitkontrolle Untergrenze > 0** und mit Seed 7 bei Fixed Nodes Punkt > 0. Loss entscheidet nicht. Kein Champion-Wechsel. Versiegelte Sets nur einmal, am Ende. Nichts parallel zu TC-Benchmarks.

| Nr. | Test | Kriterium | sonst |
|---|---|---|---|
| E0 | Unit-Tests; `game_index` auf allen Pool-Dateien gegen Heuristik; Durchsatz an 1 Mio. Zeilen; Anzahl Zusatz-Duplikate durch Symmetrie | Tests grün; ≥ 99,9 % der Partie-Läufe mit einheitlichem Ergebnis; keine Split-Verstöße | Fehler beheben, Heuristik nutzen |
| E1 | R kalibrieren: neues 20k-Entwicklungsset (nicht das versiegelte), 200k-Referenz; Fit auf 10k, Prüfung auf 10k | Spearman(Vorhersage, Fehler) ≥ 0,2 **und** Fehler im obersten Dezil ≥ 2× Mittel | R nicht zur Auswahl verwenden |
| E2 | Fehlerreduktion 10k/40k gegen 200k-Referenz | 10k senkt den mittleren quadratischen p-Fehler um ≥ 25 % | kein Relabel-Training |
| E3 | Arme: Original · 5 % zufällig 10k · 5 % nach Priorität 10k | Priorität schlägt Original **und** Zufall (Regel oben) | einfachere Variante behalten |
| E4 | LV-Stichprobe (30 %) gegen uniform | Regel oben | `value_share = 0` |
| E5 | Fast-Duplikat-Filter gegen Kappe-10 (Arm C) | erst nach Ergebnis des Piloten A-D; Regel oben | Kappe behalten |

Für E3-E5 zusätzlich Vergleich bei **gleicher Rechenzeit**; Gewinn bei gleicher Zeilenzahl allein rechtfertigt kein Skalieren. Screening: 3.000 Fixed-Node-Paare (≈ ±6 Elo, A laut Roadmap); kleinere Effekte sind damit nicht auflösbar.
