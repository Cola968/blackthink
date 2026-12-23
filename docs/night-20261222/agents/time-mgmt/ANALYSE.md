# Zeitmanagement Blackthink: Analyse und Vorschläge

Stand 23.12.2026. Nur gelesen, nichts gebaut oder gemessen. Zeilenangaben: `work\bt-max-lazy\src` (hat `TMStopPct`/`TMMtg`; `bt-nr\src` hat feste 50/30, Block dort ab search.cpp:913). Ob `bt-max-lazy` genau dem aktuellen Kandidaten entspricht, ist nicht geprüft. **[B]** = belegt (Code/Log), **[H]** = Hypothese. Keine Elo-Zusagen.

## 1. Ist-Zustand

**Eingaben** (uci.cpp:319 ff., `cmd_go`): wtime/btime/winc/binc/movestogo/movetime, `Move Overhead` (Default 30). Die Uhr startet bei `prepare_clock` (uci.cpp:347, search.cpp:40).

**Budget** (search.cpp:896-908):
- `movetime`: soft = hard = movetime − overhead.
- Spieluhr: `mtg` = min(movestogo,40), sonst `TMMtg`=30; `base = t/mtg + 0.75*inc`; `hard = min(t−overhead, 3*base, t/3+inc)`; `soft = min(base, hard)`.

**Stopps**
- Hart: `check_limits` (search.cpp:63-64), alle 1024 Knoten, bei kurzen Budgets 256/64 (:912); zusätzlich vor jeder Iteration (:956 ff.).
- Weich, nur nach fertiger Iteration (:1046): `elapsed >= soft * TMStopPct/100 * tm_scale`. Standard: **soft/2**.
- Sofort: nur ein legaler Zug oder Matt-Score (:1012).
- `NodeTM` (:1016-1027, aus): `(1.6 − 0.8*Knotenanteil) * (1.25 − 0.05*min(stabil,8))`, auf 0.5..1.5 begrenzt.
- `TM07` (:1028-1045, aus): ab Tiefe 5 nur Verlängerung; Score-Abfall >=40/>=100 cp ×1.25/×1.5, Zugwechsel ×1.2 (×1.1 in der Folgeiteration), Fail-low ×1.15, Deckel 1.8.
- Abgebrochene Iteration wird verworfen, außer bei Tiefe 1 (:985-991).
- Ponder: `ponderhit` (:45) setzt die Uhr neu. SMP-Helfer laufen `infinite` (uci.cpp:371); nur der Haupt-Thread entscheidet.

**Nicht genutzt [B]:** Gegneruhr, Zugnummer/Material, Abstand zum zweitbesten Zug, Zeit innerhalb der Iteration (außer hard).

**Beispiel 10+0,1, Zug 1:** base 408 ms, hard 1224 ms, Iterationsschwelle 204 ms.

## 2. Vorhandene Ergebnisse (nicht wiederholen)

| Test | Ergebnis | Quelle |
|---|---|---|
| TMStopPct=100, 3+0,03 / 10+0,1 | −12,1 / −12,3, H0 | bt-nr/docs/V0.5/N6-TM-TESTS-2026-12-17.md |
| TMStopPct=100 + TMMtg=26 | −21,7, H0; „Serie geschlossen“ | ebd. |
| **TM07**, 3+0,03, 500 Paare, SPRT [0,6] | **+9,7 [−3,2; +22,7]**, LLR +0,93, offen, 0 Forfeits | work\n51-night-2026-12-12\sprt\tm07.done.json |
| NodeTM | kein Stärkeergebnis gefunden | N6-ELO-DEVELOPMENT-2026-12-18.md:26; V0.7-Inventar |

- TM07 lief auf altem Stand (N5.1, Netz wdl-15). Das V0.7-Inventar verweist auf das Archiv; das Ergebnis steht oben.
- **Hinweis zu search-perf E6** (TMStopPct 60-70, TMMtg): 100 und 26 sind bereits gescheitert. Zwischenwerte sind ungetestet, aber nachrangig. TM-Stand im Roadmap-Punkt S12 (MASTER-ROADMAP.md:55) entsprechend ergänzen.
- **[H] Folgerung:** Pauschal mehr Zeit half nicht. Aussichtsreicher ist Umverteilen. Jeder neue Faktor sollte im Mittel etwa zeitneutral sein, sonst misst man wieder TMStopPct.

## 3. Gemeinsames Testprotokoll

