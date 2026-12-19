# N6-Suchmechanismen: Bestandsaudit und Sieben-Tage-Plan
**Stand:** 2026-12-19  
**Forschungsbranch:** codex/n6-search-inventory-20261219  
**Unveränderter Prüfstand:** claude/n6-v06-rc@77c47c60bfeaab34e8518527cc80d3c4e5f354a1  
**Scope:** Quellcode, Branches und vorhandene Messprotokolle. Keine Builds, CPU-Tests, Matchläufe oder Änderungen am Release-Kandidaten.

## Zusammenfassung

Im eingefrorenen RC fehlt nicht generell Suchinfrastruktur: nahezu alle angefragten Mechanismen existieren. Die praktische Frage ist, welche aktiv sind, wie sie interagieren und welche Änderungen überhaupt belastbare eigene Evidenz haben.

Die wichtigsten Befunde:

1. **Correction History ist implementiert, aber im RC standardmäßig aus.** Der vorhandene Modus 1 mittelt vier stark korrelierte Tabellen und lernt aus selektiven Suchscores. Der separate Branch claude/n6-corr-history@fb29b9f enthält Modi 2/3 mit anderer Gewichtung; bislang belegt sind Default-Parität und Smoke-Tests, keine Spielstärkegewinne.
2. **Continuation History ist ebenfalls standardmäßig aus.** Der H512-Vergleich vom 14.12. ergab −2,6 Elo bei 400 Paaren, 95%-KI [−17,7; +12,5], LLR −1,28: **INCONCLUSIVE**, kein bestätigter Verlust und kein bestätigter Gewinn. Ein älterer positiver Kurz-SPRT auf V0.4 widerspricht dieser späteren Messung nicht direkt, weil Netz, Suchbasis, Gegner und Testbedingungen nicht gleich waren.
3. **Zwei kombinierte Diagnose-/Ablationspfade brauchen besondere Vorsicht.** Im RC wird der Capture-History-Aufschlag für schlechte Schläge anschließend durch BadCaptOrder überschrieben. Außerdem setzt DiagNoLMR die Reduktion im Integer-LMR-Pfad auf null, nicht im fractional-LMR-Pfad. Experimente mit beiden Schaltern sind nur aussagekräftig, wenn sie den jeweils tatsächlich aktiven Zweig berücksichtigen.
4. **TT-Eval-Reuse existiert nur als Pruning-Signal.** Die 16-Byte-TT speichert keinen rohen statischen NNUE-Wert. TTEval kann einen passend gerichteten Such-Bound als geschätzten Pruning-Eval verwenden; es spart den NNUE-Aufruf nicht.
5. **NodeTM ist opt-in und skaliert nur das Soft-Limit.** Es schätzt Schwierigkeit aus Root-Knotenanteil und Stabilität. Seine Root-Tabelle wird nach From-To indexiert; verschiedene Umwandlungszüge kollidieren. Der harte Zeitrahmen bleibt separat.
6. **AVX2 NNUE-Pfade und skalare Fallbacks sind implementiert.** Der Quellcode allein belegt weder, dass der konkrete Release-Compiler AVX2 auswählt, noch einen Netto-NPS-/Elo-Gewinn.

Einzelne Quellcodeauffälligkeiten sind keine nachgewiesenen Elo-Ursachen. Das Audit führt keine neue Suchänderung ein und verändert weder den Champion noch die Release-Basis.

## Eingesehene Quellen und Prüfstand

Im RC wurden src/search.cpp, src/search.hpp, src/uci.cpp, src/tt.hpp, src/tt.cpp und src/nnue.cpp geprüft. Die auf GitHub sichtbaren Blobs am Prüfstand:

- search.cpp: 45c34d97ee92ce523f577afb1dfca9c808108a16
- search.hpp: 1b3e0de0ef78813caf1d5794c194f72c02225303
- tt.hpp: 5dd699e80fdfd169c2856a3c06ab56dd7ab2869b
- nnue.cpp: c0be7aa3c02061859fa68ae5615516e857e64dcc

Verwandte, getrennte Arbeitsstände: claude/n6-corr-history@fb29b9f, claude/n6-staged-picker@7e12cfb, claude/n6-search-candidates@4d00a04. Sie sind keine Bestandteile des geprüften RC, sofern nicht ausdrücklich anders angegeben.

## Mechanismen-Inventar

