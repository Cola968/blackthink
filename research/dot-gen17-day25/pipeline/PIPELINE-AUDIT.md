# GEN17–Pipeline: Ursachenanalyse 25.12. (technisch, keine Elo-Behauptung)

**Keine Trainingsfreigabe.** Kein Optimizerschritt, keine neue Netzdatei, kein Transfer. Eigene vorhandene Quarantäne-Kohorten und eigenes Gen13-Netz. 7.840.000 tatsächlich gezählte Suchknoten, 1 Worker. Die zwei 10k-Kohorten werden separat berichtet (keine Behauptung global disjunkter Games). Referenz auf private GitHub-Dateien bei Commit `19a7f870727ff739072eed212ec4dafa7714c971`.

## P0. Echtes Regelzustandsproblem bei Rekonstruktion aus 32-Byte-Packs

`tools/gen17/own_label.py` (`5c03dedca5f393558b84ae29a8996c8f8fd7d79e`) rekonstruiert aus BTDATA1 nur Figuren und STM, setzt `BB_CORNERS` und reinigt anhand Figurenstellung; tatsächliche Rochaderechte, en passant, Halbzugzähler und Vorgeschichte fehlen. Dass die Eingabe des NNUE keine Rechte/EP enthält, ist kein Grund, den Such-Teacher auf einen anderen Regelzustand anzusetzen.

| Vergleich echte FENs / Claude-Rekonstruktion | Eigene breite 10k | Eigene staged 10k |
|---|---:|---:|
| Abweichende Rochaderechte | 83 | 74 |
| Legal EP entfernt | 18 | 14 |
| Abweichende legale Zugmenge | 34 | 31 |
| Originaler Teacher-Bestmove fehlt | 7 | 6 |
| Halbzugzähler ≥80 zurück auf 0 gesetzt | 55 | 72 |

Deterministisch gewählte **betroffene** 98 Positionen aus breiter Kohorte, frische FEN-Suche in beiden Armen 40k exakt, gleicher Teacher/Binary: 51,12cp MAE, Max 1180cp, 24 Bestmove-Abweichungen, 14 ≥100cp; **vier rekonstruierte Bestmoves illegal in wahrer FEN**. Darunter 34 Positionen mit schon vor der Suche unterschiedlicher legaler Zugmenge: 89,21cp MAE. Selektierter Stress-Test, keine geschätzte Quote für Claudes tatsächlichen gesamten Korpus. Vorgeschichte wurde im A/B für beide Arme nicht wiedergegeben; daher zusätzlicher nicht erfasster Repetitionseffekt möglich.

**Fix:** Jede Zeile vor Neulabeln über unveränderliche Original-ID an echte FEN + legalen Zugverlauf binden. FEN und Replay müssen passen; kein Rekonstruieren von Rochaderechten, kein erfundener WDL. Falls ältere Daten keine Rohpartien / echten Rechte haben, entsprechende Daten eindeutig als eingeschränkte historische Label-Provenienz kennzeichnen; für neue streng kontrollierte Vergleiche die eigenen vollständig replaybaren Positionen bevorzugen. Bestehende Recherche nicht ohne Evidenz verwerfen; tatsächlichen Anteil/Einfluss nach Original-ID messen.

## P0. Tiefenvergleich braucht echte Paaridentität, nicht nur gleichen Seed

`tools/gen17/own_targets.py` (`97dac0cd4b70d5bd390ef61ef1415d9b6f75ac56`) filtert Mate/missing unabhängig je Tiefe. `tools/research_scaling/run.py` (`8a3fa411a1b6b732495af7873cdf2d61a61e56f9`) sampelt danach aus jeweiligem post-filter Array. `tools/gen17/night8.sh` (`a5ef89eca6f4c54488e330d43c8b044e611a8834`) nutzt jeweils 255k, aber keine Membership-Parität zwischen den beiden gepackten Armen. Ein gleicher Seed reicht nicht. Eigene 10k Analogie 40k / 160k: ein einziges asymmetrisch maskiertes Mate-Ergebnis ergibt für 9.800 unabhängig gleich gesampelte IDs nur 9.629 Überlappungen; staged 10k mit null asymmetrischen Mates bleibt exakt. Claudes reale Masken/Arrays nicht gemountet; also Risiko, keine Behauptung seines Experiments sei nachweislich fehlerhaft.