- Gepaarte Eröffnungen, gleiche Binärdatei (nur Option verschieden), 1 Thread, Hash fest, exklusives Zeitfenster, feste Concurrency. Fixed-node ist für TM aussagelos (Ausnahme V3).
- **Stufe A:** SPRT [0,6], 3+0,03, max. 2000 Paare. **Stufe B:** neue Eröffnungen, 10+0,1, SPRT [0,5], max. 2000 Paare.
- **Abnahme:** H1 in A; in B H1, oder bei Kappung Punktwert > 0 und KI-Untergrenze > −3; keine zusätzlichen Forfeits. Vor Release: 120+1 und 2 Threads ohne Forfeit.
- **Rechenzeit:** gemessen 500 Paare 3+0,03 = 9154 s (TM07, Concurrency laut Skript <= 4). Hochgerechnet **[H]**: A max. ca. 10 h, B max. ca. 30 h; SPRT endet oft früher.
- Bei H1 mehrere Gewinner nicht addieren, sondern die Kombination erneut testen.

**V0, Messvoraussetzung (empfohlen):** Je Zug optional `info string tm soft hard elapsed scale reason`; sprt.py protokolliert die Restuhr. Nutzen: mittlerer Zeitverbrauch je Partiephase wird sichtbar, Faktoren lassen sich zeitneutral kalibrieren. Aufwand 2-3 h, Risiko sehr klein (Default aus), Abnahme: bestmove/Knoten unverändert.

## 4. Vorschläge (nach Priorität)

### V1: TM07 zu Ende testen (Score-Schwankung, Zugwechsel)
- **Ist:** implementiert, aus (:1028-1045). **Schwäche:** positives Signal nie entschieden.
- **Vorschlag:** Stufe A auf aktuellem Stand und Netz, neu beginnen (alte Paare nicht poolen).
- **Nutzen [H]:** mehr Zeit genau bei instabiler Wurzel. **Aufwand:** <1 h. **Risiko:** gering; hard unverändert. Der Effekt enthält auch „im Mittel mehr Zeit“.
- **Rechenzeit:** A ca. 10 h, B ca. 30 h. **Abhängigkeit:** keine.

### V2: NodeTM testen (Bestzug-Stabilität, Plausibilität)
- **Ist:** :1016-1027, aus. Der Knotenanteil ist ein Ersatzmaß für die Zahl plausibler Züge. **Schwäche:** nie auf Stärke gemessen; Faktoren ungeeicht, keine Mindesttiefe.
- **Vorschlag:** (a) unverändert allein testen. (b) Nur bei Signal: ab Tiefe 7 aktiv, Mittelwert auf ca. 1,0 eichen (V0). (c) NodeTM+TM07 erst nach Einzeltests; das Produkt erreicht bis 2,7 und braucht einen Deckel.
- **Nutzen [H]:** spart Zeit bei klaren Zügen. **Aufwand:** (a) <1 h, (b) 2-3 h. **Risiko:** zu früher Abbruch bei spät gefundener Taktik.
- **Rechenzeit:** je Variante wie Protokoll. **Abhängigkeit:** (b) V0.

### V3: Teil-Iteration nicht verwerfen
- **Ist [B]:** Bei Abbruch ab Tiefe 2 bleibt der Zug der letzten fertigen Iteration (:985-991), auch wenn die laufende schon einen anderen Zug über alpha gehoben hat.
- **Vorschlag:** Ist `pv_len_[0] > 0` und der Score exakt oder Fail-high, `pv_[0][0]` übernehmen. Bei Fail-low nichts ändern.
- **Vorbedingung:** prüfen, dass der bisherige Bestzug zuerst gesucht wird. Der TT-Zug hat Vorrang vor `root_pv_move_` (:643-644 bzw. Umgebung der Ordnung). PV/Ponderzug und Fenster-Re-Search separat testen.
- **Nutzen [H]:** Rechenzeit der letzten Iteration zählt mit, besonders bei harten Abbrüchen (`movetime`, knappe Uhr). Bei soft/2 sind harte Abbrüche im Spiel vermutlich selten; Häufigkeit zuerst mit V0 messen.
- **Aufwand:** 2 h. **Risiko:** mittel (falscher Zug aus Aspirationsfenster; ändert auch Knotenlimit-Ergebnisse, also Datengenerierung per Schalter ausnehmen).
- **Test:** Fixed-node-SPRT [0,5] möglich (parallel, nicht exklusiv), dann Stufe A. **Abhängigkeit:** keine.

### V4: Abbruch und Verlängerung innerhalb der Iteration
- **Ist:** Eine knapp vor soft/2 begonnene Iteration darf bis 3*base laufen, unabhängig davon, ob sie etwas Neues zeigt.
- **Vorschlag:** An Wurzelzug-Grenzen beenden, wenn `elapsed > k*soft` (Start k=1,5) und kein Fail-low offen ist; bei Fail-low bis hard weiterrechnen.
- **Nutzen [H]:** kürzt Ausreißer und gibt die Zeit späteren Zügen. **Aufwand:** 4 h. **Risiko:** mittel; nur sinnvoll mit V3.
- **Rechenzeit:** A+B; k höchstens zweistufig (1,5/2,0). **Abhängigkeit:** V3, V0.