| Technik | Status / Ort im RC | Frühere Evidenz | Befund und sinnvoller nächster Schritt |
|---|---|---|---|
| **Pawn Correction History** | Vorhanden, CorrHist=0 default. search.cpp etwa 109–165, 428–440, 737–744; UCI-Option in uci.cpp. Modus 1 nutzt STM plus Hash beider Bauernbitboards; 16.384 Einträge, 1/256-cp-Skala, Begrenzung ±64 cp. | CorrHist-Versuche gegen Singular in V0.4 waren nicht entscheidend; siehe M8_corr_vs_sing. Neue Modi 2/3 sind nur im separaten Claude-Branch. | Korrektur fließt in base_eval und damit auch Improving/Pruning ein. Der residuale Suchscore ist selektiv und kann Taktik-/Pruningrauschen enthalten. Erst Update-Quelle, Bound-Qualität, Sättigung und Tabellen-Lernen messen; nicht sofort global aktivieren. |
| **Non-Pawn Correction History** | Vorhanden, default aus; getrennte Tabellen für Weiß/Schwarz-N/B/R/Q/K-Bitboards, ebenfalls 16.384 gehashte Slots. | Keine belastbare isolierte N6-Abnahme in den eingesehenen Logs. | Ganze Stückmengen haben hohe Kardinalität bei kleiner Tabelle; Hash-Kollisionen sind Teil des Designs. Modus 1 mittelt Pawn, beide Non-Pawn-Tabellen und Continuation-Korrektur gleichgewichtet. Modus 2/3 aus dem Claude-Branch haben noch keine Stärkeabnahme. |
| **Continuation Correction History** | Vorhanden in Modus 1: einfacher Schlüssel aus zuletzt gezogenem Stück und Zielfeld. Optionales Paar der letzten zwei Züge (CorrCont2=0). Default aus. | Keine bestätigte isolierte Stärke. | Der Schlüssel enthält wenig Positionskontext und kann dieselbe Zughistorie über sehr unterschiedliche Stellungen teilen. Korrektur aktualisiert aus dem Suchscore, nicht aus einem unabhängigen Ziel. Nicht mit normaler Continuation History verwechseln. |
| **Continuation History 1/2 Ply** | Vorhanden, ContHist=0 default. cont_score/update_cont in search.cpp etwa 90–110 und Verwendung in Move Score/LMR/Updates. Tabellen für vorherigen Zug → aktueller Zug, 1 und 2 Halbzüge zurück. Optionales 4-Halbzug-Modell ist im RC statisch aus. Setzt HistGravity voraus, damit gelernt wird. | H512/C_R2, 3+0,03, 400 Paare: 397/800 Punkte (49,6 %), −2,6 Elo, KI [−17,7; +12,5], LLR −1,28: **INCONCLUSIVE**. Eine frische ContHist-vs-Hist-Messung mit 400 Paaren ergab −0,0 Elo [−18,7; +18,7], LLR −0,55: ebenfalls offen. Älterer V0.4 Kurztest C5 H1 bei Paar 39/41 (+168,9 Elo) ist nicht direkt vergleichbar; späterer M5 Cont-vs-Hist schloss H1 bei 386 Paaren (+32,0 [13,2;51,0]) ab, wiederum auf anderer Basis. | Der −2,6-Wert beweist weder Schädlichkeit noch Neutralität. Der Mechanismus verändert Ordnung und mit LmrHist Reduktionen. Historische Ursachen sind aus dem Ergebnis allein nicht identifiziert. Für den nächsten Versuch: einfrieren, dass HistGravity=1; reine ContHist ohne LmrHist; Counters für Lernupdates, Größenverteilung, Ranking-Änderung und Quiet-Cutoffs; danach exakt gleiche, frische gepaarte Eröffnungen. Keine Wiederholung des alten Bündels. |
| **Capture History / BadCaptOrder** | Beide vorhanden, CaptHist=0, BadCaptOrder=0. Capture table [moving piece][to][victim type]; Aufschlag auf MVV-LVA; Cutoff-Bonus und Malus für vorher versuchte Schläge. BadCaptOrder=1/2 verschiebt negative-SEE-Schläge hinter Killer bzw. hinter Quiets. | R3 CaptHist 5 gegen Basis: 400 Paare, −3,0 Elo [−19,9;+13,8], LLR −1,09, **INCONCLUSIVE**. | Im RC wird CaptHist addiert, danach überschreibt die BadCaptOrder-Zuweisung den kompletten Score für negative SEE-Schläge. Kombinierte Option verwirft so gerade deren Capture-History-Anteil. Vor jeder Kombi muss die Kategoriebestimmung vor dem History-Aufschlag erfolgen und die Codepfadwirkung verifiziert sein; das ist ein Testvaliditäts-/Implementierungsbefund, kein bewiesener Stärkeverlust. |
| **Quiet History / ruhige Zugsortierung** | Vorhanden: Butterfly-ähnliches history_[side][from][to], Killer, optional 1-/2-ply continuation. Vollständige legale Züge werden bewertet und per Selection-Step gepickt; kein staged MovePicker im RC. LazyLegal ist statisch false. | Branch claude/n6-staged-picker enthält getrennte, standardmäßig nicht übernommene Picker-Arbeit. | Main Ordering ist kompakt, erzeugt aber Scores für alle legalen Züge und scannt die verbleibenden Züge pro Auswahl erneut. Staged Picker kann unnötige Score-/Sortierarbeit sparen, aber sein Nutzen muss in Moves/s, NPS und Stärke gemessen werden. Keinen Claude-Kandidaten duplizieren. |
| **History-basierte LMR** | Vorhanden, LmrHist=0 default, benötigt HistGravity. LMR logarithmische Grundtabelle plus optional History-/Improving-/Cutnode-Korrekturen. Quiet late moves; Reduktion wird nach Alpha-Verbesserung nachgesucht, danach ggf. voller PV-Re-Search. | V0.4 Kurztest C6 vs Referenz H1 bei 70/72 Paaren (+93,9 [46,1;145,5]); spätere LMRHist-vs-Cont-Frischtests: 400 Paare +4,8 [−13,2;+22,8], LLR −0,03 **INCONCLUSIVE**. | DiagNoLMR wird laut RC-Code nur im Integer-Zweig angewendet. Bei LmrFrac=1 kann der Diagnose-Schalter wirkungslos sein. Das macht einen LMR-off-Versuch nur dann ungültig, wenn fractional LMR im betreffenden Binary aktiv war; Manifest/UCI-Werte müssen vor Interpretation geprüft werden. Der Verhaltensregressionstest muss beide Zweige abdecken. |
| **Improving-Flag** | Vorhanden. Vergleicht korrigierte statische Bewertung mit der Position zwei Halbzüge vorher; optional vier Halbzüge zurück, wenn der Vergleichsknoten in Schach war. ImprovingFallback=0; RFPImp=0 default. | Keine isolierte bestätigte SPRT-Evidenz im geprüften Korpus. | Der Flag selbst wird berechnet; nur Teile der Suche verwenden ihn (z. B. LMP-Schwelle, optional RFP, LMRAdapt). Für eine Analyse muss dokumentiert werden, ob die Ursprungsbewertung korrigiert ist und ob ein Check-Fallback greift. |
| **Singular Extensions** | Vorhanden und im RC aktiv (Singular=1, min. Tiefe 8). TT-Move wird durch reduzierte excluded-move Suche verifiziert; bei singular +1 Ply, mit Multi-Cut bei passendem Bound. | Historisches V0.4 M7 gegen LMRHist: 400 Paare, +0,4 [−17,1;+18,0], LLR −0,57, **INCONCLUSIVE**. Das ist nicht dieselbe alte V0.4 Konfiguration wie spätere Release-Tests. | Negative und doppelte Extensions sind im RC nicht implementiert. Extension-Suchwert ist auf +1 begrenzt; Multi-Cut ist ein Cutoff, keine negative Extension. Excluded search ist von Correction-History-Update ausgeschlossen. |
| **ProbCut** | Vorhanden, ProbCut=0 default. Non-PV, außerhalb Schach, Tiefe ≥5, Capture nach SEE; QSearch über Beta+Margin, dann reduzierte Suche Tiefe−4. TT-Bound kann den Versuch sperren. | Kein belastbarer isolierter Gewinner im hier geprüften Verlauf. | Starke Abhängigkeit von H512-C4/A8F Bewertungsmaßstab und SEE-Margin. Erst Einsatzhäufigkeit, erfolgreiche/fehlgeschlagene Kandidaten und Pruning-Kosten instrumentieren. Nicht gleichzeitig Margin und NMP/RFP kalibrieren. |
| **Null Move + Verifikation** | NMP aktiv, Parameter Base 3 / Div 6 / MinDepth 3; guards für Check, PV, Exclusion, aufeinanderfolgende Nullzüge, Material, ≥4 legale Züge, Rule-50 und Mate-Nähe. Ab Tiefe 10 wird jeder Fail-High mit voller Suche ohne NMP-Verwendung bis unter einen internen Ply-Block verifiziert. NMPVerify ist kein eigener UCI-Schalter. | Frühere Zugzwang-/NMP-Experimente auf konkreten Fällen sind nicht gleich einer bestätigten allgemeinen Fehlfunktion. Kein isolierter aktueller SPRT gefunden. | Verifikation nutzt nmp_min_ply_ und eine Suche gleicher Stellung mit Fenster [beta−1,beta], aber Tiefe depth−R. Instrumentierung soll Verifikationsrate, verworfene Null-Cutoffs und Kosten zeigen. Kein pauschales Margin-Tuning. |
| **QSearch / SEE** | QSearch vorhanden: alle legalen Checkevasions; sonst nur Captures und Promotions; Stand-pat außer Schach; SEE≥0 für Capture-Kandidaten, negative SEE nur wenn der Zug direkt Matt gibt. QDelta optional aus, Endgame-Guard vorhanden. TT-QSearch-Bounds werden verwendet. | Breite Ausnahme für alle Schachgebote wurde früher wegen +21 % Knoten wieder eingeengt; aktuelle RC-Ausnahme ist nur Matt-in-einem. Dies zeigt Kosten, nicht dass Check-Captures allgemein fehlen. | Kein stilles Checkgeben am Horizont außerhalb der taktischen Capture-/Promotion-Menge. Kandidat für gezielte unabhängige QSearch/SEE-Suite; nicht einfach jede Check-Capture oder alle negativen SEE-Züge wieder zulassen. QSearch speichert Bound/Score, aber keine statische NNUE-Bewertung. |
| **TT: statische Bewertung speichern/wiederverwenden** | TT ist 16 Byte pro Eintrag (volle 64-bit key, move, score, depth, bound, generation, halfmove). Kein Feld für raw static eval. TTEval=0 default; Stufen 1/2 nehmen eine passende, nicht mateartige Suchbewertung als Pruning-Eval, berechnen ev_.evaluate aber weiterhin. | Es gab ältere TT-Eval-Reuse-/Exact-Reuse Kandidaten; kein übernommener RC-Gewinner und kein hier nachgewiesener Inferenzgewinn. | Nicht als NNUE-Call-Reuse bezeichnen. Rohbewertung, korrigierte Bewertung und Such-Bound haben andere Semantik. Echte Reuse erfordert zusätzliche Speicherung oder separaten Cache; Nutzen gegen größere Entries/weniger Hashdichte testen und EvalFile-/Netz-Invalidierung sicherstellen. |
| **NodeTM / Uhrsteuerung** | Basiszeit: t / mtg + ¾ inc; Hard Limit wird zusätzlich durch verfügbare Zeit, 3×Basis und t/3+inc begrenzt. TMStopPct=50 default; Iteration endet typischerweise bei halbem Soft-Limit. NodeTM opt-in, skaliert nur Soft-Stop-Limit aus Anteil der Root-Knoten des besten Zuges und Zugstabilität (Faktor 0,5–1,5). Hard-Clock wird alle 64/256/1024 Nodes gecheckt abhängig vom Zeitbudget. | TM07: Baseline 4/504 vs 5/504, mittlerer Verlust 8,08 vs 8,48 cp, Zeitabweichung 0,15 %; kein überzeugender Gewinn. Für NodeTM wurde hier keine abgeschlossene aussagekräftige Partie-SPRT belegt. | NodeTM-Metrik ist reihenfolge-/fensterabhängig und Root-Aufwand summiert Suchversuche; Promotionskollision durch from*64+to Index. Test in realen UCI-Uhren, gleicher Gesamtnutzung und Forfeit-Logging. |
| **NNUE SIMD / AVX2** | Vorhanden: AVX2 refresh/update/evaluate mit skalaren Referenzpfaden. Laufzeitdispatch __builtin_cpu_supports("avx2"); 64-byte aligned weights/accumulators, inkrementelle Deltas und int16 Akkumulatoren. | Es gibt Paritäts-/SIMD-Vorarbeiten, aber dieses Audit führte keine neue Hardwaremessung aus. | AVX2 ist nicht AVX-512; Build-Kompatibilität/Dispatch hängt von Compiler-/Target-Makros ab. H512 kann Speicherbandbreite und Gewichtszugriffe limitieren. Auf dem Zielcompiler getrennt messen: Refresh-/Update-/Eval-Zeit, Refresh-Häufigkeit, NPS und Partiestärke. |

