# NNUE-Architektur jenseits H768: Analyse und Vorschläge (Stand 23.12.2026)

Nur gelesen, nichts ausgeführt, gebaut oder trainiert. `W` = Arbeitsverzeichnis. Keine Elo-Schätzungen.
Ergänzt `agents\nnue-evolution\ANALYSE.md` (Breite, Rezept, Testsatz, Rauschmaß, Neuronen-Ablation) und `agents\search-perf\ANALYSE.md` (Build-Flags, Profil, Lazy, Refresh-Kacheln); beides wird hier nicht wiederholt.
**[B]** = im Code oder in Dateien belegt, **[H]** = Hypothese, **[R]** = Überschlagsrechnung.

## 0. Ausgangslage
- [B] BT-A3: (6144 -> H)x2 -> 1, SCReLU, 8 Königs-Buckets mit Spiegelung, 8 Ausgabe-Buckets nach Nicht-Bauern-Material, QA 255 / QB 64 / SCALE 400 (`W\bt-max-lazy\src\nnue.cpp:38-75, 251-345`, `nnue.hpp:23-33`).
- [B] Königs-Buckets (`nnue.cpp:46-50`): 4 Reihenpaare x 2 Linienpaare. In `W\gen2-run\n7\analysis\plasticity.json` (Mirror AVG3, 20.000 Val-Stellungen, Seite am Zug) liegen die Stellungen so: Reihen 1-2: 7269 + 8437 (78,5 %), 3-4: 15,5 %, 5-6: 4,8 %, 7-8: 90 + 138 (1,1 %).
- [B] Dort keine toten, seltenen oder gesättigten Neuronen, kein Paar mit |r| > 0,95; mittlere Aktivierung 0,035, Median-Aktivierungsrate 36 %; effektiver Rang 264 von 512, Participation Ratio 94.
- Deutung [H]: Ein offensichtliches Pruning-Potenzial gibt es nicht. Die Varianz ist aber konzentriert; „alle Neuronen aktiv“ heißt nicht „alle nützlich“.

## Gemeinsames Testprotokoll (für alle Trainings- und Architekturarme)
1. Kontrolle mit gleichem Pack, Seed, Schrittzahl, Startnetz; eine Änderung je Arm.
2. Export-Gate: Gitterabweichung <= 1,0-1,5 cp, Engine = Python-Referenz, AVX2 = skalar.
3. Fixed 25k, 1.000 Paare (~25 min bei 12 parallel): weiter nur bei KI-Untergrenze > 0 gegen die Kontrolle. Bei reinen Tempoänderungen oder langsameren Netzen ist fixed-node nur Vorfilter.
4. Übernahme nur mit TC-SPRT [0,+5] bei 10+0,1 (1-3 h) und zweitem Seed.

Trainingskosten [B, aus Roadmap]: H512 auf 51-57 Mio. Zeilen ~35-37 min GPU. Nichts neben dem laufenden Benchmark starten.

## Rangfolge

| Rang | Vorschlag | Engine-Änderung | Aufwand | GPU |
|---|---|---|---|---|
| V0 | Diagnosen | keine | 0,5 Tag | 0 (CPU) |
| V1 | Virtuelle Features (vorhanden) + Grenzfix | keine | 2 h | 2 x 35 min |
| V2 | Faktorisierter Ausgabekopf | keine | 0,5 Tag | 2 x 35 min |
| V3 | PSQT-Direktpfad | Format + Kernel | 2 Tage | 2 x 40 min |
| V4 | Neuer Königs-/Ausgabe-Bucket-Schnitt | klein | 1 Tag | je Schnitt 35 min |
| V5 | Pairwise + Schichtstapel + Sparse-Int8 | groß | 1-2 Wochen | Studie 3-4 x ~40 min |
| V6 | Bauernpaar-, dann Threat-Merkmale | groß | 1-3 Wochen | offen |

Aufwände sind grobe Schätzungen.

## V0. Fehlende Diagnosen (Voraussetzung für V2, V4, V5)
- **Stand:** `nnue_plasticity.py` misst Aktivierung und Königs-Bucket-Nutzung.
- **Schwäche:** Nicht gemessen sind: Stellungen und Fehler je Ausgabe-Bucket, Fehler je Königs-Bucket, Anteil Gewichte an der Clip-Grenze (W0 505, W1 127 im Gitter; `nnue_train.py:247-253`), Anteil Null-Aktivierungen und Null-4er-Gruppen (für V5).
- **Vorschlag:** ein Nur-Lese-Skript über `best.pt` und den Testsatz, partieweise gestreut (nicht die ersten 200k Zeilen).
- **Nutzen:** entscheidet ohne GPU, welche der folgenden Arme Sinn haben. **Risiko:** keines.
- **Abnahme:** Tabelle je Bucket mit Anzahl, MSE und mittlerer |Abweichung| gegen die tiefe Referenz.

