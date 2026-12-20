# Release-Restplan v0.6 – Version 2 (2026-12-19 ~21:25)
Nichts veröffentlicht/übermittelt/eingereicht. Laufzeiten = Prognosen (aus gemessenen Läufen abgeleitet, wo angegeben). Keine absolute oder CCRL-Elo-Angabe; interne Gewinne sind relative Elo gegen einen lokalen Gegner.

## A000. Einfrierung (Anordnung des Eigentümers, 2026-12-19 ~21:55)
Test-Binary **`af5fc64c1bc429e48ba3198ec813bfa2ec00a8af1e6291ea941dd65210c3dbb6`** + Netz A11W `dbf0e5be…` + Paket-Defaults (Singular=1) ist ab jetzt **eingefroren**. Änderung nur, wenn Codex' Prüfung des isolierten TT-Patches (Branch claude/n6-v06-rc2-ttfix, 7b4b47f) einen konkreten Fehler belegt; dann neuer Hash und Wiederholung der binärgebundenen Prüfungen. Reihenfolge: Codex-Review -> Claude: 08:50 Pause-Marke, 09:00 R0/R3 (exklusiv), dann Autoload/Perft/UCI/Optionen-QA, Regression, NPS, Threads>1-Check (Helper-Histories) -> Gen13-Training und -Bewertung -> Release-Empfehlung mit Begründung. Keine zusätzlichen Studien/Infrastruktur ohne konkreten Fehler. Ruhebeginn 22:20 unverändert.

## A00. TT-Regression und RC3-Kandidat (2026-12-19 ~21:40; Lease-Fenster cpu_fixed 1 Einheit, ~21:30-21:38, vor 22:20 beendet)
Stand: RC2 = 32cb04b (Netzlade-Warnung, bestätigt reproduziert). Hier: Befund V1 geprüft, **Patch isoliert** auf Branch `claude/n6-v06-rc2-ttfix` (Parent 32cb04b), nur `tt.cpp/tt.hpp/search.cpp` (+1 Bedingung) und Test `tests/test_tt_halfmove.cpp`.
**Code vor dem Patch (Test `release-test/test_tt_halfmove.exe`, 9 Gruppen, auf dem alten Verhalten):** Eintrag bei halfmove 0 gespeichert ist bei halfmove 63 ein Treffer und umgekehrt (63↔0), 63→64, 64↔65, 99 getrennt; Mattwerte positiv/negativ laufen int16-sicher durch `score_to_tt/from_tt`; ein bei halfmove 0 gespeichertes 37-Halbzug-Matt wird bei halfmove 63 als Treffer geliefert, und der Haupt-Such-Cutoff (`search.cpp` ~415) prüft die 100-Halbzug-Grenze nicht (Qsearch schützt sich bereits: dort nur Mattwerte bei halfmove 0). **Eingestufte Aussage: Wiederverwendung ist im Code möglich (Treffer belegt, Cutoff durch Lesen belegt); ein falscher gespielter Zug oder ein falsches Suchergebnis in einer echten Stellung ist NICHT belegt** – eine echte KBNK-Stellung mit >36-Halbzug-Matt bei halfmove ~60 war in der Zeit nicht tief genug suchbar (Tiefe 60 > 2,5 min). Der Test zeigt daher die Ermöglichung, nicht den Fehler im Spiel.
**Patch:** `tt_mate_usable(stored, halfmove)`: ein gespeichertes Mattergebnis (knotenrelativ, Distanz `VALUE_MATE-|stored|`) wird nur genutzt, wenn `halfmove + Distanz < 100`; nicht-Matt unverändert. Getestet (positiv/negativ, 62/63-Grenze, Kurzmatt bei 90 nutzbar).
**Auswirkung (gemessen, 1 Thread, A11W, Hash 64, Tiefe 13, 10 Stellungen, je 2 Läufe, parallel lief Gen13-Selfplay -> Zeit nur grob):** bei halfmove 0: 7 656 667 Knoten in beiden Binaries, 0 Unterschiede bei Bestzug/Score/Knoten; bei halfmove 62: 7 646 741 Knoten in beiden, 0 Unterschiede; Zeit 8,0-8,3 s (RC2) vs 8,2-8,4 s bzw. 8,0-8,3 s (Patch) = innerhalb der Messstreuung. TT-Trefferrate wurde nicht separat protokolliert (bei identischen Knoten kein sichtbarer Effekt). Keine Aussage für Stellungen mit sehr langen Matts.
**Binary:** `af5fc64c1bc429e48ba3198ec813bfa2ec00a8af1e6291ea941dd65210c3dbb6` (zweimal bitgleich gebaut), Testpaket `gen2-run/release-test/pkg-a11w/` enthält jetzt diese Binary. RC2 `6a4499cd…` bleibt unter `release-candidate-v06b/p1/`. **Integration ist ein Vorschlag (Nullkosten gemessen); Rückbau = RC2-Exe zurückkopieren.** R0/R3 morgen laufen auf `af5fc64c…`; alle Binary-gebundenen Prüfungen darauf (Autoload, Perft/UCI/Optionen, Regression, NPS, R0, R3). Suchverhalten sonst unverändert: T1 und Netzvergleiche bleiben gültig (0 Unterschiede RC2↔RC3 in 20 Stellungen).
**Nicht integriert:** keine deaktivierten Suchoptionen. **Mehrthread-Prüfung (geplant, morgen):** unvollständige Invalidierung der Helper-Histories (Thread-Helper) + Test mit Threads>1.