### Correction History: warum den alten ContHist-Versuch nicht blind wiederholen?

Der −2,6 Elo Punktwert ist ein verrauschtes Ergebnis, nicht eine Kausaldiagnose. Es gibt im Datensatz keine aufgezeichneten Kennzahlen, die belegen, ob der Unterschied aus falsch skalierten History-Werten, zu wenigen Lernupdates, einer anderen Bewertungsskala, einem Suchcode-Bug oder normaler Matchvarianz stammt. Der Mechanismus verändert Ordnung und mit LmrHist Reduktionen. Der Standard-HistGravity=1 ist im geprüften RC gesetzt; der H512-Test muss trotzdem anhand seines tatsächlichen Match-Manifests verifiziert werden.

Der richtige Folgeversuch ist keine unveränderte Wiederholung: erst einzelner ContHist-Arm mit Gravity bestätigt, LmrHist aus, dazu Update-/Score-Verteilungs-Telemetrie; anschließend erst getrennte LmrHist-Kreuzung. Bis dahin bleibt das Ergebnis offen.

## Vergleich mit öffentlichen Referenzen

Verglichen wurden öffentlich zugängliche Such-/History-Dateien am 19.12.2026. Die aufgeführten Commits dienen der Reproduzierbarkeit; **es wurde kein Code kopiert**.