## V1. Feature-Faktorisierung (virtuelle Features)
- **Stand:** [B] Implementiert (`--virtual-features`, `nnue_train.py:196-204`; Falten: `tools\n7_fold_virtual.py`), Smoke-Test bestanden (`gen2-run\n7\smoke\smoke.log`, 21.12.). Einen Stärketest habe ich nicht gefunden.
- **Schwäche:** Jeder Königs-Bucket lernt seine 768 Zeilen allein; die Reihen-5-8-Buckets sehen 5,9 % der Stellungen (Abschnitt 0). Das Kriterium aus `docs\V0.7\FACTORIZATION-...md` (seltenste 2 Buckets < 3 %) ist mit 1,1 % erfüllt.
- **Grenzfehler im Trainer [B, Code]:** `ft` und `vft` werden getrennt auf ±1,98 geklemmt (`:249-251`), die Summe kann ±3,96 erreichen (q = 1010). Der Loader verlangt |b0| + 40 x max|w0| <= 32767, also max|w0| <= ~806 bei |b0| = 505 (`nnue.cpp:167-172`). Ein gefaltetes Netz kann beim Export abgelehnt werden. Kein stiller Fehler, aber ein verlorener Lauf.
- **Vorschlag:** Vor dem Lauf die Summe in `ft_weight()` und im Falten auf ±CLIP klemmen (Kontrolle bleibt bitgleich, weil der Zweig nur mit Schalter aktiv ist). Dann Arm mit und ohne `vft`.
- **Nutzen [H]:** stabilere Gewichte in datenarmen Buckets. Begrenzt, da diese selten vorkommen; Inferenzkosten null.
- **Aufwand:** 2 h. **Risiko:** niedrig; Warmstart aus trainiertem Netz (vft = 0) kann den Effekt klein halten.
- **Compute:** 2 x ~35 min GPU + Match.
- **Test/Abnahme:** Protokoll oben; zusätzlich Fehler in den Buckets Reihen 3-8 (V0) besser als Kontrolle, in Reihen 1-2 nicht schlechter.
- **Abhängigkeiten:** V0 für die Bucket-Auswertung; laufender H768-Vergleich nicht nötig.

## V2. Faktorisierter Ausgabekopf
- **Stand:** [B] 8 unabhängige Köpfe `w1[8, 2H]` (`nnue_train.py:193`).
- **Schwäche [H]:** Jeder Kopf wird nur aus seinem Materialbereich gelernt; Nachbarbuckets teilen nichts. Verteilung ungemessen (V0).
- **Vorschlag:** nur im Training `w1_eff[b] = w1_shared + w1_delta[b]`, ebenso b1; Summe klemmen (|q| <= 127) und erst dann fake-quantisieren; beim Export falten.
- **Nutzen [H]:** glattere Köpfe in seltenen Buckets. **Aufwand:** 0,5 Tag samt Paritätstest. **Risiko:** niedrig; AdamW behandelt die Summe anders als einen einzelnen Parameter, daher ist es auch eine Rezeptänderung.
- **Test/Abnahme:** wie V1, Auswertung je Ausgabe-Bucket. **Compute:** 2 x 35 min. **Abhängigkeiten:** V0; nicht im selben Arm wie V1.

## V3. PSQT-Direktpfad (materialnaher Kurzschluss)
- **Stand:** [B] Die gesamte Bewertung läuft durch H geklemmte, quadrierte Neuronen.
- **Schwäche [H]:** Material und Feldwerte belegen Kapazität und stoßen an die Klemmung; große Vorteile sind schwer linear darstellbar.
- **Vorschlag:** je Merkmal zusätzlich 8 Skalare (je Ausgabe-Bucket), als eigener int32-Akkumulator: `eval += (psqt_stm[b] - psqt_nstm[b]) / 2`. Init mit 0 = funktionserhaltend.
- **Nutzen [H]:** frei werdende Neuronen für Stellungsmerkmale. [R] Update-Mehrkosten ein AVX2-Register je Zeile gegen 32 bei H512.
- **Aufwand:** ~2 Tage (Trainer, Export, neue Formatversion, Loader mit eigener Überlaufgrenze, `update`/`refresh`/Finny in `evaluator.cpp:31-55`, Paritätstests).
- **Risiko:** mittel (Format, Ganzzahlskalierung).
- **Compute:** 2 x ~40 min. **Test:** Protokoll oben, plus NPS. **Abnahme:** TC bestanden; NPS-Verlust <= 3 %; Fehler in materiell unausgeglichenen Stellungen nicht schlechter.
- **Abhängigkeiten:** Formatfreigabe; sinnvoll vor V5, weil V5 den Pfad mitnutzen kann.

