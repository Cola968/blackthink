# Suche und Performance: statische Analyse (2026-12-23)

Grundlage: nur gelesener Code, nichts gebaut oder gemessen. Basis ist MAX-A2 (`PawnHist, ContHist, CaptHist, BadCaptOrder=2, IIR, TTEval=2, Razor, LmrAdapt, LmrHist, HistPrune, FutLmr`).
Kennzeichnung: **[B]** = Beobachtung (im Code oder in Dateien belegt), **[H]** = Hypothese (Wirkung ungemessen). Es werden keine Elo-Gewinne geschätzt.
Zeilenangaben ohne Zusatz: `bt-max-lazy/src/`. „staged:“ = `bt-max-staged/src/`.

## 0. Wichtigste Befunde

1. **[B] Der StagedPicker war bei der NPS-Messung nie aktiv.** `staged = params.staged_picker && params.bad_capt_order == 0` (staged: search.cpp:366 und :681). MAX-A2 setzt `BadCaptOrder=2` (bt-nr/tools/n7_max_run.py:16-17), und n7_max_features.py hängt `StagedPicker=1` nur an diese Liste an. Die −0,73 % sind also Messrauschen bzw. ein Effekt nicht ausgeführten Codes. `diff_on_vs_off=0` ist aus demselben Grund trivial. Der Zweig ist **nicht bewertet**; der TC-Test `max-a2-staged-tc` liegt in gen2-run/pipeline/night.deferred.jsonl und würde zwei gleich arbeitende Konfigurationen vergleichen; er sollte nicht reaktiviert werden.
2. **[B] Auch aktiv könnte er kaum gewinnen.** `score_moves` bewertet weiterhin **alle** Züge beim Knoteneintritt (staged: search.cpp:686). Gespart werden nur Vergleiche in der Auswahlschleife; dafür kommen zwei Zusatzdurchläufe hinzu (staged: :694-712). Die Zähler `staged_quiet_scores_deferred_/materialized_` werden nur auf 0 gesetzt und nie erhöht (:967, :1127).
3. **[B] Die Builds haben kein `-march` und kein `-flto`.** CMakeLists.txt setzt nur `-Wall -Wextra`; `configure()` in n7_max_features.py und n7_overdrive_build.py setzt `-O3 -DNDEBUG` plus PGO. Nur die NNUE-Kernels haben `target("avx2")` (nnue.cpp:13-16). Der Rest ist Basis-x86-64 ohne POPCNT/BMI. Die CPU ist ein Ryzen 7 5700X (Zen 3); ältere Skripte nutzten `-march=znver3 -flto` (bt-nr/tools/n5_build_w39.py:11).

## 1. Warum Lazy Accumulator nichts bringt

- **[B]** Gemessen: H512 −2,17 %, H768 +0,4 %, Suchbaum identisch (gen2-run/n7/max-features/results.json; MASTER-ROADMAP.md:284).
- **[B]** Fast jeder betretene Knoten wertet aus: negamax bei search.cpp:502 (außer im Schach), qsearch-Stand-Pat bei :334. Gespart wird nur, wo ein Kind vor der Auswertung endet (TT-Cutoff :485-492 bzw. :322-328, Remis durch Wiederholung/Material, Matt-Distanz). Unter Schachknoten materialisiert ein ausgewerteter Nachfahre die Kette ohnehin (evaluator.cpp:58-70).
- **[B]** Dem stehen Zusatzkosten gegenüber: Frame-Verwaltung (evaluator.cpp:120-158), Rekursion, Flags, getrennte PGO-Binärdatei.
- **[H]** Der Anteil eingesparter Updates ist klein. **Test:** `lazy_materializations()` gegen `lazy_deferred_updates()` (evaluator.hpp:43-45) über die Paritätsstellungen auslesen; kleiner Testtreiber nötig, da nicht per UCI ausgegeben. Liegt die Ersparnis unter etwa 10 %, Lazy zurückstellen. Aufwand: 1-2 h.
- **[H]** Lazy lohnt eher mit teureren Updates (H1024) oder zusammen mit einem Eval-Cache (P6).

## 2. Messmethodik (vor weiteren Tempo-Tests)

- **[B]** NPS wird mit `movetime 500`, 12 Stellungen, 4 Runden und je einem neuen Prozess gemessen (n7_max_features.py, `main`). Die beiden „off“-Werte, die funktional dieselbe Engine beschreiben, liegen 2,7 % auseinander (1,618 gegen 1,661 Mio.; verschiedene Binärdateien und Zeitpunkte).
- **[H]** Effekte unter 2 % sind so nicht auflösbar. **Vorschlag:** feste Knoten, Wandzeit messen, A/B abwechselnd, mindestens 20 Paare, feste Kernaffinität, Ruhefenster, Median der Paarverhältnisse mit Bootstrap-KI. Zusätzlich ein A/A-Lauf (zwei PGO-Builds desselben Quelltexts) als Rauschgrenze. Aufwand: 3 h.