| Engine / geprüfter Commit | Technischer Vergleich | Lizenzhinweis |
|---|---|---|
| [Stockfish](https://github.com/official-stockfish/Stockfish/tree/a7af0dc93bb5091a3b9096d169a8877c2a49383d/src) a7af0dc (search.cpp, history.h, movepick.cpp, timeman.cpp) | Korrektur aus Pawn-/Minor-/White/Black-NonPawn- und mehreren Continuation-Quellen; deutlich reicherer staged picker; unterschiedliche quiet/pawn/capture/low-ply Histories und kontextabhängige LMR. Referenz für Struktur/Abwägungen, nicht für ungeprüfte Konstanten. | GPL-3.0-or-later; abgeleiteter Code muss Lizenzpflichten erfüllen. |
| [Berserk](https://github.com/jhonnold/berserk/tree/3e3c96b742df1376ae9366bf83dbf2fcd057731c/src) 3e3c96b (search.c, history.c, movepick.c) | Trennt noisy/quiet LMR-Tabellen, hält raw eval/TT eval getrennt von korrigiertem eval, hat staged picker und Correction-History-Gravitätsupdates. Der letzte Commit dokumentiert eine ProbCut-SEE-Schwellenänderung mit separaten STC- und LTC-W/D/L-SPRTs; gutes Vorbild für belastbare Änderungshistorie. | GPL-3.0-or-later. |
| [Viridithas](https://github.com/cosmobobak/viridithas/tree/9c1dc8811b58550ba30543461c4ada64f22cebe8/src) 9c1dc88 (search.rs, historytable.rs, movepicker.rs) | Viele getrennte, parametrisierte History-/LMR-Kontextsignale (PV/TT-PV/cutnode/check/improving/correction/alpha raise) und staged picker; zeigt, dass Wechselwirkungen explizit modelliert und abgestimmt werden müssen. | Aktuelle Hauptversion AGPL-3-only; ältere Versionen bis einschließlich 20.0.0 MIT, also Version/Datei genau beachten. |
| [Alexandria](https://github.com/PGG106/Alexandria/tree/5df088e71875390566fe266600686a89dfe63e91/src) 5df088e (search.cpp, history.cpp, movepicker.cpp) | Expliziter TT-eval/raw-eval-Konsum, staged noisy/quiet Picker, Root-/Pawn-/Capture-/Continuation- und Eval-difference-History. Der Quellkommentar nennt Eval-Difference als Sortiersignal; dessen interner Gewinn ist keine Blackthink-Prognose. | GPL-3.0. |
| [Reckless](https://github.com/codedeliveryservice/Reckless/tree/8d7d1dd88eef69182b16fc10cfda0fc1daabac75/src) 8d7d1dd (search.rs, history.rs, movepick.rs) | Threat-conditioned quiet/pawn/noisy History, Continuation und Correction History; staged good/bad noisy + quiet picker; NMP/ProbCut berücksichtigen Improving und dynamische Korrektur. Interessant für einen eigenen Threat-History-Screen, falls konkrete Tests ihn nahelegen. | AGPL-3.0. |
| [Integral](https://github.com/aronpetko/integral/tree/f8ad0c41a64365e63b994e0a7b92eed28ccd6e88/src/engine/search) f8ad0c4 | Suchquellcode ist öffentlich, und das Projekt beschreibt NNUE, Alpha-Beta und Lazy SMP. Im Repository-Root wurde jedoch keine LICENSE-Datei gefunden. Nur konzeptionelle Lektüre; vor Wiederverwendung ist eine Lizenzentscheidung nötig. | Keine Lizenz gefunden; keine Codeübernahme. |

Blackthink kann übertragbare Ideen als eigene Implementierung testen: validierte getrennte History-Signale, TT-Rohbewertung mit klarer Semantik und staged MovePicker. Referenzen zeigen keine garantierten Blackthink-Gewinne. Keine fremden Netze, Gewichte, Konstanten oder Codefragmente werden übernommen.

## Priorisierte 7-Tage-Entwicklung

Alle CPU-intensiven Schritte stehen unter Claudes Scheduler und beginnen nur in ausdrücklich freigegebenem Fenster. Während Gen12/Benchmark 2/Release-Tests laufen: nur Quellen, Telemetrie, Testmanifest und Skripte vorbereiten.

### Tag 1 – Experimentzuverlässigkeit und Baseline
- Source-/Option-Inventar einfrieren: RC-Commit, Netz-Hash, aktive UCI-Werte, Compiler und Testsuite.
- Verhaltensregressionen für DiagNoLMR mit LmrFrac=0/1; Schalter muss in beiden Modi jede LMR-Reduktion verhindern.
- Capture-order Regression für CaptHist=1 × BadCaptOrder=1/2; beweisen, dass History-Information nach Kategoriezuweisung erhalten bleibt.
- Alte Protokolle den exakten Optionen zuordnen. Keine Wiederholung alter Spiele.

### Tag 2 – Correction-History Diagnose
- Vergleich RC-Modus 1 vs default und separater Branch-Modus 2/3 zunächst Default-Parität und funktionale Invarianten.
- Pro Suchlauf Update-Anzahl, Bound-Typ, Diff-Verteilung, Tabellen-Sättigung, Collision-/Index-Häufigkeit und Eval-Verschiebung loggen.
- Kontrollieren, dass jede Lernquelle mit EvalFile-/Search-Clear zurückgesetzt wird und Search Threads keine Daten teilen.
- Kein SPRT bis der Datenfluss die Erwartungen erfüllt.

### Tag 3 – Isolierter CorrHist Screen
- In freigegebenem CPU-Fenster: gleicher Champion/Netz, dieselbe Engine-Basis, gepaarte Eröffnungen und identische TC; CorrHist-Modus jeweils einzeln.
- Kurzer Screen mit vorab gesetztem Abbruchbudget; Negativ schnell verwerfen, positive/unklare klar trennen.
- Nur einen plausiblen Gewinner mit unabhängigem Holdout-Match bestätigen; kein Holdout-Tuning.

### Tag 4 – ContHist Ursache untersuchen
- Zunächst ContHist allein, HistGravity=1 explizit, LmrHist=0; Logging für Lernereignisse, Score-Skala, Rank-change, beste-Quiet-Cutoffs.
- Danach (nur falls der ContHist-only Arm plausibel ist) zweiter Arm LmrHist allein bzw. kontrollierte Kreuzung. Keine erneute undurchsichtige Bündelung.
- Ergebnis nur als bestätigt bei gültiger SPRT-Entscheidung werten.

### Tag 5 – Staged Picker / Capture History
- Prüfen, ob claude/n6-staged-picker schon einen aktiven Claude-Test hat; vor Überschneidung abstimmen.
- Default-Parität, identische Moveorder für Baseline, Messung Picker-Kosten und Knoten-NPS; danach genau ein isoliertes Match.
- Capture-history-Aufschlag/BadCaptOrder-Kombination erst mit korrigierter, getesteter Kategorie-Reihenfolge.

### Tag 6 – NodeTM und TT-Eval-Reuse
- Reguläre UCI-Uhren (nicht nur go movetime) für NodeTM; Zeitverbrauch, Soft/Hard Stop, Entscheidungsschwankungen und Forfeits erfassen.
- Promotionschlüssel in Root-Effort identifizieren und auf Schlüsselkomplettheit in Regression prüfen.
- TTEval ist Pruning-Score-Reuse und kein NNUE-Cache; erst Entscheidung, ob ein eval sidecar/Entry-Feld speichertechnisch tragbar ist. Kein neues Layout ohne Messung von Bytes/Entry, Hashfull, NPS und Stärke.

### Tag 7 – Konsolidierte Entscheidungen
- Nur bestätigte Einzelgewinner kombinieren; Wechselwirkung erneut screenen, danach unabhängige Matchbestätigung.
- AVX2/NNUE-Messung getrennt von Suchänderungen: echter Release-Compiler auf Zielhardware, scalar-vs-SIMD Parität, NNUE call/refresh/updates, NPS und Zeitmatch.
- Veröffentlichung als Forschungsbericht auf dem Feature-Branch; RC/Champion bleibt unverändert. Unentschiedene Kandidaten bleiben offen.

## Abnahmekriterien für jede folgende Änderung

- Fester Source-/Netz-/Option-Manifest und keine zeitliche CPU-Konkurrenz.
- UCI-Einstellung wird im Log nachgewiesen; ucinewgame, Hash, Threads und EvalFile kontrolliert.
- Codepfad-Telemetrie zeigt, dass der Kandidat tatsächlich läuft.
- Default-Parität/gezielte Regression vor Stärkeversuch.
- Fixed-node Screen als Diagnose; Zeit-SPRT als Spielstärkeprüfung für Zeit- oder Suchänderungen.
- W/D/L, Pentanomial, Elo/KI, LLR, Forfeits, Zeitkontrolle, Hash, Öffnungen und CPU-Bedingungen speichern.
- INCONCLUSIVE bleibt INCONCLUSIVE. Keine Übernahme nur wegen eines positiven Punktschätzers.

## Offene Risiken

- Kausalität des −2,6 ContHist-Punktwerts ist unbekannt; er ist statistisch offen.
- Korrekturgeschichte basiert auf selektiven Suchscores und beeinflusst Pruning/Improving, nicht nur Bewertung.
- RC-Diagnose-/Optioninteraktionen können alte Ablationen entwerten, wenn die konkrete Option nicht dokumentiert ist.
- TT-eval caching und richer histories können Speicherdichte, Cache-Lokalität und SMP-Reproduzierbarkeit ändern.
- Für Integral ist keine Lizenz angegeben; technische Inspiration ist keine Wiederverwendungserlaubnis.
- Dieses Audit hat keine Tests oder Leistungswerte neu gemessen.

## Verwendete interne Protokolle

- docs/test-logs/v0.4/matches/C4_hist_vs_ref.txt
- C5_cont_vs_ref.txt, C6_lmrh_vs_ref.txt
- M5_cont_vs_hist.txt, M7_sing_vs_lmrh.txt, M8_corr_vs_sing.txt
- K5_cont_vs_hist_fresh.txt, K6_lmrh_vs_cont_fresh.txt, R3_capt5_vs_base5.txt
- docs/V0.5/N6-CONTHIST-SPRT-RAW-2026-12-14.md
- claude/n6-corr-history/docs/V0.5/CORR-HIST-ANALYSIS-2026-12-19.md


## Phase 1 implementation update — 2026-12-19 16:45 Europe/Berlin

Research branch: `codex/n6-search-inventory-20261219`. The branch now contains these ordered commits:
- `38a8312` — first added the focused regression test.
- `78adf8c` and `5852a64` — narrow test access and CTest registration.
- `8fa6720` — implementation fixes below.
- `dcff4e1` — explicit `<cstdint>` include in the test.

### Confirmed source defects and changes

1. **DiagNoLMR fractional-path defect:** In the inspected RC source, the override was inside the integer-LMR `else` branch. With `LmrFrac=1`, reductions survived. The branch now applies the diagnostic zero after integer/fractional calculation and the ThreatLMR/GuardRootLMR modifiers, before PVS uses `r`. Thus the diagnostic's invariant is that all LMR reduction is zero, independent of mode. This is diagnostic behavior only when `DiagNoLMR=1`; normal defaults remain unchanged.

2. **Capture-history overwrite:** `score_moves()` first adds CaptHist, then BadCaptOrder reassigned the complete score for negative-SEE captures. Category selection now precedes the secondary history adjustment. The adjustment is explicitly clamped to ±32768 score points, far inside the existing category gaps; current learned capture history is bounded by the gravity update and contributes at most about ±2048 points. Promotions retain their previous category behavior.

### Regression coverage prepared

Added `tests/test_search_option_interactions.cpp`, registered as `search_option_interactions` in CTest. It checks:
- Integer and fractional LMR produce identical best move, score, node count and PV when DiagNoLMR is enabled; a fractional-LMR-on control must change nodes, demonstrating that the selected position exercises LMR.
- Negative-SEE capture ordering for CaptHist off/on crossed with BadCaptOrder 0/1/2, in both history directions.
- Category-band preservation and default CaptHist=0/BadCaptOrder=0 parity.

**Runtime status: NOT RUN.** The regression was committed before the production fix, but a true red/green execution still requires the requested exclusive build/test window. No build, CTest, engine search, match or training was launched in this phase. The code-level defect is reproducible from the branch structure; runtime reproduction is not claimed.

### Prior results affected

The local inspected `n6-common9/probe.py` invokes DiagNoLMR without setting LmrFrac, whose RC default is 0. The archived BadCaptOrder=2 screen does not enable CaptHist, and the CaptHist screen cited in the inventory was standalone. Therefore the artifacts inspected here provide **no evidence** that those prior results were invalidated by these two interaction bugs. Any uninspected manifest using `LmrFrac=1, DiagNoLMR=1` or `CaptHist=1` together with BadCaptOrder is potentially affected and must be treated as unverified, not automatically discarded.

### Additional inert-option finding

The RC declares and exposes `CorrExcl`, but `params.corr_excl` is never read in `src/search.cpp`. Correction updates already reject every `has_excl` node unconditionally. So toggling CorrExcl cannot affect the tree. This is a confirmed no-op option, but changing it would alter the training behavior of CorrHist mode and needs a dedicated semantics/regression decision before a candidate patch. No CorrExcl strength result was found in the artifacts searched.

### Resource gate

The latest shared coordination snapshot inspected ends at 2026-12-19 13:55 MEZ and shows no explicit CPU handoff. The shared coordination file remains unchanged. An attempt to append a bounded test-window request was rejected by the automatic review because the later instruction says to leave that shared file unchanged; no workaround was attempted. Build and runtime verification remain BLOCKED pending Claude's explicit resource grant through an allowed coordination route.


## Phase 1 follow-up — additional concrete no-op and key collision

Further static review on the same research branch found two more implementation defects:

- **CorrExcl was inert:** the UCI option was exposed, but its field was never read; correction updates rejected all singular-exclusion nodes unconditionally. The branch now makes the option meaningful. `CorrExcl=1` excludes those updates; `CorrExcl=0` allows them. Its default and advertised UCI default are both 1, preserving the previous CorrHist behavior while leaving the production default search unchanged (`CorrHist=0)). The focused test covers default and explicit opt-in semantics. Commits: `68a8dba` (test first), `a6c5fb1`, `f679c2e`, `1885749`.

- **Root effort promotion collision:** NodeTM keyed root effort only by from/to, so underpromotions and queen promotions shared one counter. The key now includes a five-way promotion slot (normal move plus knight/bishop/rook/queen). A regression checks uniqueness and bounds. NodeTM remains off by default; this only corrects its root-share bookkeeping. Commits: `8e946e2` (test first), `c4c46ef`, `959f679`.

These additions are isolated on the research branch; both still require a compile/runtime gate. No production package or champion was altered. CTest/build remain **NOT RUN** pending an authorized CPU window.


## Correction History instrumentation prepared — 2026-12-19

A default-off `CorrHistDiag` option now emits one UCI `info string corrhistdiag` after a search. It records application count, summed Q8 contributions from pawn / white and black non-pawn / continuation / optional minor, major and two-ply continuation sources, accepted updates split by LOWER/EXACT/UPPER, residual and depth sums. Counters reset per search. Normal operation does not allocate diagnostic structures or format output; the counters are touched only when the opt-in flag is set and correction history is actually used. This is diagnostic plumbing, not evidence that the learned corrections improve evaluation.

A parity regression compares the same deterministic CorrHist search with telemetry off/on and expects identical best move, score, nodes and PV, plus nonzero emitted counters. It has not been run.

### Candidate readiness for Correction History

- **A:** `CorrHist=0`, unchanged baseline.
- **B:** RC mode 1; four legacy sources averaged equally, updated from accepted quiet best-move residuals.
- **C:** Claude's separate branch `claude/n6-corr-history@fb29b9f`, mode 2 pawn-only.
- **D:** Same separate branch, mode 3 weighted pawn/non-pawn blend; its optional minor table is another factor and should not be bundled into the first mode-3 screen.
- Modes 2/3 currently have default-parity/smoke evidence only, not a match-strength result. They are not integrated here to avoid duplicating Claude's candidate.

Technical preference for the first screen is **C (pawn-only)** because it isolates a coherent structural key; this is a prioritization hypothesis, not a strength claim. B should remain the direct control so we can separate “correction history” from the design of its sources. E is not justified yet. First collect CorrHistDiag distributions on identical positions and the same A6F network; then a short fixed-node screen; only a viable arm proceeds to an exclusive time-control SPRT. Do not tune against the sealed holdout.

The newer benchmark update does not itself grant this branch a CPU window. The shared coordination file remains unchanged, and no search build, test, match or training process has been started by this branch.


## StagedPicker / LazyLegal review — 2026-12-19

- Claude's existing branch `claude/n6-staged-picker` already implements an opt-in staged picker. I did not duplicate it. It orders TT/root move, good captures/promotions, killers, quiets, then bad captures; quiet scores are delayed until that stage. Its included test checks legal-set equality over special positions and reports nodes-to-depth as a speed/ordering metric. I found no strength SPRT evidence in the branch files inspected, so it remains an unqualified candidate.
- **Interaction to resolve before combining:** this picker does not consult `BadCaptOrder`. In staged mode, negative-SEE captures always go after quiets (equivalent to that option's mode 2), even if mode 1 was requested; with BadCaptOrder=0 it also changes the existing capture ordering. Its capture score does add CaptHist, but it contains its own scoring path and will need the CaptHist/BadCaptOrder correction carried over when any picker integration is evaluated. This is a concrete option-interaction risk, not evidence that the picker loses strength.
- **LazyLegal deactivation:** the local prior report records only depth-two legal-set equality on ten positions and a noisy N4 microbenchmark (493k→776k NPS); its SPRT was pending and it was never qualified on V5 with N4b-B1. The RC exposes it only as compile-time `static constexpr 0`, not an active UCI option. No verified strength evidence supports enabling it in the current release path.
- **TT-eval reuse:** current `TTEval` reuses a compatible search bound as a pruning estimate; it still computes `ev_.evaluate(pos_)`. It is not raw-static-eval caching. TT remains 16 bytes/entry. No layout or density change was made.
- **AVX2:** source has scalar fallback plus runtime AVX2 dispatch; prior stored unit logs include scalar/SIMD parity on 3,200 randomized accumulator pairs and incremental/refresh tree checks. Those are historical tests, not confirmation of the current production binary's dispatch or throughput. A fresh binary-level AVX2/NPS/strength measurement remains gated on a CPU window.

The next isolated fixed-node screen should compare staged picker off/on only after its intended BCO semantics are fixed or explicitly frozen, with the exact A6F hash and paired positions. No picker test was run here.


## Resource update from owner — 2026-12-19

Benchmark 2 results are accepted as the owner's report: with eight engines concurrent with GPU training, fixed-node throughput fell 9.1% (CI 6.2–12.6), time-control NPS fell 10.4% (7.8–12.4), and training throughput fell 5.6%; the estimated combined throughput benefit is about 85%. The existing 5% policy therefore remains in force. Claude's 15% alternative is still under Phase A and is not treated as approved for this branch. No fixed-node test, build, match or training was launched here; time-control tests remain exclusive. The latest readable shared coordination log is older than this update and contains no explicit Codex lease, so this report does not imply a resource grant.
