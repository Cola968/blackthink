# Benchmark-Audit Blackthink (Stand 2026-12-23, während des Nachtlaufs)

Nur gelesen und geschrieben; nichts ausgeführt, keine Hashes neu berechnet (Hashes = Vergleich der aufgezeichneten Werte). Pfade relativ zu `work\`. Keine Elo-Schätzungen, keine Addition von Einzelgewinnen.

Vertrauen: **A** belastbar im gemessenen Rahmen; **B** brauchbar mit Vorbehalt; **C** nur Hinweis; **D** zurückziehen/neu messen.

## 1. Bewertung je Ergebnis

| Ergebnis | Note | Grund / Einschränkung | Quelle |
|---|---|---|---|
| MAX-A2 vs MD, 10+0,1, +69,7 [+57,7; +81,9], 500 Paare | **A-** (nur gegen eigene Vorversion) | gleiches Netz, 0 Forfeits, kein Frühstopp, exklusive Lease. Vergleicht Build+Optionen (OD/MD: andere Quellen und PGO-Profile) | gen2-run/n7/overdrive-max/run.log, tc10.log |
| OD vs MD ohne Optionen, fixed 25k | **A** (Parität) | alle 600 Paare exakt 1:1: gleiches Spielverhalten bei festen Knoten; sagt nichts über Tempo | n7/overdrive-isolated/od-vs-md-fixed25k.log |
| Fixed 25k A1 +15,9 / A2 +68,6 | **A-** | feste Knoten, blendet NPS aus | overdrive-max/run.log |
| 1+0,01 +41,0 (200 Paare, 6 parallel) | **B-** | kein Frühstopp; Ruhe des Rechners nicht dokumentiert | overdrive-max/quick-1p001.log |
| NPS/Tiefe MAX vs Champion (1,74 gegen 1,97 Mio.) | **B-** | exklusive Lease, ein Durchgang, keine Streuung | overdrive-max/nps.json |
| MAX-A2 30+0,3 (läuft; zuletzt gelesen 60 Paare +64,4 [+32,7; +97,2]) | **offen** | Paare idx 2 und 3 neben CPU-Exporten; siehe 2.4 | pipeline/max-a2-vs-champion-30p0.3/ |
| LOO HistPrune (-20,0 [-31,2; -8,8]) | **B** | Beitrag bei festen Knoten belegt | n7/overdrive-max-loo/run.log |
| LOO FutLmr (-11,6 [-22,9; -0,3]) | **C+** | Grenze knapp unter 0 bei 7 Armen (Mehrfachtest) | ebd. |
| LOO IIR, TTEval, Razor, LmrAdapt, LmrHist | **C** | KI enthält 0: weder Beitrag noch Schaden belegt. Kein Entfernen auf dieser Basis | ebd. |
| StagedPicker NPS -0,73 %, `diff_on_vs_off=0` | **D, zurückziehen** | Code war inaktiv (2.1) | n7/max-features/results.json |
| Lazy NPS -2,17 % (H512), +0,4 % (H768) | **C** | Parität gut; Aktivität nicht gezählt, Effekt unter Messauflösung (2.5). Zulässig: "kein Gewinn nachgewiesen" | max-features/results.json, n7/h768/lazy.json |
| NPS H768v2 vs H512 +1,4 % | **D, zurückziehen** | neben laufenden Partien (Nachtläufer ab 22:51:24, Messung 22:55:22) | n7/night-prep/run.log, nps-invalid.json |
| H768 v1 fixed -2,6 [-13,1; +7,9] | **D als Breitenaussage** | 256 Neuronen tot (bereits in der Roadmap vermerkt). Messung selbst korrekt | MASTER-ROADMAP.md ab Z. 278 |
| H768 v1 NPS -5,9 % / -10,3 % | **B-** (nur Rechenkosten) | ein Durchgang | n7/h768/run.log, lazy.json |
| Netzentscheidung AVG3: FINAL +27,1 / +37,1 (SPRT) | **B** | Punktwerte durch Frühstopp nach oben verzerrbar | n7/night/FINAL-*.log |
| Bestätigung AVG3 vs g13c0: fixed +36,6, TC +40,1 | **A-** | feste Paarzahl | n7/confirm/*.log |
| Netz-Zwischentests g14 (400 Paare, KI mit 0) | **C** | unentschieden | n7/night/*.log |
| Externe Kalibrierung AVG3 3341 [3328; 3354] | **B** | Schnelltest, KI ohne systematische Fehler; kein CCRL-Rating (so auch im Bericht). Rohdaten hier nicht nachgeprüft | bt-nr/docs/V0.7/CALIB-MIRROR-AVG3-2026-12-22.md |
| History-Screens: pawnhist H1 +8,5, lowplyhist H0; conthist/capthist/corrhist/probcut offen | **B- / C** | nur fixed 25k; `search-screen.failed-dll-20261220` nicht verwenden | n7/search-screen/*.log |
| Parallel-zu-Training-Prüfung "pass" | **B** | identische Partien bei festen Knoten, Trainerverlust 10,6 %; gilt nicht für TC oder NPS | pipeline/repro.json |

Nicht geprüft: Fastcheck-Vergleiche, n5/n6-Altresultate, Partie-PGNs, DataForge-Daten, die Fensterläufe `window-*`.

**Zurückzuziehen:** StagedPicker-Bewertung, NPS H768v2 (+1,4 %), H768-v1 als Aussage über Netzbreite. **Neu zu messen:** Lazy, H768v2-NPS, FutLmr.

## 2. Einzelbefunde

Jeder Punkt: Stand / Schwäche / Vorschlag / Nutzen / Aufwand+Risiko / Rechenzeit / Prüfung+Abnahme / Abhängigkeit.

### 2.1 StagedPicker war inaktiv
- **Stand:** in bt-max-staged implementiert, TC-Auftrag liegt in pipeline/night.deferred.jsonl.
- **Schwäche:** `bt-max-staged/src/search.cpp:366` und `:681`: aktiv nur bei `BadCaptOrder == 0`; MAX-A2 setzt 2 (`bt-nr/tools/n7_max_run.py`, Liste A1). `n7_max_features.py:61-62` wertet "an = aus" als bestanden und kann inaktiven Code nicht erkennen. Ebenso bestätigt in agents/search-perf/ANALYSE.md Abschnitt 0.
- **Vorschlag:** Ergebnis als "nicht bewertet" führen, `max-a2-staged-tc` nicht reaktivieren. In jede Feature-Abnahme einen Aktivitätsnachweis (Zähler > 0 oder geänderter Baum bei Stärkeoptionen) aufnehmen.
- **Nutzen:** verhindert einen Match zweier gleich arbeitender Konfigurationen (bis 3.000 Paare).
- **Aufwand/Risiko:** 1-2 h, gering. Die Staged-Zähler werden laut ANALYSE.md nie erhöht und müssten erst verdrahtet werden.
- **Rechenzeit:** keine (spart).
- **Prüfung:** Selbsttest, bei dem das Feature absichtlich inaktiv ist, muss "nicht bestanden" liefern.
- **Abhängigkeit:** keine.

### 2.2 Nacht- und Pipeline-Urteile erkennen H1/H0 nie (Codefehler)
- **Stand:** `n7_pipeline.py:248` (Nacht) und `:136` (Tag, S3) suchen "H1"/"H0" in `r['line']`.
- **Schwäche:** `r['line']` ist die `final:`-Zeile (`n7_pipeline.py:80,83`; `sprt.py:385` = `stats.line()`), sie enthält nie H1/H0. Das Urteil steht in eigenen Zeilen (`verdict:`). Folgen: Nachtstatus immer "undecided"; in S3 wird nie nach night.jsonl befördert, und nach gelatchtem SPRT dürfte `:128` denselben Match endlos neu starten (aus dem Code geschlossen, nicht ausgeführt). Laut status.json hat noch kein Kandidat S3 erreicht.
- **Zusatz:** `:80` liest die letzte `final:`-Zeile einer fortgeschriebenen Logdatei; bricht ein neuer Lauf ab, kann ein altes Ergebnis als aktuelles gelten.
- **Vorschlag:** `verdict:`-Zeile desselben Laufs auswerten, Log ab Start-Offset lesen.
- **Nutzen:** richtige Urteile, keine blockierte Tageswarteschlange.
- **Aufwand/Risiko:** 1 h, gering; nicht während des laufenden Nachtlaufs ändern.
- **Rechenzeit:** keine.
- **Prüfung:** Test mit vorbereiteten Logs (H1, H0, unentschieden, Abbruch nach altem final). Abnahme: 4/4 korrekt. Heutiges MAX-A2-Urteil von Hand aus `verdict:` in tc.log lesen.
- **Abhängigkeit:** vor der nächsten Tageswarteschlange bzw. Autonomie.

### 2.3 Binärdatei, Netz und Optionen: Protokolllücken
- **Stand:** aufgezeichnete Hashes stimmen dort, wo vorhanden: OD `ee56e54b…` (Pipeline-status.json und Manifest), Netz AVG3 `49aef591…` (Manifest = n7/night/NET-SHA256.txt), MD `fb778e55…`. Beide Seiten des MAX-A2-Matches nutzen dasselbe Netz (tc.log-Kopf). Optionen im Log entsprechen dem Auftrag; python-chess würde unbekannte Optionsnamen ablehnen (aus Bibliothekswissen, nicht geprüft).
- **Schwäche:**
  - `n7_pipeline.py:237` hasht nur `cand`, `base`, `net`. Netz-Overrides in `cand_opts/base_opts` (`cmp-*`, `df-b-vs-a-fixed`, `h768v2-*`) fehlen.
  - Das Manifest wird bei jedem Neustart überschrieben; `sprt.py:264-267` prüft beim Fortsetzen nur den Knotenmodus, nicht TC, Binärdatei, Netz oder Optionen.
  - Lädt ein Netz nicht, spielt die Engine klassisch weiter und meldet nur `info string` (`bt-max-staged/src/uci.cpp:257-266`); `sprt.py:309-310` prüft das nicht. Für die geprüften Ergebnisse gibt es keinen Hinweis darauf.
  - Affinität (4 logische CPUs, 0/2/4/6) und parallele Prozesse stehen nicht im Manifest.
- **Vorschlag:** Konfigurations-Fingerabdruck (Hashes aller Binärdateien und Netze, Optionen, TC, Eröffnungen) in jede State-Zeile; Abbruch bei Abweichung oder "EvalFile rejected".
- **Nutzen:** Verwechslungen werden unmöglich bzw. sichtbar.
- **Aufwand/Risiko:** 3 h; alte State-Dateien brauchen eine Ausnahme.
- **Rechenzeit:** Minuten (Smoke).
- **Prüfung:** falscher Netzpfad muss abbrechen; Fortsetzen mit geänderter Option muss abbrechen.
- **Abhängigkeit:** vor DataForge- und H768v2-Entscheidungen; für diese bis dahin beide Netz-Hashes manuell dokumentieren.

### 2.4 Kontamination im MAX-A2 30+0,3
- **Stand:** idx 0/1 vor dem Neustart 22:51 fertig; idx 2 (Penta-Index 3 = 1,5 Punkte), idx 3 (Penta-Index 4 = 2 Punkte) während der Exporte (22:51:44-22:55:02, CPU 41-100 %, night-prep/cpu.csv). Ab 22:57 etwa 16-20 % Last, passend zu 2 Partien.
- **Schwäche:** zwei von max. 500 Paaren unter Fremdlast; beide zugunsten des Kandidaten. Neustarts verwerfen laufende Partien (lange Partien etwas häufiger betroffen).
- **Vorschlag:** Lauf nicht abbrechen. Morgens zusätzlich ohne idx 2/3 auswerten (SPRT in Indexreihenfolge ab den übrigen Paaren). Nicht nach Ergebnis auswählen: beide Paare ausschließen, beide Rechnungen berichten.
- **Nutzen:** Urteil nachweislich unabhängig von der Störung.
- **Aufwand/Risiko:** 15 min, keines.
- **Rechenzeit:** keine.
- **Abnahme:** gleiches Urteil mit und ohne; sonst als unentschieden führen. Bei Frühstopp nur das Urteil verwenden, den Elo-Punktwert nicht als Stärkezahl.
- **Abhängigkeit:** Ende des Nachtlaufs.

### 2.5 NPS-Messmethodik
- **Stand:** `n7_max_features.py` (movetime 500, 12 Stellungen, 4 Runden); overdrive/H768 ein Durchgang mit 1 s.
- **Schwäche:** die funktional gleichen "off"-Werte liegen 2,7 % auseinander (1,618 gegen 1,661 Mio., verschiedene Binärdateien und Zeitpunkte); Effekte um 2 % sind damit nicht auflösbar. Lazy: Zähler (`bt-max-lazy/src/evaluator.hpp:43`) nie ausgelesen; Pfad hängt an `evaluator.cpp:120`. Die ungültige H768v2-Messung lief ohne Sperre neben Partien (night-prep/run.log).
- **Vorschlag:** feste Knoten, A/B abwechselnd, mindestens 20 Paare, feste Kernaffinität, exklusive `cpu_tc`-Lease, A/A-Lauf als Rauschgrenze, Abbruch bei fremden Engine-Prozessen. Lazy-Zähler mitschreiben.
- **Nutzen:** Tempoaussagen mit Fehlerbalken; die Regel "NPS >= +1 %" wird prüfbar.
- **Aufwand/Risiko:** 3 h; Zählerausgabe braucht einen kleinen Testtreiber.
- **Rechenzeit:** ca. 15-30 min exklusiv je Vergleich (Schätzung: 20 Paare x 2 x 20-30 s).
- **Abnahme:** A/A-KI enthält 0 und ist schmaler als ±1 %; Unterschied gilt nur, wenn das KI 0 ausschließt.
- **Abhängigkeit:** freies Zeitfenster.

### 2.6 Ablationen
- **Stand:** 7 Arme je 600 Paare fixed 25k; nachts drei TC-Screens zu je 200 Paaren.
- **Schwäche:** 200 Paare bei 10+0,1 lösen laut Auftragstext nur etwa ±25 Elo auf; die erwartbaren Unterschiede (Fixed-Punktwerte unter 10) sind damit nicht entscheidbar. LLR-Werte der LOO-Logs (Hypothesen 0/10) sind für das Entfernen ohne Aussage.
- **Vorschlag:** die drei 200-Paar-Screens durch einen Fixed-25k-Lauf "ohne LmrAdapt und Razor" mit 1.200 Paaren ersetzen (Roadmap E3), FutLmr mit neuen Eröffnungen wiederholen (1.200 Paare).
- **Nutzen:** gleiche Rechenzeit liefert deutlich engere Intervalle.
- **Aufwand/Risiko:** 1 h (Warteschlange); Fixed sagt nichts über Zeitverhalten.
- **Rechenzeit:** LOO-Arm 600 Paare bei 12 parallel ca. 7-10 min (run.log); 1.200 Paare ca. 20 min, bei 2 parallel grob 2 h.
- **Abnahme:** Entfernen nur bei Untergrenze > 0 und anschließendem TC-SPRT [0,+5].
- **Abhängigkeit:** MAX-A2-30+0,3-Urteil.

### 2.7 Aussageumfang MAX-A2
- **Stand:** +69,7 gegen MD bei 10+0,1.
- **Schwäche:** Selbstspiel-Vergleich; OD und MD unterscheiden sich in Quellstand und PGO-Profil (`fastcheck/build-{OD,MD}/CMakeCache.txt`). Die Parität belegt nur das Spielverhalten, nicht gleiches Tempo. NPS-Differenz (-12 %) mischt Optionen und Build.
- **Vorschlag:** externe Kalibrierung mit dem Protokoll der 3341-Messung; optional NPS OD (ohne Optionen) gegen MD nach 2.5.
- **Nutzen:** einzige belastbare absolute Einordnung.
- **Aufwand/Risiko:** vorhanden anpassen, 1-2 h.
- **Rechenzeit:** ca. 10 h exklusiv (MASTER-ROADMAP.md Z. 214).
- **Abnahme:** gleiche Referenzen, Eröffnungen, TC; Differenz zu 3341 mit KI berichten, nie mit Selbstspielwerten addieren.
- **Abhängigkeit:** 30+0,3-Urteil.

## 3. Nachttestplan

**Heute Nacht: nichts ändern.** Der laufende 30+0,3 belegt voraussichtlich große Teile des Fensters bis 08:40 (grobe Hochrechnung aus 60 Paaren und cpu.csv: etwa 0,5 Paare/min, also bis ca. 15 h für 500 Paare; ein SPRT-Stopp früher ist möglich). Die folgenden Aufträge der Warteschlange laufen dann evtl. nicht.

**Morgens (ohne Rechenfenster):** 2.4 auswerten; Urteil aus `verdict:` lesen (2.2); Ergebnisse aus Abschnitt 1 zurückziehen.

**Vor der nächsten Nacht (Entwicklung, ca. 5 h):** 2.2, 2.3, Aktivitätsnachweis aus 2.1.

**Nächste Nacht, in dieser Reihenfolge, je exklusiv, keine Exporte/Builds im Fenster:**

| # | Lauf | Zeit (Schätzung) | Abnahme |
|---|---|---|---|
| N1 | A/A-NPS, dann H768v2 vs H512 und Lazy an/aus | ca. 1,5 h | 2.5 |
| N2 | H768v2 vs H512 fixed 25k, 1.000 Paare (falls noch offen) | ca. 1-2 h bei 2 parallel | Untergrenze > -10 für TC (bestehende Regel) |
| N3 | FutLmr-Wiederholung und "ohne LmrAdapt+Razor", je 1.200 Paare fixed, neue Eröffnungen | ca. 4 h bei 2 parallel; tagsüber mit 12 parallel ca. 40 min | 2.6 |
| N4 | H768v2 TC 10+0,1 SPRT [0,+5], max. 600 Paare, nur wenn N2 besteht | ca. 5 h (aus tc10-Lauf: ca. 2 Paare/min bei 2 parallel) | LLR-Grenze; sonst unentschieden |

**Eigenes Fenster danach:** externe Kalibrierung MAX-A2 (ca. 10 h), Vorrang vor N3/N4, falls der Besitzer die absolute Zahl zuerst will.

Regeln je Lauf: Manifest mit allen Hashes; Last-Protokoll; vor Start keine fremden Engine-/Python-Rechenjobs; gestörte Paare werden nach vorab festgelegtem Zeitfenster markiert, nicht nach Ergebnis.