## A0. Aktualisierung 2026-12-19 ~21:35 – Binary geändert (RC2)
Eine notwendige Korrektur ändert die Binary: **stiller Netzlade-Fallback** (bestätigt durch Test mit fehlendem und abgeschnittenem `blackthink.bnn`: RC1-Exe 881f spielt ohne jede Meldung klassisch weiter). RC2 meldet das einmalig beim ersten `isready` als `info string WARNING ...`; mit gültigem Netz oder explizitem `EvalFile` bleibt es still. Branch `claude/n6-v06-rc2` (Parent b071194, nur `src/uci.cpp`/`uci.hpp`), Build wie RC1, zweimal gebaut, bitgleich.
**Vorgesehene Binary jetzt: `6a4499cdf63e4f591601aec6355a9024f7009cca053462af3850daab11b268e5`** (ersetzt 881f…; Netz A11W `dbf0e5be…`, Singular=1 Default, Flags unverändert). Testpaket `gen2-run/release-test/pkg-a11w/` enthält bereits RC2.
Wiederholen wegen neuer Binary: Paket-Hashes, Autoload-Test (neu), Perft/UCI/Optionen-QA, Regression, NPS, R0, R3. Übertragbar (Suchcode unverändert): T1 und alle Netzvergleiche; Beleg: 10 Stellungen Tiefe 11, RC1 vs RC2 mit A10W: 0 Unterschiede bei Bestzug/Score/Knoten (`gen2-run/release-test/eqcheck-rc2.json`).
**Verdachtsfälle (Quellcodelesung, nicht bestätigt):** (V1) Rule50/TT: Einträge mit halfmove < 64 teilen einen Bucket; eine dort gespeicherte sehr lange Mattdistanz (> ~36 Halbzüge) könnte bei halfmove ≈ 63 wiederverwendet werden, obwohl die Matt-Linie die 100-Halbzug-Grenze überschreitet (`tt.cpp hm_bucket`, `search.cpp:413-420`); theoretisch, selten, **kein Fall belegt**. Mattwerte selbst werden knotenrelativ gespeichert (`score_to_tt/from_tt`, int16 reicht). Wurzel-halfmove ≥ 100 ist behoben (`search.cpp:401`). Der Gemini-Bericht selbst liegt mir nicht vor; ich habe nur die genannten Punkte geprüft. Weitere Punkte bitte über Codex/den Eigentümer übergeben.

