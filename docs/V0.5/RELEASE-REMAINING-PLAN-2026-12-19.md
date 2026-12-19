# Release-Restplan v0.6 (Stand 2026-12-19 ~21:00) – ergebnisoffen

Nichts davon ist veröffentlicht, übermittelt oder eingereicht. Zeitangaben "Laufzeit" sind **Prognosen** (aus gemessenen Läufen abgeleitet, wo angegeben), keine Messungen. Keine absolute oder CCRL-Elo-Angabe.

## 0. Prüfkandidat
Binary `blackthink.exe` sha256 `881f101b81c06fcb6fd30da595a5ea88307e64d10388474951edd578289c0447`, Netz `blackthink.bnn` (= A10W) sha256 `7bba17ce3bacee802fc81a84745efeb7240405ad581ce93fbb2245603938dcc3`, Quelle claude/n6-v06-rc b071194, Singular=1 Default, 1 Thread, generischer x86-64-Build (Paket `release-candidate-v06/package`).
**Entscheidung für Sie (nicht von mir getroffen):** A11W ist in T1 gegen A10W deutlich stärker (+32.5 [+16.6,+48.6], 300 Paare, 10+0.1, exklusiv). Der Kandidat A10W+Singular ist damit nicht das stärkste verfügbare Netz. Ein Wechsel auf A11W (+Singular) wäre ein **neues Binary/Paket**: alle Pflichtprüfungen unten müssten wiederholt werden. Ich behalte A10W+Singular als eingefrorenen Kandidaten und rechne die Zeiten dafür; die Pflichtprüfungen sind aber so geschnitten, dass sie für ein anderes Netz (gleiche Binary) schnell wiederholt werden könnten.

## 1. Tabelle der Prüfungen
Kategorie: **P** = technische Pflichtprüfung, **Q** = eigenes Qualitätsziel/Projekt-Gate, **C** = nachweisbare CCRL-Anforderung (keine verifiziert, s. 2).

| # | Prüfung | Kat. | Binary / Netz | Bestehenskriterium | vorhandene Evidenz | Laufzeit (Prognose) | Fenster / Abhängigkeit |
|---|---|---|---|---|---|---|---|
| 1 | Paketintegrität, Hash, reproduzierbarer Build | P | 881f…/7bba… | `sha256sum -c` ok, zweiter Build identisch | erfüllt (2 Builds identisch, SHA256SUMS ok) | 5 min Wiederholung | jederzeit, leicht |
| 2 | Perft/UCI-Protokoll/Optionen | P | 881f…/7bba… | alle Perft korrekt, 58 Optionen kein Absturz | erfüllt (qa 2026-12-19) | – | fertig |
| 3 | Autoload = EvalFile, Gleichheit zu RC1 bei Singular=0 | P | idem | 0 Abweichungen | erfüllt (8 bzw. 23 FEN) | – | fertig |
| 4 | **T0** A11W vs A8F (sauber, exklusiv) | Q | Netze a11w/a8f, ohne Singular | SPRT/Intervall; Aussage nur relativ | nur kontaminierter long-confirm +30.0 [+9.6,+50.6] (nicht akzeptiert); sauber: T1 a11w vs a10w +32.5 | ~45 min (T1: 300 Paare in ~67 min gemessen) | Mo 09:00, exklusiv cpu_tc |
| 5 | **T2** RC (A10W+Singular) vs A8F | Q/P | 881f…/7bba… vs eingefrorener A8F | untere CI-Grenze > 0 bei 10+0.1 (Projektregel) | Singular +36 [+15.5,+56.8] (anderes Binary, gleicher Code), A10W-Evidenz früher | ~35 min (150 Paare) | nach T0, exklusiv |
| 6 | **T3** RC vs N5.1 | Q | idem | nicht schlechter / Intervall | keine saubere | ~25–40 min (100 Paare) | nach T2, exklusiv |
| 7 | 504/515-Blunder-Gate für exakt dieses Binary | **Q** (eigenes Ziel, **keine CCRL-Voraussetzung**) | 881f…/7bba… | Kriterien aus N6-BLUNDER-GATE.md (gepaart gegen Baseline A, Milestones) | für dieses Binary nie gelaufen | unbekannt, Schätzung 1–3 h (Werkzeug `n6_quality_gate.py`, Zeit für 504+515 Positionen nicht gemessen) | exklusive CPU, nach T3; Holdout nur aggregiert |
| 8 | Matt-/Remis-/Bullet-Regression | P | idem | keine Matt-Fehler, korrekte Remis (50-Züge, 3-fach), Bullet ohne Zeitüberschreitung | nicht gelaufen (`n5_regression_suite.py` vorhanden) | Schätzung 30–60 min | nach T3 oder mit 7 gestaffelt |
| 9 | Zeitverhalten/Forfeits | P | idem | 0 Zeitüberschreitungen bei 3+0.03 und 10+0.1 | T1 0 Forfeits; c0-STC hatte 5 (anderes Netz, 3+0.03) | in 4–6 enthalten | mit T2/T3 auswertbar |
| 10 | NPS / Time-to-depth vs RC1, Threads 1; Multithread-Sanity | P (Sanity) / Q (Stärke) | idem | NPS-Verlust gegen RC1 dokumentiert; N Threads startet/stoppt fehlerfrei | nicht gemessen | ~15–20 min | exklusiv, kurz |
| 11 | Externe Kalibrierung genau dieses Binary | Q (belastbare Selbsteinschätzung), **nicht CCRL-Pflicht** | 881f…/7bba… | lokale Gauntlet-Einordnung (relative Elo, keine absolute Angabe) | nur anderes Binary gleicher Defaults (Stash 33–37 lokal, 2500 Spiele) | mehrere Stunden (2500 Spiele nachts; Prognose 4–8 h) | exklusiv, **längster Posten** |
| 12 | Lizenzprüfung (Projektlizenz, llvm-mingw, Netzherkunft) | P (Rechtliches) | Paket | Lizenz entschieden, Drittanbieter geklärt, Netzherkunft belegt (eigene Daten, kein fremdes Netz) | `LICENSE-NOTICE.txt`: Projektlizenz offen, Drittanbieter ungeprüft | Entscheidung Eigentümer | unabhängig von Rechenzeit |
| 13 | Freigabe Eigentümer (Paket, Veröffentlichung, Tester/CCRL) | P | – | Ihre ausdrückliche Freigabe | fehlt | – | zuletzt |