## 3. Performance-Experimente (priorisiert)

Abnahme für alle außer anders vermerkt: bestmove, Knoten, Score und PV identisch auf mindestens 100 Stellungen bei 200k Knoten; NPS-Untergrenze des KI > 0 und Punktwert >= +1 % (Regel E7). Kein fixed-node-Match, da baumgleich. TC-SPRT [0,+5] bei 10+0,1 nur für das gebündelte Paket.

| Nr. | Vorschlag | Status | Aufwand |
|---|---|---|---|
| P1 | Build-Matrix: `-march=x86-64-v3` bzw. `znver3`, mit/ohne `-flto`, jeweils PGO | [B] Flags fehlen, [H] Gewinn | 2-3 h, kein Quellcode |
| P2 | Sampling-Profil der PGO-Binärdatei (mit Symbolen): Anteile NNUE-Update, Ausgabe, Refresh, Movegen, SEE, `attacked`, TT, History | [H] | 3 h |
| P3 | Doppeltes SEE vermeiden | [B] | 3 h |
| P4 | Eager `push`: Bitboards nur bei Bucket-Wechsel aufbauen | [B] | 1 h |
| P5 | TT-Prefetch nach `make` | [B] fehlt, [H] Gewinn | 2 h |
| P6 | Eval-Cache (Zobrist -> roher NNUE-Wert) | [H] | Messung 1 h, Bau 4 h |
| P7 | Finny-Refresh mit gekachelten Registern | [H] | 4 h |

- **P1:** Ohne `-march` ruft `__builtin_popcountll` eine Softwareroutine auf, z. B. in `output_bucket` bei jeder Auswertung (nnue.cpp:67-73, je nach Bucket-Schema :73). Für Veröffentlichungen getrennte Varianten (Basis/AVX2) vorsehen. Vorher prüfen, ob n6_pgo_build.py dazu schon Ergebnisse hat.
- **P3:** Bei `BadCaptOrder=2` rechnet `score_moves` `see_ge(m,0)` für jeden Schlagzug (search.cpp:214). In qsearch wurde derselbe Aufruf gerade im Filter gemacht (:348). In negamax folgt bei :686 ein zweiter Aufruf mit negativer Schwelle; ist `see_ge(m,0)` wahr, ist dieser zwingend wahr (Monotonie per Test absichern). Ein Bit je Zug neben `scores[]` genügt. Ausnahmen: Umwandlungen und die Matt-Ausnahme in qsearch.
- **P4:** evaluator.cpp:161-165 baut bei jedem Zug 12 Bitboards, gebraucht werden sie nur in :171-173. Der Lazy-Pfad macht es schon richtig (:132-137).
- **P5:** In `src/` gibt es kein Prefetch. Nach `pos_.make` (search.cpp:370, :707) den Slot `key & mask_` (tt.cpp:64) vorladen. Zwischen `make` und `probe` liegt wenig Arbeit, der Nutzen kann klein sein.
- **P6:** Der TT-Eintrag speichert keine statische Bewertung (tt.hpp:13-22); jeder Wiederbesuch rechnet neu (:502, :334). Erst die Trefferrate eines 64k-Eintrag-Caches zählen, dann bauen. Hybridmodus und Verify-Modus beachten.
- **P7:** `add_rows_avx2` lädt und speichert den ganzen Akkumulator je Feature-Zeile (nnue.cpp:309-320). Vorher `refreshes_`/`finny_hits_` und die Zeilen je Refresh messen.
- **Geringe Priorität:** Die Ausgabeschicht (nnue.cpp:323-345) und `update_fixed` (:285-300) sind bereits ordentliches AVX2; ohne Profil nicht anfassen. Auf Zen 3 gibt es weder AVX-512 noch VNNI. Unaligned-Loads auf ausgerichteten Daten sind kein erkennbares Problem.

## 4. Such-Experimente (unabhängig, je ein Schalter, Default aus)

Gemeinsames Testprotokoll (Regel E7, MASTER-ROADMAP.md): Basis MAX-A2, `Hash=64`, gepaarte Eröffnungen.
1. Fixed 25k, 600 Paare; weiter bei Punktwert > +5.
2. Fixed 25k, 1.200 Paare; weiter bei Untergrenze > 0.
3. TC 10+0,1, SPRT [0,+5], alpha=beta=0,05, maximal 3.000 Paare.