## A. Vorgesehene Release-Kombination (Vorschlag, wartet auf T-Ergebnis und Ihre Freigabe)
| Teil | Festlegung |
|---|---|
| Binary | `blackthink.exe` sha256 `RC1-PKG-881f (superseded)` (Quelle claude/n6-v06-rc b071194) – **generischer** x86-64-Build |
| Compiler/Flags | clang 23.1.7 (llvm-mingw 20261202 ucrt x86_64), `-std=c++20 -O3 -DNDEBUG -static -pthread -Wl,--stack,67108864 -Wl,--no-insert-timestamp`, kein -march, kein LTO, kein PGO; zweimal gebaut, bitgleich |
| Netz | `blackthink.bnn` = **A11W** `dbf0e5be384abd5a3a49522081229fffb179568844c9ac6e702e9939fe512734` (statt A10W `7bba17ce…`; Netz liegt als Datei neben der Exe, die Binary ist für beide identisch) |
| Optionen | Paket-Defaults (Singular=1, Hash 16, Threads 1, Ponder off, OwnBook off) |
| Testpaket | `gen2-run/release-test/pkg-a11w/` (Exe + A11W-Netz, Hashes oben, Autoload) – die Zeitkontrolltests laufen exakt auf diesen Dateien |
**Warum generisch:** Der NNUE-Hotpath hat bereits Laufzeit-Dispatch auf AVX2 (`__builtin_cpu_supports("avx2")` in `src/nnue.cpp`), das Netz nutzt AVX2 also auch im generischen Build. Ein `-march=x86-64-v3`-Build würde nur Popcount/Movegen beschleunigen (nicht gemessen) und wäre ein **anderes Binary** mit eigener Prüfkette. CCRL nennt auf den gelesenen offiziellen Seiten keine Instruktionssatz-Pflicht. Variante x86-64-v3: wird erst nach T-Ergebnissen für eine NPS-/Knotengleichheitsmessung gebaut (Codex-Fenster), nicht ausgeliefert ohne Ihre Entscheidung.
**c0 (Gen12) bleibt provisorisch** und ist nicht Teil der Release-Kombination.

## B. Welche Vergleiche sind abgedeckt (keine Doppeltests)
| Vergleich | Abdeckung |
|---|---|
| A11W+Singular vs A10W+Singular, gleiche Binary, gleiche Optionen | **T1 (erledigt)**: +32.5 [+16.6,+48.6], 300 Paare, 600 Spiele, W/D/L 124/408/68, 10+0.1, exklusiv, Binary ecee…, beide Singular=1, 0 Forfeits. Übertrag auf die Auslieferungsbinary: Gleichheitsprüfung ecee(Singular=1) vs 881f(Default) mit A10W bzw. A11W, 10 Stellungen, Tiefe 11: **0 Unterschiede** bei Bestzug/Score/Knoten (gen2-run/release-test/eqcheck*.json) – Tests auf ecee gelten damit auch für 881f im Suchverhalten; Zeit-/Build-Unterschiede (NPS) bleiben ungeprüft |
| A10W vs A8F | calib-night A-a10w-vs-a8f (vorhanden, nicht erneut) – Fallback-Beleg falls A11W scheitert |
| A11W+Singular (Paket) vs A8F | **R0 (offen)**, ersetzt T0 und T2 (die alte T0 wäre ohne Singular, die alte T2 mit A10W) |
| A11W+Singular (Paket) vs N5.1 | **R3 (offen)**, ersetzt T3 |
| Singular +36 [+15.5,+56.8] (A10W, gleicher Code) | Evidenz bleibt erhalten; T1 prüft A11W mit Singular=1 selbst |
Definitionen R0/R3 (Queue `tools/n6_queue7.py`): `tools/sprt.py`, Zeitkontrolle 10+0.1, Hash 64, Threads 1, 4 parallele Partien, gepaarte Eröffnungen `balanced_8ply.txt`, `--no-sprt-stop` (feste Paarzahl 200 bzw. 100), exklusive cpu_tc-Lease; Gegner A8F = Exe ecee… + `h512-a8f.bnn` (eingefrorener Champion, Defaults), N5.1 = `blackthink-n51.exe` + `C_R2-calibrated.bnn`. Ein numerisches Bestehenskriterium ist in der Queue **nicht** kodiert; mein Vorschlag, den ich Ihnen zur Entscheidung vorlege (nichts gelockert): R0 besteht bei unterer 95-%-Grenze > 0; R3 besteht bei Punktschätzung ≥ 0 und untere Grenze > −30, ohne Zeitüberschreitungen des Kandidaten.