### V5: „Leichter Zug“ über Kandidatenzahl
- **Ist:** nur `root.n == 1` (:1012). Kein Maß für den Abstand zum zweitbesten Zug.
- **Vorschlag:** einmal je Zug, wenn Bestzug >=6 Iterationen stabil und Knotenanteil >0,85: reduzierte Suche ohne Bestzug (vorhandenes `excluded_`-Verfahren, Tiefe/2) mit Nullfenster bei score − M (Start M=150 cp). Scheitert alles darunter, Schwelle ×0,5.
- **Nutzen [H]:** spart Zeit bei erzwungenen Antworten/Rückschlägen. **Aufwand:** 4-6 h. **Risiko:** mittel (Verifikationskosten, TT-Seiteneffekte; `excluded_` an der Wurzel prüfen).
- **Rechenzeit:** A+B. **Abhängigkeit:** Ergebnis V2 (Überschneidung; nur behalten, wenn es darüber hinaus gewinnt).

### V6: Budget nach Partiephase und Komplexität
- **Ist:** konstant `mtg`=30; base sinkt nur mit der Uhr. Frühe Züge bekommen am meisten.
- **Vorschlag, zwei getrennte Arme:** (a) `mtg` aus dem Material (z. B. 36 Eröffnung, 26 Mittelspiel, 30 Endspiel), Gesamtverbrauch wie bisher kalibriert. (b) Faktor 0,85..1,15 aus Wurzelzugzahl/Schachgebot.
- **Nutzen [H]:** laut N6-A8F-Analyse beginnt der Abstieg in Verlustpartien im Mittelspiel; ob Zeit dort hilft, ist offen. (b) ist spekulativ.
- **Abgrenzung:** Das geschlossene TMMtg war ein konstanter Wert. **Aufwand:** 3 h plus Kalibrierung. **Risiko:** mittel. **Rechenzeit:** je Arm A+B. **Abhängigkeit:** V0.

### V7: Inkrement, Restzeit, `movestogo`
- **Ist [B]:** (1) Ist `3*base > t` und inc groß, kann hard = t − overhead werden; die Reserve ist dann nur der Overhead. (2) Bei `movestogo=1` gilt hard = soft = t/3+inc; Schwelle also t/6+inc/2, die Restzeit vor der Zeitkontrolle bleibt weitgehend ungenutzt. (3) inc wird immer mit 0,75 gewichtet.
- **Vorschlag:** getrennt: (a) Reserve `hard <= 0,8*(t−overhead)` bei mtg>1; (b) für kleines movestogo Deckel `t/min(mtg,3)+inc`.
- **Nutzen [H]:** (a) Forfeit-Schutz (bisher 0 Forfeits in den TM-Läufen, also vorbeugend), (b) nur bei Turnier-Zeitkontrollen.
- **Aufwand:** 2 h. **Risiko:** gering. **Test:** Nichtregression SPRT [−5,0] bei 1+0,01 (a) und 40 Züge/10 s (b; sprt.py kennt movestogo vermutlich nicht, Werkzeug erweitern); zusätzlich 10+0 und 1+1 mit 500 Paaren, 0 Forfeits. **Rechenzeit [H]:** ca. 5-12 h je Arm. **Abhängigkeit:** keine.

### V8: Gegnerdruck (niedrige Priorität)
- **Ist [B]:** `time[1-side]` wird nicht gelesen.
- **Vorschlag:** `soft *= clamp(1 + 0.15*(t_eigen − t_gegner)/max(t_eigen,t_gegner), 0.9, 1.1)`; hard unverändert.
- **Nutzen [H]:** unsicher; im Selbstspiel fast symmetrisch und schwer messbar. **Aufwand:** 1 h. **Risiko:** gering.
- **Test:** A, zusätzlich gegen externe Gegner mit anderer Zeitverteilung (je 500 Paare, ca. 3 h bei 3+0,03 **[H]**). **Abhängigkeit:** V1/V2 zuerst.

### V9: Ponder-Gutschrift (nur falls Pondern aktiviert wird)
- **Ist [B]:** Nach `ponderhit` startet das volle Budget neu (search.cpp:45); der Bot hat `ponder: false` (lichess-bot/config.yml:9, 93).
- **Vorschlag:** nach ponderhit Schwelle um einen Anteil der Ponderzeit senken, höchstens 50 %. **Nutzen [H]:** nur im Ponderbetrieb. **Aufwand:** 2 h plus Testwerkzeug (sprt.py pondert nicht). **Risiko:** gering bis mittel. **Test:** fastchess-/eigener Ponder-Lauf A, freie Kerne nötig. Zurückstellen.

## 5. Reihenfolge

V1 und V2a (ohne Codeänderung) → V0 → V3 → V2b/V4 → V5/V6 → V7 (jederzeit als Robustheit) → V8/V9.

Kleiner Nebenbefund **[H]**: Der sofortige Stopp bei Matt-Score (:1012) greift auch, wenn man selbst mattgesetzt wird; eine flache Suche kann so eine längere Verteidigung verpassen. Bei V0 mitzählen.
