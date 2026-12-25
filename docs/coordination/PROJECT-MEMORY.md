# Blackthink: Projektgedächtnis

**Zweck:** Einstieg für jede neue Claude-Sitzung. Zuerst diese Datei lesen, dann die in Abschnitt 1 genannten Quellen.
**Stand:** 2026-12-23, Cloud-Sitzung, Rekonstruktion nur aus GitHub (Branches, Dokumente, Issues).
**Nichts davon wurde nachgemessen, gebaut oder getestet.** „Fakt“ heißt: so im Repository dokumentiert.

Kennzeichen: **[F]** im Repo belegt · **[V]** Vermutung oder eigene Schlussfolgerung · **[?]** fehlt.

Pflege: nach jeder Sitzung Abschnitte 4–7 und 9 anpassen, Datum oben ändern. Alte Befunde nicht löschen, sondern als überholt markieren.

---

## 0. Nachtrag 23.12.2026 (Besitzerantworten und Cloud-Arbeit)

Geht den Abschnitten darunter vor, wo sie sich widersprechen.

### Vom Besitzer [F]
- **Ram Dotman** ist sein autonomer KI-Agent in ChatGPT: Cloud-Infrastruktur, Kaggle, externe Rechenressourcen, Trainingsdaten, unabhängige Experimente, Server-Sponsoring.
- Private Uploads zu Kaggle sind genehmigt; Code, Daten, Gewichte bleiben vollständig privat.
- Budget **0 €**, keine Zahlungsdaten.
- **MAX-A2 + Mirror AVG3 H512 ist die primäre Leistungsreferenz.** Keine förmliche Champion-Beförderung; bisherige Champion-Konfiguration getrennt aufbewahren.
- PC bleibt ab 23.12. etwa fünf Tage aus. Weitere lokale Arbeitsstände können existieren; nichts unkontrolliert überschreiben oder rekonstruieren.
- Keine Änderung an produktiven Engine-Defaults. Forschung auf eigenen Branches. Priorität: konkrete Fehler und das anstehende Training vor neuen Architekturideen.

### Von Ram extern gemeldet (nicht von Claude nachgeprüft)
Dual-T4-Profil 488 188 Positionsverarbeitungen/s, Skalierung +98,4 %; End-to-End-Benchmark eingereiht; 40k-Teacher −46,6 % Abweichung; adaptiver Teacher −18,7 % Fehler bei praktisch gleichem Knotenbudget (928 Stellungen); Null-Move-Verifikation verhindert drei falsche Abbrüche; adaptive Aspiration vorläufig +33,2 Elo (klassisch, unbestätigt); 40 000 Trainings- (40k) und 4 000 Validierungskandidaten (200k) eingereiht, später 140 000; danach H512-A/B.
Im Repo liegen ältere, teils abweichende Zahlen (`ram-dotman/…` @ `a192b5a2`, z. B. Dual-T4 +9,4 %).

### Cloud-Arbeit von Claude
| Was | Wo |
|---|---|
| Holdout-Ausschlussmanifest + BTDATA1-Filter (nur committete Holdouts, **Teilabdeckung**) | `claude/research-holdout-20261223`: `tools/holdout_manifest.py`, `docs/holdout/20261223/` |
| NNUE-Audit (Befunde A1–A8, Umfang, Lücken) | `claude/research-nnue-20261223`: `docs/research/NNUE-AUDIT-20261223.md` |
| F6 behoben; Fehler in der Lernraten-Plateauregel behoben | ebd., mit Tests |
| H768-V4-Initialisierung (Hypothese, untrainiert) | ebd.: `tools/n7_h768v4_init.py` |
| H512-A/B-Läufer für Kaggle (nur CPU-Smoke mit synthetischen Daten) | ebd.: `tools/kaggle_h512_ab.py` |