## C. Tabelle offener Prüfungen
**C1 Technische Korrektheit/Stabilität (Pflicht)**
| Prüfung | Binary/Netz | Kriterium | Evidenz | Laufzeit | Fenster/Abhängigkeit |
|---|---|---|---|---|---|
| Perft, UCI-Protokoll, Optionen | 881f/ (netzunabhängig) | alle korrekt, kein Absturz | erfüllt | – | fertig |
| Autoload (Netz neben Exe) = EvalFile | 881f + A11W | 0 Unterschiede | A11W: 10/10 gleich; A10W: 8 FEN gleich | – | fertig |
| Reproduzierbarer Build | 881f | gleicher Hash bei Neubau | erfüllt (2×) | – | fertig |
| Matt-/Remis-(50-Züge, 3-fach)-/Bullet-Regression | 881f + A11W | keine Fehler, keine Zeitüberschreitung | nicht gelaufen | 30–60 min | nach R3, Codex-Lease oder exklusiv |
| Zeitverhalten (Forfeits) | idem | 0 Forfeits des Kandidaten | in R0/R3 auswertbar | in R0/R3 | mit R0/R3 |
| NPS/Time-to-depth vs RC1, 1 Thread; Mehrthread-Sanity | idem | dokumentiert, Mehrthread startet/stoppt fehlerfrei | nicht gemessen | 15–20 min | exklusiv, nach R3 |
| Wiederholung wegen A11W statt A10W | – | – | Netzwechsel ändert nur die Netzdatei: Paketprüfung/Hashes/Autoload/Regression/NPS neu; Perft/Optionen/Build **nicht** |
**C2 Eigene Qualitätsziele (nicht CCRL-Pflicht)**
| Prüfung | Kriterium | Evidenz | Laufzeit | Fenster |
|---|---|---|---|---|
| R0 Paket vs A8F | siehe B (Vorschlag) | T1 relativ; A10W vs A8F vorhanden | ~45 min (T1: 300 Paare in ~67 min gemessen) | Sa 09:00, exklusiv |
| R3 Paket vs N5.1 | siehe B | keine saubere | ~25–30 min | direkt nach R0 |
| 504/515-Blunder-Gate (`n6_quality_gate.py`, Kriterien N6-BLUNDER-GATE.md) | Projekt-Gate, gilt unverändert | für diese Binary nie gelaufen | 1–3 h (Schätzung) | nach R3; **blockiert die Einreichung, falls Sie es als Pflicht behalten** (Entscheidung E3) |
| Externe Kalibrierung dieser Binary (Standortbestimmung) | lokale Einordnung, relative Elo, keine absolute Angabe | andere Binary mit identischem Verhalten (Gleichheit 0/10 Unterschiede), Stash 33–37 lokal, 2500 Spiele | 4–8 h | exklusiv, frühestens Sa ab ~14:00 |
**C3 Offizielle CCRL-Angaben (gelesene offizielle Seiten, Stand 2026-12-18/19; Quelle computerchess.org.uk/ccrl/4040/about.html und /404/about.html)**
- Ponder aus; Buch-Lernen und Positions-Lernen aus; engineeigenes Buch muss deaktivierbar sein ("Engines which can't disable their own book can't participate") – Blackthink: OwnBook default false, kein Buch im Paket, kein Lernen.
- Hash bei Tests gleich für alle Engines (256/512 MB bei 40/15, 128/256 MB bei Blitz); Tester stellen es ein – Blackthink: Hash bis 4096 einstellbar, Default 16.
- Interface beliebig; kein Protokoll, keine CPU-Instruktionssatz-, keine Mindeststärke-, keine Open-Source- oder Lizenzpflicht, **keine Autorenerlaubnis** auf den gelesenen Seiten genannt. CCRL entscheidet nicht über Originalität.
- Einreichung: Tester suchen Engines frei aus; die Startseite beschreibt nur, wie man **Tester** wird. Ein Weg für Autoren-Anfragen steht dort nicht; im Forum üblich, aber **nicht** als Pflicht belegt. Forum-Seite nicht gelesen. Unbestätigt bleiben also: Anfrageweg, bevorzugter Build, Windows/64-Bit.
- Damit ist das 504/515-Ziel, die externe Kalibrierung und die Lizenzentscheidung **nicht** als CCRL-Pflicht belegt.