**Fix:** Einmal gemeinsame Original-ID-Schnittmenge aus beiden Validitätsmasken und tatsächlichem Ausschluss-Gate bestimmen, dann einmal Mitgliedschaft sampeln, identische Reihenfolge übernehmen. Alle BTDATA1 Bytes außer CP-Feld 24:26 bitidentisch; exakt gleiche Original-IDs, Spiel-ID und devval. `matched_pair_contract.py` testet diese Invarianten (5 Negativfälle, synthetisch, kein Pack). Soll auf tatsächlichen 20/80k-Packs verifiziert werden, bevor der Vergleich als exakt gepaart bezeichnet wird. Bestehende Kennzahlen nicht stillschweigend neu berechnen oder überschreiben.

## P1. Sehr kurze, große Batches können QAT ausbremsen

Gen13-c0 ist von einem BNN exakt auf das Integer-Raster zurückgesetzt, keine ursprünglichen float-Mastergewichte/Momente. Festes Raster QA=255, QB=64, Halbschritte FT 0,001960784, W1 0,0078125. Für Claudes `elite-b.json` (`bf57c6563dc97276bf71c5dbcb34341080f79bc1`) und night8 (255k, visits1M, batch8192, 4 Epochen) tatsächliche Vollbatch-Rechenarbeit 124 Optimizerschritte mit 1.015.808 Exposures. Cosine LR3e−5→0,1× summiert **nominal** 0,0020595 (105,0% FT-Halbraster; 26,36% W1-Halbraster); LR1e−5 nur 0,0006865. Nicht tatsächliche AdamW-Gewichtsdifferenzen; vorzeichenwechselnde Gradienten oder adaptive Momente ändern das. Alternative Hypothese für flachen Elo: trotz vieler Besuche ändert sich das exportierte Netz zu wenig oder inkonsistent.

Eigener 250k erster Durchgang 4096/1024/256 Batch → 61/244/976 Schritte bei jeweils 249.856 Exposures. LR3e−5 nominal 0,00102/0,0040395/0,0161175. EMA(0,99) hält auf 61 Schritten noch 54,17% ursprüngliches Gewicht, bei 244 Schritten 8,61%. Daher Batch/LR/EMA nicht blind aus langen Läufen übernehmen. Erst LR auf festem Batch, danach **ein isolierter** Batchvergleich mit gleichem kontrolliertem Exposurebudget, gleicher Mitgliedschaft/Seed. Vor Elo-Test exportierte Grid-Änderungsraten je Tensor/Bucket plus absolute CP-Drift gegen Gen13 berechnen. `grid_delta_audit.py` prüft BNN-Header und interne Checksumme, vergleicht **Payload** statt bloß Datei-SHA: geänderte Provenienz kann Datei-SHA verändern, obwohl sämtliche quantisierten Gewichte gleich bleiben. Selbsttest 5 Fälle bestanden, keine BNN geschrieben.

## P1. Tiefere Ziele als Gradientensignal, nicht nur CP-Fehler

1.250 unveränderte game-disjunkte technische devval-Positionen, unabhängige Integer-NNUE Berechnung (Gen13 SHA134fc41..., 32/32 exakte Engine-Eval-Parität) vs gleicher Teacher 400k: statisch MAE 168,55cp, 40k 53,12cp,80k 41,20cp,160k 28,76cp. Analytisch d(sigmoid²-MSE)/d(logit) bei unverändertem statischem Gen13. **Keine Rückpropagation oder Parameterupdates:**