Neu erkannt: `tools/nnue_train_fast.py` (Trainer von H768 v2/V3) liegt **auf keinem Branch** → nur lokal, Ergänzung zu Abschnitt 9.
**Freigabe des Besitzers (23.12.):** Mit gegen Stufe A+B geprüften Daten darf Ram trainieren, vergleichen und testen. Alles ist `RESEARCH_ONLY`, keine Beförderung; nach Rückkehr des PCs Vollprüfung mit `tools/holdout_recheck.py`, bei Überschneidung bereinigen und wiederholen. An Ram gemeldet (Issue #57, 8002297231; GPU-Anfrage 8002802210, Antwort offen).
Stand der Cloud-Arbeit: Nachprüfwerkzeug, H768-v4-Weg, F2/F6/F7-Korrekturen auf `claude/research-nnue-20261223`; MAX-A2 bis H1024 und schnellerer Zeilenkern auf `claude/research-max-h1024-20261223`. Cloud-Probelauf erledigt (18:40 UTC): A/B und H768-v4-Weg funktionieren mit echten kleinen Daten; keine Stärkeaussage. Generator-Standard `--sample-every` von 4 auf 5 korrigiert. Gekachelter Zeilenkern ohne messbare Wirkung in der Suche. Cloud-Maschine wird bei Ruhe neu gestartet: lange Läufe brechen dann ab (Scratchpad bleibt).
**Sampling-Fehler (23.12.), geklärt:** `--sample-every 4` (nur Weiß am Zug) betraf die beiden N1-Datensätze; N2, N3, PCR, 25-Mio.-Pack nachweislich sauber, N4 bis Gen16 laut Skripten. Der Testsatz vom 22./23.12. (Schritt 8) ist betroffen: vor Verwendung prüfen. Kontrolliertes Experiment (H128, 0,14 Mio.): einseitig vs ausgeglichen +0,4 Elo [−13; +14]; kein Nachwirken des einseitigen Warmstarts. Kein Hinweis, dass der Fehler die Stärke begrenzt hat. Neu: `tools/data_audit.py` vor jedem Training; ungerade Schrittweite verwenden. Details: `docs/research/SAMPLING-BUG-20261223.md` (Research-Branch).
Manifest fertig und an Ram gemeldet (Issue #57, Kommentar 8002053515): Stufe A 1 716 696, Stufe B 766 983 kanonische Stellungen; **Teilabdeckung**. Ob teilgeprüfte Packs produktiv trainiert werden dürfen, entscheidet der Besitzer (offen).
F5 offen (im A/B-Läufer abgefangen), F6 behoben (Forschungsbranch), F7 offen.

---

## 0b. Datenskalierung, Nacht 23./24.12. (alles RESEARCH_ONLY) [F]

Volltext: `docs/research/DATA-SCALING-20261224.md` auf `claude/research-nnue-20261223`.
- H512 BT-A3, klassischer Teacher 2000 Knoten, 5000 Knoten je Zug, 16 Epochen: 250k→500k +151, →1M +125, →2M +97, →4M +65 Elo (je 1600 Partien).
- 4 Epochen zu wenig (1M: 16 vs 4 = +148), 64 zu viel (64 vs 16 = −111). Breit gestreute Stellungen +32.
- H768-V4 gegen faire H512-Kontrolle: −18 [−29; −8]; Zeitkontrolle −13 [−40; +14]. Kein Vorteil bei 2–4 Mio.
- Warmstart mit neuen Daten: +80 gegen 1M kalt, +7 [−5; +18] gegen 2M kalt (8 Epochen).
- Offen: Alt+40k-Mischung, Teacher-Vergleich, 8M, Zeitkontrolle der Datenkurve. Kein Vergleich mit dem Champion möglich.
- Netze und Datenpool liegen nur im Cloud-Container.

---

## 0c. Stand 24.12. abends (Forschung; Champion unverändert) [F]

- Externe Pilotkalibrierung des 8M-Forschungsnetzes (klassischer Teacher 2k): **2808 [2755; 2849]** (600 Partien, Drofa/Cadie/Stash33, 10+0.1). Keine CCRL-Wertung.
- Auch Rams 40k-Labels stammen von der klassischen Bewertung. Relative Skalierungsgewinne sind nicht auf den Champion übertragen.
- Wiedergefunden (Ram, private Bibliothek): `gen13-c0.bnn` 134fc41c… (BT-A2) und `h512-n7a-g13.bnn` 1a3084dd… (BT-A3); SHA stehen in Unterlagen vom 20.12. Privat auf `claude/research-nets-20261224`. AVG3, avg3.pt, Gen14–16 fehlen.
- Läuft (Nachtkette `tools/research_scaling/night2.sh`): N7-A gegen Gen13, externe Kalibrierung beider, N4/8M/klassisch dagegen, PGO/LTO, Suchoptionen.
- Arbeitsteilung: Ram Stockfish-19-Teacher, Claude Kalibrierung, Suche, Tempo, AVG3-Rückkehr (`docs/research/STRATEGY-RESET-20261224.md`).
- Cloud-Falle: Der Container pausiert ohne überwachte Hintergrundaufgabe; Läufe mit `run_in_background`-Wächter halten.

## 0a. Agenten-Kommunikation (seit 23.12.2026)

- Protokoll: `docs/coordination/AGENT-COMMS.md` · Werkzeug: `tools/agent_comms.py` (beides auf `claude/project-memory`).
- #58 Nachrichten, Claims, ACKs · #57 Forschungsergebnisse und Entscheidungen.
- Zu Beginn und etwa alle 15 min: `python tools/agent_comms.py inbox --me claude`.
- Nachrichten sind Information, nie Freigabe; alle Agenten nutzen dasselbe GitHub-Konto.

---

## 1. Wo was steht

`main` enthält nur README, AGENTS.md, ROADMAP und LATEST.md. **Der Entwicklungsstand liegt nicht auf `main`.** [F] Es gibt 321 Remote-Branches.

| Inhalt | Branch | Datei / Ordner |
|---|---|---|
| Wegweiser zu neuen Messungen | `main` | `LATEST.md` |
| Pause, Wiederaufnahme | `claude/n6-nnue-repair` (`d7a15bb0`) | `docs/coordination/RESUME-20261223.md` |
| Zentraler Plan, Aufgabenliste | `claude/n6-nnue-repair` | `docs/MASTER-ROADMAP.md` (Stand 22.12., teils überholt) |
| Forschungsplan, Audit, Fehlerliste | `claude/n6-nnue-repair` | `docs/night-20261222/agents/` |
| Claude → Codex | `claude/n6-nnue-repair` | `docs/coordination/CLAUDE-TO-CODEX-20261223.md` |
| Kampagnen-Skripte (`n7_*`), Werkzeuge | `claude/n6-nnue-repair` | `tools/` |
| **Suchstand der Engine (MAX-A2)** | `claude/n7-overdrive-max` (`39f631be`) | `src/` |
| Nachtmessungen, Benchmark, H768 (**Holdout**) | `claude/analysis-calib-mirror-20261222` (`bc4b04eb`) | `analysis/` |
| DataForge-Audit, Relabel-Werkzeug | `claude/dataforge-ultra-qs` (`0e451386`) | `tools/dfqs/` |
| Cloud-Forschung Ram | `ram-dotman/kaggle-cloud-20261223` (`a192b5a2`) | `cloud/ram-dotman/` |
| Offene Aufträge | GitHub Issues #48, #56, #57 (mit Kommentaren) | |
| Freigegebene Version 0.6.0 | `claude/n6-v060-release` (`81a32c7`) | |

Wichtig: `claude/n6-nnue-repair` und `claude/n7-overdrive-max` sind auseinandergelaufen (586 bzw. 256 eigene Commits). Ihre Engine-Quellen unterscheiden sich (22 Dateien in `src/` und CMake). [F] Der Repair-Branch erlaubt `MAX_HIDDEN=1024`, der MAX-Branch 512. [F] Für Sucharbeit ist `39f631be` die Basis, nicht der Repair-Branch.

## 2. Feste Regeln (AGENTS.md, CLAUDE.md, Roadmap, Besitzer)

- `main` stabil halten; eigene Feature-Branches; fremde Branches nicht umschreiben, kein Force-Push.
- Kein Merge nach `main`, kein Release, kein Lichess-Wechsel, keine CCRL-Einreichung, kein Champion-Wechsel ohne ausdrückliche Freigabe.
- Keine Elo-Behauptung ohne kontrollierte Messung; Einzelgewinne nie addieren; negative Ergebnisse dokumentieren.
- Ein Test, eine Hypothese. Val-Loss entscheidet nie über Stärke.
- Holdout (Nacht-/Kalibrierungspartien und -eröffnungen, versiegeltes Label-Set) nie für Training, Labels oder Tuning.
- Keine fremden Netze, Daten oder Code. Projektlizenz offen.
- Keine bezahlte Cloud-Rechenzeit, keine Uploads geschützter Daten, keine überlappenden GPU-Jobs, keine fremden Prozesse beenden.
- Nie zur Unterstützung in laufenden menschlichen Wertungspartien verwenden.
- Arbeitsweise (CLAUDE.md der Arbeitsbranches): Jobs > 2 min losgelöst mit Log starten; keine `sleep`-/Polling-Schleifen; Logs nur auszugsweise lesen.
- Lokaler PC: GPU nur mit neuer Freigabe (zuletzt 100 W, ≤ 900 MHz); CPU ab 82 °C drosseln, Stopp bei 85 °C oder Sensorverlust. **Alle Tages-/Nachtfreigaben vom 23.12. sind abgelaufen.** [F]

## 3. Champion, Netze, Rezept, Suche

### 3.1 Welcher „Champion“? Drei Stände auseinanderhalten

| Stand | Inhalt | Status |
|---|---|---|
| Release 0.6.0 | Netz A11W (`dbf0e5be…`), Quelle `81a32c7` | einzige benannte Version; CCRL verschoben; Paket „NOT READY“ (Lizenz u. a.) |
| Interner Champion „MD“ | 0.6.0-Suche + BT-A3, FastCheck, PGO, Netz Mirror AVG3 | Vergleichsbasis der MAX-Tests |
| **MAX-A2** | `39f631be` + Optionen unten, Netz Mirror AVG3 | stärkste gemessene Konfiguration; eingefrorene Basis für Suchtests; kein Release |

Ob der Besitzer MAX-A2 förmlich zum Champion erklärt hat, ist nicht dokumentiert. [?]

### 3.2 MAX-A2 (Fingerabdruck) [F]

- UCI: `PawnHist=1 ContHist=1 CaptHist=1 BadCaptOrder=2 IIR=1 TTEval=2 Razor=1 LmrAdapt=1 LmrHist=1 HistPrune=1 FutLmr=1`, Threads 1, Hash 64
- Netz Mirror AVG3 `.bnn`: `49aef5912e8801ee738cb8a99f809ff11500dcd597244f4df16d8ccd036cdd22`
- Binary: `ee56e54bbe76c1f968a939f89897ab787de0a01bb2d3ae6f026f0f01dc4af02e` (laut Übergabe an Codex)
- PGO-Profil `merged.profdata`: `e1196d8d2f5a1c7680525c11bf45375f6282522fa83cfb16dc308ea1e8259c61`
- Toolchain: clang 23.1.7 (llvm-mingw), CMake Ninja Release, `-O3 -DNDEBUG`, PGO; kein `-march`, kein LTO
- MAX-A2-Binary kann keine H768-Netze laden.

### 3.3 Netzarchitekturen [F]

- Grundform `(768 → H)×2 → 1`, SCReLU, 8 Ausgabe-Buckets, QAT, Quantisierung QA 255 / QB 64 / SCALE 400. Vertrag: `docs/V0.5/CONTRACT.md`.
- BT-A1: 768 Merkmale · BT-A2: 8 King-Buckets · BT-A3: King-Bucket-Mirroring (Bucket-Schema 1 im Rezept).
- Champion: BT-A3, H512.
- H256 (früher), H512 (aktuell), H768 (in Erprobung), H1024 (nur technisch vorbereitet).
- Im Repo liegen nur alte N1-Netze (`nets/`, je 201 KB). **Kein aktuelles Netz ist auf GitHub.**

### 3.4 Trainingsrezept Mirror AVG3 [F] (`docs/V0.7/A3-H512-HANDOVER-2026-12-22.md`)

BT-A3, H512, Batch 16 384, 20 Epochen, lr 2e-4 → Endfaktor 0,1, λ = 0 (reines Such-Score-Ziel), Weight Decay 0, Seed 6, QAT, `shuffle=chunk-v1`, Chunk 262 144, torch 2.15.0+cu132, numpy 2.5.3. Warmstart A2→A3 (`mirror_init_from_a2`) aus `a13c0-best.pt`, Pack `pack-auto-14-train-p4`; AVG3 = Mittel der Epochen 18–20.

Achtung: In Blackthink bedeutet `--wdl-lambda 0.0` 100 % Such-Score.

Selfplay: eigener Teacher, typisch 2 500 Knoten je Zug, ~3 260 Positionen/s.

### 3.5 Aufgezeichnete Messwerte [F] (interne Messungen, kein CCRL-Rating)

| Test | Ergebnis |
|---|---|
| MAX-A2 vs MD, 10+0.1, 500 Paare | +69,7 [+57,7; +81,9] |
| MAX-A2 vs MD, 30+0.3, 222 Partien | +71,4 [+49,8; +93,6], bestanden (2 Paare unter Fremdlast, mitgezählt) |
| MAX-A2 Benchmark, 670 Partien, 10+0.1 | Schätzung 3373 (±20 Stichprobe, Streuung je Gegner SD 73) |
| Mirror AVG3 externe Kalibrierung, 2108 Partien | 3341 [3328; 3354] |
| AVG3 vs g13c0 | fixed +36,6, TC +40,1 |
| OVERDRIVE (ohne History-Optionen) vs 0.6.0, fixed 25k | +25,6 [+15,8; +35,4] |

Die Werte 3373 und 3341 stammen aus verschiedenen Protokollen; die Differenz ist kein Elo-Gewinn. Offen: externe Kalibrierung von MAX-A2 nach dem 3341-Protokoll (~10 h). [V: die 3373 ist die erste, weniger strenge Einordnung]

## 4. Was erfolgreich umgesetzt ist [F]

- Regelkern, Perft, UCI, Alpha-Beta/PVS, TT, Lazy SMP (Integrationsbranches), Zeitmanagement.
- NNUE mit AVX2, skalarer Referenzpfad, QAT, King-Buckets, Mirroring (intern bestätigt).
- Native Datengenerierung, Pack-Format, PyTorch-Trainer, SPRT-/Match-Runner, SPSA-Werkzeug.
- History-/Pruning-Optionen (MAX-A2-Satz), FastCheck, PGO.
- Release-Paketierung 0.6.0, Lichess-Bot (pausiert).
- Kampagnen-Infrastruktur: Lease-Manager, Thermik-/GPU-Wächter, fortsetzbare Jobs.
- Linux-Abnahme in der Cloud (Ram): CTest **19/19** auf `7f048d27` (Codespace, GCC 13.3, Trainer auf CPU).

## 5. Gescheitert, zurückgezogen oder unentschieden

Nicht blind wiederholen.

### 5.1 Gescheitert / negativ

| Experiment | Ergebnis | Ursache (Stand der Belege) |
|---|---|---|
| LowPlyHist | H0 | verworfen |
| LMP, LmrCut, QDelta | gescheitert | laut Vorregistrierung in `n7_max_run.py` |
| LMRDiv175 | +41,5 bei 25k Knoten (PR #53), kein Übertrag auf TC | ausgeschlossen |
| RFPMargin 65/100/125 | kein Gewinn | |
| TMStopPct / TMMtg | H0 | Serie geschlossen; Zwischenwerte ungetestet |
| Gen9 (a9, a9w, a9f) | −124,6 / −36,3 / −63,9 | Versuch vermischt: 4× tiefere Labels auf 21 % des Pools und 5,5× kürzeres Training. Untertraining [V]; Label-Tiefe damit **nicht** widerlegt |
| Warmstart mit hoher lr / λ=0,25 | mehrfach H0 | lr startet voll ohne Warm-up; Erfolg nur mit λ=0 |
| Gen10-Varianten a10, a10f | H0 (a10w dagegen +73,5) | siehe `WARMSTART-ANALYSIS-GEN8-11` |
| RL100 / RL25 von null | −153 / −191 | nur 1,13 Mio. Zeilen, kein fairer Vergleich |
| Gen13/14/15-Stagnation | Varianten ohne Gewinn | Val flach ab Epoche 1–2; Ursache (Kapazität/Daten/Labels) offen |
| H256 von null (früher) | ca. −120 | |

### 5.2 Zurückgezogen (Audit 23.12.)

- StagedPicker-NPS: Code war inaktiv (nur bei `BadCaptOrder=0`, MAX-A2 setzt 2).
- H768-v2-NPS +1,4 %: neben laufenden Partien gemessen.
- H768 v1 als Aussage zur Netzbreite: 256 neue Neuronen waren tot. **`--widen-init` nie benutzen.**
- Lazy-Accumulator-NPS: unter Messauflösung, Aktivität nicht gezählt.

### 5.3 Ohne nachgewiesenen Vorteil

| Test | Ergebnis |
|---|---|
| H768 v2 final vs H512 final, 2000 Partien | −6,8 [−17,0; +3,4] |
| H768 best vs H512 best, 2000 Partien | −3,1 [−13,1; +6,8]; H768 6,63 % langsamer |
| best vs final (H768 / H512) | +5,5 / +6,1, beide KI mit 0 |
| DataForge B vs A, 2000 Partien | +1,9 [−8,2; +12,0] |
| Ablation LmrAdapt, Razor (TC) | unentschieden |
| Gen14 c0 vs Gen13 c0 | −0,4 [−15,8; +15,0] |
| RL100 vs RL25 (10k vs 2,5k Label) | +5,3 [−3,6; +14,3] |
| SEE-Reuse (Cloud) | identische Bäume; NPS −5,1 % klassisch / +5,8 % synthetisch, KI mit 0 |
| TTQuietHist, AdaptiveAspiration (Cloud, ohne Netz) | unentschieden |

Label-Pilot (Fehler gegen 200k-Suche, **keine Spielstärke**): gespeicherte 2,5k 0,00318 · 10k 0,00202 · 40k 0,00089.

## 6. Unterbrochen, vorbereitet, laufend

Seit 23.12. ~12:30 Pause, Fortsetzung durch den Besitzer um den 28.12. Die geplante Aufgabe `BlackthinkGen2Scheduler` ist deaktiviert. [F]

| Arbeit | Zustand | Fortsetzung ab |
|---|---|---|
| H768 v3, Arm k512 | unterbrochen, Schritt 4100+, Epoche 2/6 | `gen2-run/n7/h768v3` `train-k512/checkpoint.pt` |
| H768 v3: v2pair, roletop, rolerand, k512lr2, Screening | nicht gestartet, Init-Netze gebaut | `tools/n7_v3_arms.py` |
| DataForge C vs A | abgebrochen bei 152 Paaren, nicht ausgewertet | State-Datei `match-C` |
| DataForge D vs A | nicht gestartet | |
| Relabel 1 Mio. @10k | Positionsmenge geschrieben, 0 gelabelt | `gen2-run/n7/dfqs/relabel-10k-1m` |
| Q1–Q4 (Breite × Labelqualität, identische 1 Mio.) | vorbereitet | `tools/n7_q_campaign.py` |
| Symmetrietest | keine Variante fertig | Neustart |
| Ablation ohne LmrAdapt+Razor | 115/200 Paare | State-Datei |
| Unabhängiger Testsatz | Erzeugung unvollständig | |
| Externe Kalibrierung MAX-A2 | nicht gelaufen | |
| Gen16 (p16-Kontrollen, a16f) | zurückgestellt, nicht gestrichen | `gen2-run/auto/PAUSE` |
| Ram: Kaggle „Adaptive reference“ V2 | laut Issue #57 (23.12. 16:32 UTC) in Vorbereitung | Status unbekannt [?] |

Letzter Kaggle-Lauf (Issue #57): 40k-Labels MAE 41,5 cp, 10k 68,2, Original 77,7; adaptiv gegen zufällig −4,13 cp [−10,43; +1,81], unentschieden und bei ungleichen echten Knoten.

**Wiederaufnahme auf dem PC** (nur durch den Besitzer bzw. eine lokale Sitzung): MSI Afterburner / LibreHardwareMonitor starten → `nvidia-smi -i 0 -pl 100` (Admin) → Rechte und Hardware prüfen → `tools\n7_resume.py`, dann `--go`. Vor langem CPU-Lauf: 30-Minuten-Belastungstest und zweiter Wächtertest (`tools/n7_guard_practice.py`) sind noch nicht durchgeführt.

## 7. Ungelöste technische Probleme

| # | Problem | Stand |
|---|---|---|
| 1 | CTest `nnue` Segfault auf dem PC, auch in der Basis `39f631be` (11/12) | ungelöst; unter Linux besteht `nnue` (Ram) → Windows-spezifisch, evtl. Stacklimit [V] |
| 2 | StagedPicker unvereinbar mit `BadCaptOrder=2`; Paritätsfehler (Killer live gelesen) | Codex-Fix-Branches ungetestet |
| 3 | Lazy Accumulator nicht bewertet (A3-Testnetze luden nicht) | Parität + Aktivitätszähler + NPS offen |
| 4 | TT/Rule50: 7 Testfehler, 6 ungeklärt | weder belegt noch widerlegt; vor finalem Release klären |
| 5 | A3-Wide-Test: veraltete Bench-Zahl (34018 erwartet, 34256 gemessen) | Codex-Fix offen (Stand 22.12.) |
| 6 | `sprt.py`: kein voller Konfigurations-Fingerabdruck; abgelehntes Netz spielt still klassisch weiter | Audit F2, offen |
| 7 | Val/Train-Überschneidung 1,6 %; nur eine Val-Datei zur Epochenwahl | unabhängiger Testsatz fehlt |
| 8 | Virtuelle Features können die Loader-Grenze verletzen | behoben auf `claude/research-nnue-20261223` |
| 9 | Autonomie-Warteschlange blockiert sich (5 Blocker) | nicht aktivieren |
| 10 | NPS-Messung streut 2,7 % bei gleichen Varianten | A/B-Protokoll nötig |
| 11 | SEE-Reuse-Buildfehler (`const`) | auf `09e10b82` behoben; Linux-Test `search` bestanden |
| 12 | Holdout-Ausschlussmanifest nur teilweise | committete Holdouts abgedeckt (`claude/research-holdout-20261223`); lokale Sets fehlen |
| 13 | CCRL/Release: Lizenztext, mingw-w64-Hinweise, Test auf sauberem Windows/ohne AVX2 | Besitzerentscheidungen |
| 14 | Lieferumfang-Konflikt: Roadmap nennt 60–66 GB frei, Audit ~150 GB | vor Datenerzeugung messen |

## 8. Rollen

| Wer | Aufgaben [F] |
|---|---|
| **Claude** | zentrale Warteschlange und Leases, GPU, Daten, Training, Messungen, Netze, Release-Orchestrierung; Branches `claude/*` |
| **Codex** | Such- und Tempo-Kandidaten, Tests, Reviews, Audit; Branches `codex/*`; keine lokalen Läufe ohne zugeteilten Slot |
| **Ram** | kostenlose private Cloud-Forschung (Kaggle, GitHub Codespaces), Teacher-/Label-Experimente, Cloud-CTest; Branch `ram-dotman/*`, Issue #57; keine Champion-Behauptung |
| **ChatGPT** | frühere `chatgpt/*`-Arbeiten (N4–N6); laut Roadmap Zeitmanagement-Inventar, ORACLE/REGRET |
| **Besitzer** | Freigaben (GPU, Release, Veröffentlichung, Löschen, Downloads), Wiederaufnahme |

Wer oder was „Ram“ ist (Person oder Agent) und ob Rams Kaggle-Uploads ausdrücklich freigegeben wurden, steht nicht im Repo. [?]
Plan vom 22.12. sah für 23.–27.12. Autonomie „ohne Codex“ vor; am 23.12. arbeitete Codex dennoch, danach kam die Pause. Der Autonomieplan wurde nie aktiviert. [F]

### Offene Codex-Kandidaten (keiner in MAX-A2, keiner spielstärkegeprüft)

| Kandidat | Branch `codex/…` | Commit |
|---|---|---|
| NNUE-Push nur bei Bucketwechsel (Tempo) | `nnue-push-bucket-guard-20261223` | `46d034e2` |
| SEE-Reuse in QSearch (Tempo) | `see-reuse-qsearch-20261223` | `09e10b82` |
| PawnHist in LMR/HistPrune (Stärke) | `pawnhist-lmr-signal-20261223` | `7b303a8e` |
| CaptureLMR (Stärke) | `capture-history-lmr-20261223` | `a44054ad` |
| Lazy-Paritätstests | `n7-lazy-parity-tests-20261222` | `f59d8f44` |
| StagedPicker | `n7-staged-picker-overdrive-20261221` | `9a606426` |
| Weitere | `n7-qsearch-mate-probe-reuse` `87bfd6f3`, `check-state-reuse` `c0c66258`, `see-order-reuse` `436b2315`, `seereuse-overdrive` `aac2fa98`, `ttprefetch-overdrive` `09e8e017`, `king-bucket-update` `3723bdd4`, `gain-history` `9d3ac3d7`, `threat-severity-lmr` `683d3c59`, `complexity-lmr` `bdc9c3c9`, `aspdynamic-overdrive` `d999a0fd`, `wide-nnue-runtime` `5f9af42f` | |

Bereits in `39f631be` enthalten: `codex/n7-advanced-search-20261220`, `codex/n7-capt-history-order-20261220`, `claude/n7-mirror`. [F]
Forschungsprototypen: `research/n7-pawn-pair-features`, `-threat-features-reference`, `-pairwise-simd-prototype`.
Ram-Prototypen (Default aus, als Patches unter `cloud/ram-dotman/`): AdaptiveAspiration, HistPruneCheck, TTQuietHist.

## 9. Nur lokal vorhanden (PC des Besitzers)

Arbeitsordner: Konstante `W` in `tools/n7_resume.py`; Läufe unter `W\gen2-run`. [F]

- **Netze:** Mirror AVG3 `.bnn` (`49aef591…`), `avg3.pt` (`6848393f…`), Epochen 18–20, Champions-Ordner (`a13c0-best.pt` `6cfa3b28…`), A11W (`dbf0e5be…`), H768 best/final (`43235960…`, `63e5c241…`), H512 best/final (`72b81938…`, `9de8e53f…`), H768-Init-Netze, Mirror-Verlängerungen m1–m3.
- **Checkpoints:** `train-k512/checkpoint.pt` und alle Trainingsläufe.
- **Daten:** Selfplay-Pools und Packs (`pack-auto-12` bis `-16`, ~51 Mio. Trainingszeilen), DataForge-Arme, 1-Mio.-Relabel-Menge, versiegeltes Label-Set (`n7/label-quality/set.npy`), Testsatz, Eröffnungsdateien.
- **Zustände:** Match-State-Dateien, Lease-/Sperrdateien, `builds.json`.
- **Binaries:** MAX-A2, MD, H768-Engine (`e6cf15a6…`), PGO-Profile, Referenz-Engines.
- **Nur lokale Branches:** `claude/n7-max-lazy` und `claude/n7-max-staged` (nicht auf GitHub). Uncommittete Änderungen in den Worktrees (`bt-nr`, `bt-windowA2`, `bt-n51`, `bt-dfqs`) sind nicht prüfbar. [?]

Folge: In der Cloud ist **keine Stärkemessung mit dem Champion** möglich. Manifest-Prüfsummen stehen im A3-Handover.

In GitHub vorhanden und nützlich: Roh-Matchdaten als Zip im Analyse-Branch (Holdout; taugt zum Bau eines Teil-Ausschlussmanifests).

## 10. Nächste Schritte (Vorschläge [V], nichts davon freigegeben)

**Ohne PC (Cloud):**
1. Teil-Ausschlussmanifest (nur Hashes/Digests) aus den committeten Holdout-Daten erzeugen; das versiegelte lokale Set später ergänzen. Entsperrt Rams Datenarbeit.
2. Linux-Parität für die reinen Tempo-Kandidaten (NNUE-Push, SEE-Reuse, Lazy, StagedPicker): gleiche Züge, Knoten, Scores, PV. NPS in der Cloud nur als Hinweis.
3. `sprt.py`-Fingerabdruck und Abbruch bei „EvalFile rejected“ (Werkzeug, keine Engine) auf eigenem Branch.
4. Ursache des `nnue`-Segfaults eingrenzen; TT/Rule50-Testfehler klären (Testcode; vorher Besitzer fragen).
5. Mit Ram abstimmen (Issue #57), keine Doppelarbeit.

**Mit PC, Reihenfolge nach Audit/Roadmap:**
1. Sensoren, Freigaben, `n7_resume.py`.
2. Versiegelter Testsatz und zweiter Seed (Rauschmaß).
3. Externe Kalibrierung MAX-A2 (exklusiv).
4. DataForge C/D fertigwerten; Q1–Q4 (Labelqualität × Breite).
5. Such-Kandidaten einzeln: Parität → fixed 25k → TC; dann Synergien.
6. H768/H1024 erst nach Nutzen unter Zeitkontrolle.

**Für künftige Cloud-Messungen:** Der Besitzer müsste Netz und Gewichte über einen ausdrücklich freigegebenen privaten Weg bereitstellen.

## 11. Nicht oder nur stichprobenweise gelesen

- `chatgpt/*` (76 Branches), ältere `codex/*`, `research/*`, `integration/*`: nur Namen, Datum, Titel.
- Der größte Teil von `docs/V0.5/` und `docs/V0.7/` (u. a. `CODEX-ROADMAP-2026-12-22.md`, Codex-Koordination auf `claude/n51-night`).
- PR-Diskussionen (#1–#55 offen, nur Titel), Rohdaten-Zips, PGNs, DataForge-Ultra-Designdetails.
- Frühere Chatverläufe und lokales Claude-Gedächtnis: nicht verfügbar. [?]

## 12. Stand 25.12., 09:00 MEZ (GEN17 Independent) [F, sofern nicht anders markiert]
- Kein GEN17-Kandidat ist nachweislich stärker als Gen13. Champion unverändert, alle neuen Netze RESEARCH_ONLY.
- Feintuning von Gen13 mit eigenen 20k-Labels: lange Pläne (4M Visits) und lr 2e-4 verschlechtern; kurze Pläne (1M Visits, 3e-5) und bis 2,5M Stellungen: innerhalb der Unsicherheit gleich Gen13. Schwierige Mischung, Tablebase-Zeilen, nur ruhige Stellungen: kein belegter Gewinn.
- Extern (10+0,1, 600 Partien, drei Referenzengines): Gen13/MAX-A2 3383 [3361, 3408]; kein CCRL-Anspruch.
- MAX-B gegen MAX-A2 (PGO+LTO, 1.200 Partien 4+0,04): -0,6 [-11,4, +10,2].
- Fehler: claimbare Remis im Selfplay (26,5 % des Pools) liefern unzuverlässige Ergebnisse; vor Nutzung von Ergebnissen maskieren.
- Bericht: claude/research-nnue-20261223 docs/research/GEN17-MORGENBERICHT-20261225.md; Netze: claude/research-nets-20261224.
- Vorschläge [V]: tiefere Labels statt mehr Zeilen; echte Ergebnisse aus Rams realized-only-Partien nach bestandenem Gate; Ursache der Feintuning-Drift klären.