## D. Zeitplan und frühester Abschluss (Prognose)
Sa 08:50 Pause-Markierung für den Orchestrator (kein Training zwischen den Tests), 09:00 R0 → R3 (Ende ~10:30–11:00), danach Regression + NPS (~1 h) und Codex-Fenster (Builds), 504/515-Gate (1–3 h) → Ende der Rechenprüfungen **etwa 13:30–15:00**, Paket und Anfrageentwurf danach; externe Kalibrierung zusätzlich 4–8 h (spät abends/Sonntag). Keine Zusage: ein nicht bestandenes Gate verschiebt oder beendet den Termin.

## E. Entscheidungen von Ihnen
E1 Release-Kombination Binary 881f + A11W (Vorschlag) statt A10W. E2 Bestehenskriterien R0/R3 (Vorschlag oben). E3 Ist das 504/515-Gate Voraussetzung für die Anfrage (Projekt-Gate, bestehend)? E4 Ist die externe Kalibrierung vor der Anfrage Pflicht (nicht CCRL-belegt)? E5 AVX2/x86-64-v3-Variante nur nach Messung. E6 Lizenzfragen siehe `RELEASE-LICENSE-PACKAGE-2026-12-19.md`.

## A0000. Versionsname (Eigentümer 2026-12-19 ~22:50): "Blackthink 0.6.0"
Quelländerung `claude/n6-v060-release` 81a32c7 (nur `ENGINE_NAME`), Build **morgen** im Lease-Fenster (nachts keine Builds), zweimal bitgleich bauen, neuer Hash ersetzt `af5fc64c…` in: `release-test/pkg-a11w/`, `prematch_check.py` (EXPECT), `n6_package_ccrl.py` (EXPECT), README/CHANGELOG, Readiness; danach Paketprüfung erneut (alle Zeilen), Codex-Review-Umfang unverändert plus 1 Zeile, dann R0/R3 auf der neuen Binary. Die Netz- und Suchevidenz (T1, 0/20 Unterschiede) bleibt gültig, weil sich nur die ID-Zeichenkette ändert; das wird per Gleichheitsprüfung (Bestzug/Score/Knoten) bestätigt.

**A0000 status 2026-12-20 09:42:** build done, PASS: exe `197abac0aa24a06c533e0bd2cbaf4c6dd0a08f6129b496b570978d4555b1f197` from commit 81a32c7 (bit-identical x2, bench/20-position equality with af5fc64c, prematch all_ok, package staged+verified). af5fc64c superseded. R0/R3 pending Codex TT review.