## V4. Bucket-Schnitte
### V4a Königs-Buckets
- **Stand/Schwäche:** [B] Gleichmäßige Reihenpaare; 78,5 % der Stellungen fallen in nur zwei Buckets (Reihen 1-2), vier Buckets teilen sich 5,9 %. Grund- und zweite Reihe werden nicht unterschieden.
- **Vorschlag:** 8 Buckets beibehalten, anders verteilen, z. B. Reihe 1 mit drei Linienklassen (nach Spiegelung a, b, c-d), Reihe 2 zwei, Reihen 3-4 zwei, Reihen 5-8 einer. Die genaue Tabelle aus der Königsfeld-Verteilung über das Trainingspack ableiten (CPU). Gleiche Dateigröße, gleiches Tempo; neue Feature-Set-Kennung.
- **Nutzen [H]:** feinere Unterscheidung dort, wo die Stellungen liegen. Gegenrisiko: Endspiele mit aktivem König verlieren Auflösung; häufigere Bucket-Wechsel erhöhen Refreshes.
- **Aufwand:** 1 Tag (`king_state`, `decode` `nnue_train.py:156-163`, Warmstart-Abbildung alt -> neu durch Kopieren/Mitteln, Parität, Finny-Slots).
- **Compute:** ~35 min je Schnitt; höchstens zwei Schnitte. **Abnahme:** TC bestanden, Endspielsuite nicht schlechter.
- **Abhängigkeiten:** nach V1 (Faktorisierung macht feinere Schnitte erst datenverträglich). Der Warmstart ist nicht funktionserhaltend, die Kontrolle braucht daher gleich viele Schritte vom selben Elternnetz.
- **Nicht empfohlen:** mehr als 8 Buckets, solange V1 nicht wirkt (Netzgröße und Datenbedarf steigen).

### V4b Ausgabe-Buckets
- **Stand:** [B] `npm/8`, 0..7 (`nnue.cpp:65-71`); Bauern zählen nicht, alle Bauernendspiele teilen Bucket 0 mit Stellungen bis npm 7.
- **Vorschlag:** erst V0. Nur bei klar ungleicher Belegung oder Fehlerspitze ein neues Schema (Flag-Wert 2), z. B. Quantile oder Damen-/Turmklassen. Die in `NNUE-SCALING-CAMPAIGN.md` genannte Variante mit 4 gebundenen Buckets ist ohne C++ testbar.
- **Aufwand:** 0,5 Tag. **Risiko:** niedrig. **Compute/Abnahme:** wie V2. **Abhängigkeiten:** V0, V2.

## V5. Pairwise-Akkumulator, Schichtstapel, Sparse-Inferenz
- **Stand:** [B] Eine lineare Ausgabeschicht (`nnue.cpp:323-345`); Wechselwirkungen zwischen Neuronen kann sie nicht darstellen. Roadmap stuft Mehrschicht/Pairwise/Sparse als zurückgestellt ein.
- **Schwäche [H]:** Mehr Breite verteuert jedes Update; zusätzliche Tiefe nur den Ausgang.
- **Vorschlag, stufenweise:**
  1. Offline-Studie in PyTorch (float): (a) 1024x2 -> 1 gegen (b) 1024 paarweise multipliziert (512 je Seite) -> 16 -> 32 -> 1, Köpfe je Ausgabe-Bucket. Kontrolle H512 und H768, gleiche Daten.
  2. Nur bei Gewinn: Quantisierung (u8-Aktivierung 0..127, int8-Gewichte; `maddubs` bleibt so ohne Sättigung), dann NPS-Prototyp.
  3. Sparse: nur Nicht-Null-4er-Gruppen in die erste dichte Schicht.