- 40k vs 400k Referenz: Gradientenrichtung in 134/1250 entgegengesetzt; 160k vs 400k nur 74/1250. Mittlere absolute Derivatenabweichung .00987 vs .00554.
- 98 Positionen mit |40k−160k|≥100cp: Richtungsfehler 18 vs 3; Derivatenabweichung .02946 vs .00883.
- Ausgabebuckets: NPM-Bucket 0 nur 61, Bucket 7 346 Positionen in diesem Sample. Static-vs-400k MAE 186,2cp bzw86,7cp; geringe Materialhäufigkeit und statische Fehler sprechen für isolierte Endspiel-/Material-Balance, nicht für künstliches Erzwingen aller Bins.
- Pure clipped-square NNUE: 58,5–62,6% Akkumulator-Kanäle im nichtpositiven Bereich, sehr wenige oberhalb Sättigung. Das ist eine Beobachtung, nicht automatisch ein defektes Netz. Gradientendämpfung aus sigmoid²-MSE ist per Definition zustandsabhängig. Separate Loss-/Bucket-Hypothesen erst nach Baseline.

400k bleibt gleicher Teacher, nicht unabhängige Wahrheit. Eine gezielte separate Instabilitätsstrategie muss Auswahlentscheidung mit billigem vorher bekannten Signal treffen, bei gleichem tatsächlichen Budget wie Kontrolle, auf unbenutztem devval. Keine Rangfolge nach bereits gemessenem 400k-Fehler als angeblich prospektive Auswahl.

## P2. V9-Wrapper: konkrete Grenzen vor AVG/EMA/Stop-Befunden

- V9 trainiert genau 1 Epoche, Milestones 25/50/100%. `nnue_train.py` validiert erst am Epochenende, also kann `early_stop_patience=2/3` nicht während dieses ersten Screenings wirksam werden. `best.pt` ist in 1-Epochen-Run das finale Netz, nicht unabhängig gewählte Zwischenstufe. Vorab feste kurze Milestones; kein behaupteter Early-Stop bei fehlenden Zwischenmessungen.
- V9 bietet nur 3 Checkpoints, kein AVG5; AVG3 aus 25/50/100% ist nicht dasselbe wie drei reife Epochen. Erst nach realem erfolgreichen Lauf mit kompatiblen Checkpoints vorab fünf feste Stufen (z.B. 20/40/60/80/100%, mindestens fünf distinct steps) oder ein enger spätes Fenster registrieren. AVG3 und AVG5 float-Mastergewichte **innerhalb desselben Runs/Seeds** und identischem Init-, Pack-Hash, arch/scheme/hidden/QAT/residual/config, exakt identische Tensorstruktur, finite Werte, monotone Schritte; keine Optimizer-Mittelung, keine Mischung von Seeds/Architekturen/LRs. EMA als unabhängige Evaluationskopie aus passender Fortsetzung, nicht auf BNNs mitteln. Alle exportierte Kandidaten echte Q3/Engine-Parität und Grid-Telemetrie; kein Release.
- V9 LR CLI erlaubt 1/2/3e−5, Dual-Launcher startet standardmäßig 1/3e−5. Lambda-CLI erlaubt 0/.2, nicht gewünschte .025/.05. .2 nicht als „klein“ ausgeben; WDL0 zuerst, separate experimentelle Erweiterung und Tests erst danach. 5e−5 nur wenn niedrigere Raten und vorhandene negative Ergebnisse diese Frage offenlassen.

Artefakte: `PIPELINE-TECHNICAL-REPORT.json` SHA `1a55b19fb11cc329f6039bd08b1de23912d5951e6870684e471ca2f06dad8ca0`; `audit_pipeline.py` SHA `0e6b936d22b2d0e0a109ee17c3993c845f0b39592271335f706c7306a0694269`; `matched_pair_contract.py` SHA `a633c55c9237c0b0c74d2430d8604b3699a122a29f7437afae076435aa7eaf05`; `grid_delta_audit.py` SHA `e5bb5062e1bfbddab42af8544b2819a8034d9eea92fe64ff4fdf53463219e499`. Private FEN pairing file paths not shared externally. Explicitly no changes to main/Champion or training gate.