Vor dem Match: Schalter aus ist bitgleich zur Basis; Schalter an ändert den Baum nachweislich (diese Prüfung hätte Befund 0.1 gefunden).

| Rang | Experiment | Code | Aufwand |
|---|---|---|---|
| E1 | Malus für Schlagzug-History auch bei ruhigem Cutoff | sehr klein | 1 h |
| E2 | Pawn-History in `hist_score` (LMR, History-Pruning) | klein | 2 h |
| E3 | LMR für verlierende Schlagzüge | klein | 2 h |
| E4 | Vorhandene, ungetestete Schalter: `LmrFrac`, `RFPImp`, `ImprovingFallback`, `NMPEvalR` | keiner | je nur Matchzeit |
| E5 | TT-Score als Stand-Pat-Schätzung in qsearch | klein | 2 h |
| E6 | Zeitmanagement `TMStopPct`, `TMMtg` | keiner | nur TC |
| E7 | Singular: negative Extension | klein | 3 h |
| E8 | TT mit Clustern (3-4 Einträge) | mittel | 1 Tag |

- **E1 [B]:** Schlagzug-History wird nur aktualisiert, wenn der Cutoff-Zug selbst schlägt (search.cpp:816). Schneidet ein ruhiger Zug ab (:825), bleiben die vorher erfolglos probierten `tried_caps` ohne Malus. [H] Der Malus verbessert die Ordnung.
- **E2 [B]:** Pawn-History zählt in der Ordnung (:231), fehlt aber in `hist_score` (:688) und im History-Pruning (:682-683). [H] Mit ihr werden LMR und Pruning treffsicherer. `HistPrune`-Marge dabei nicht gleichzeitig ändern.
- **E3 [B]:** LMR gilt nur für ruhige Nicht-Killer (:714). Schlagzüge mit SEE < 0, die bei `BadCaptOrder=2` ganz hinten stehen, werden nie reduziert. [H] Eine Reduktion um 1 Ply (nicht im Schach, nicht bei Schachgebot, mit Re-Search) spart Knoten.
- **E4:** Schalter in uci.cpp:55-72; laut n7_max_run.py:3-9 als ungetestet nicht in MAX-A2. Einzeln testen. Nicht erneut: `LMP`, `LmrCut`, `QDelta`, `LowPlyHist` (dort als gescheitert vermerkt).
- **E5 [B]:** negamax nutzt den TT-Score als bessere Schätzung (TTEval, um :510), qsearch nimmt nur die rohe Bewertung (:334). [H] Dieselbe Regel (ohne Tiefenbedingung, keine Mattwerte) hilft auch dort.
- **E6 [B]:** `base = t/mtg + 0,75*inc` (:905); neue Iterationen starten nur bis 50 % davon (:1046, `TMStopPct=50`). [H] 60-70 nutzt die Uhr besser. Nur TC testbar: je Wert SPRT [0,+5] bei 10+0,1 und Bestätigung bei 30+0,3; Forfeits mitzählen. Fixed-node ist hier aussagelos.
- **E7 [B]:** Singular gibt nur +1 oder Multi-Cut (:700-701). [H] `ext = -1`, wenn der Hash-Zug nicht singulär ist und `tt_score >= beta`. Da Singular Default an ist, neuen Schalter anlegen.
- **E8 [B]:** Ein Eintrag je Slot; jede fremde Stellung wird ersetzt, auch ein tiefer Eintrag durch einen qsearch-Eintrag mit Tiefe 0 (tt.cpp:72-86, search.cpp `tt.store` am Ende von qsearch). [H] Bei kurzer TC und 64 MB ist der Druck gering, daher zusätzlich mit `Hash=8` (fixed) und 30+0,3 prüfen. NPS mitmessen.

## 5. Empfohlene Reihenfolge

1. Befund 0.1 festhalten, den zurückgestellten `max-a2-staged-tc` streichen. StagedPicker nicht weiterverfolgen, solange MAX-A2 `BadCaptOrder=2` nutzt.
2. Messharness mit A/A-Lauf (Abschnitt 2), dann P1 und P2 im nächsten exklusiven Fenster.
3. Parallel E1, E2, E3 und E4 als Fixed-Node-Screens (nicht zeitkritisch).
4. P3/P4 bündeln; P5-P7 erst nach dem Profil entscheiden.
5. E6 und E8 benötigen exklusive TC-Zeit und kommen zuletzt.