## 2. Was CCRL tatsächlich verlangt – **nicht verifiziert**
Meine Websuche hat die offiziellen CCRL-Regeln nicht geliefert (nur Forenbeiträge). Allgemeines Wissen/Indizien, **ungeprüft**: UCI-Engine, Windows-64-Build (CCRL testet bevorzugt AVX2-/popcnt-Builds), Ponder und eigenes Buch standardmäßig aus, Netz neben der Exe, Anfrage meist im CCRL-Forum/Talkchess, Genehmigung des Autors, Lizenz/Redistribution geklärt. Keine Messung des 504/515-Ziels wird verlangt. Vor einer Anfrage muss der Wortlaut der aktuellen CCRL-Seite von Ihnen oder mit Ihrer Freigabe geprüft werden. Offene Eigenschaft: unser Build ist generisch x86-64 (kein AVX2), CCRL-Testbuilds nutzen laut Forum AVX2 wo vorhanden – ein AVX2-Build wäre ein anderes Binary (**Entscheidung für Sie**).

## 3. Zeitplan morgen (Prognose, abhängig von Gen13 und Codex)
- 09:00 Start `n6_queue6.py`: T0 (~45 min) → T2 (~35 min) → T3 (~30 min): Ende ca. 11:00–11:30, sofern kein Zwischenlauf (Gen13-Training wartet; King-Mirroring zurückgestellt).
- danach 8, 10 (zusammen ~1,5 h) und 7 (1–3 h), jeweils exklusiv oder nur mit Codex-Lease (Builds ≤8 Einheiten ohne Selfplay).
- 11 (Kalibrierung) frühestens Beginn ~13:30, Ende frühestens abends/nachts – **wenn** 4–10 alles bestehen.
- 12/13 laufen parallel zu Ihrer Entscheidung.
**Frühester belegbarer Abschluss der Rechenprüfungen 4–10: morgen ca. 13:30–15:00. Mit externer Kalibrierung (11): frühestens morgen spät abends, realistischer Sonntag/Montag.** Eine CCRL-Anfrage hängt zusätzlich an 12/13 und der Verifikation der CCRL-Regeln. Keine Zusage und keine Absage; jede nicht bestandene Prüfung verschiebt oder beendet den Termin.

## 4. Entscheidungen, die ich Ihnen vorlege (nichts davon geändert)
1. Kandidat bleibt A10W+Singular (RC) oder Wechsel auf A11W(+Singular) – neues Binary, alle Prüfungen neu.
2. AVX2-Build zusätzlich oder statt generisch.
3. Ob 11 (Kalibrierung) vor der CCRL-Anfrage Pflicht ist oder nur 4–10.
4. Lizenz.