- **Kosten [R]:** 1024 u8 -> 16 Ausgänge dicht ~1.500 AVX2-Instruktionen, bei 25 % belegten Gruppen ~400 plus Indexsuche; heutiger Ausgang bei H512 ~400. Die Belegung ist ungemessen (V0). Ohne AVX-512/VNNI ist das der kritische Punkt. Dazu kommt das Update eines 1024er Akkumulators (~doppelt gegen H512).
- **Für das heutige Netz lohnt Sparse nicht [B]:** es gibt keine dichte Folgeschicht, die Spalten überspringen könnte.
- **Nutzen [H]:** mehr Ausdrucksstärke je Akkumulator-Byte. **Aufwand:** Studie 1-2 Tage, Integration 1-2 Wochen. **Risiko:** hoch (Tempo, Quantisierung, Überlauf, Datenbedarf).
- **Compute:** Studie 3-4 Läufe zu je ~40-70 min.
- **Abnahme Stufe 1:** Fehler gegen die tiefe Referenz auf dem unabhängigen Testsatz besser als H768 um mehr als das Doppelte des Seed-Rauschens. Stufe 2: int gegen float <= 0,5 % MSE, NPS nicht schlechter als H768. Stufe 3: Protokoll oben.
- **Abhängigkeiten:** H768-TC-Ergebnis, unabhängiger Testsatz, Seed-Rauschmaß.

## V6. Neue Eingangsmerkmale
- **Stand:** [B] Nur Figur x Feld, relativ zum Königs-Bucket. Roadmap S9/S10: Threats (~-14 % NPS im Prototyp, kein Elo-Beleg), Pawn-Pairs geplant.
- **Schwäche [H]:** Bauernstruktur und Angriffsbeziehungen muss das Netz aus Einzelfeldern über eine Schicht rekonstruieren.
- **Vorschlag:** zuerst Bauernpaare (gleiche/benachbarte Linie, eigen/gegnerisch), bucket-unabhängig: Änderung nur bei Bauernzügen/-schlägen, aus BTD rekonstruierbar. Threats erst danach als Offline-Studie.
- **Nutzen [H]:** bessere Struktur- bzw. Taktikbewertung. **Aufwand:** 1 Woche (Bauern), 2-3 Wochen (Threats). **Risiko:** hoch.
- **Technische Folgen [B]:** `MAX_ACTIVE` 32, `ACC_BOUND_TERMS` 40 und die int16-Überlaufgrenze (`nnue.hpp:30-31`) gelten dann nicht mehr; `FeatureDelta` fasst nur 2+2 Zeilen (`nnue.hpp:86-89`). Rochade-/EP-Rechte fehlen im BTD-Format (Roadmap D5) und wären ein eigenes Datenprojekt.
- **Compute:** Offline 2 x ~1 h [H]; Dekodierung im Trainer vermutlich der Engpass.
- **Abnahme:** Offline wie V5 Stufe 1, dann NPS und TC.
- **Abhängigkeiten:** V1; unabhängiger Testsatz.

## Vorerst nicht ändern
- **Aktivierung:** SCReLU ist integriert, ganzzahlig exakt und bei H512 ohne tote Neuronen. Ein CReLU/SCReLU-Tausch allein hat keinen erkennbaren Anlass; in V5 entscheidet die Studie.
- **Quantisierung:** int gegen float +0,08 bis +0,27 % Val-MSE (nnue-evolution 1.2). Int8-Eingangsgewichte wären ein Tempoprojekt mit Genauigkeitsverlust; erst nach Profil (search-perf P2). Clip-Anteil in V0 mitmessen.
- **Bessere Nutzung vorhandener Neuronen** (Pruning, Re-Init, Sparsity-Strafe): kein Anlass laut Abschnitt 0; erst die Ablation aus nnue-evolution Prio 6. Eine L1-Strafe auf Aktivierungen nur zusammen mit V5 prüfen.
- **H1024/H2048:** durch Roadmap S22/E6 abgedeckt.

## Empfohlene Reihenfolge
1. V0 (CPU, sobald der Benchmark beendet ist).
2. V1 mit Grenzfix; danach V2 als eigener Arm.
3. Je nach V0: V4b, dann V4a.
4. V3, wenn eine Formatänderung freigegeben ist.
5. V5-Studie erst nach H768-TC-Ergebnis und versiegeltem Testsatz; V6 zuletzt.

## Lizenz
Alle Vorschläge sind allgemein bekannte Verfahren und als Eigenimplementierung auf eigenen Daten gedacht: kein fremder Code, keine fremden Netze oder Daten (geschlossene Quelle bleibt möglich; rechtlich nicht geprüft).

## Nicht geprüft
`plasticity.json` ist eine einzelne 20.000er-Stichprobe; Königsfeld-Verteilung je Feld, Ausgabe-Bucket-Belegung und Clip-Anteile liegen mir nicht vor. `nnue_train.py` und `nnue_export.py` nur auszugsweise gelesen; der Engine-Stand entspricht `bt-max-lazy`.
